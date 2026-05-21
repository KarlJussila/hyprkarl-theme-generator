import argparse
import logging
import os
import shutil
import sys
import tempfile
from pathlib import Path

from colloid import (
    COLLOID_INTERNAL_TEMPLATE,
    ColloidBuildError,
    build_colloid_theme,
)
from palette_utils import load_palette, render_template

# Configure logging
logging.basicConfig(level=logging.INFO, format="%(levelname)s: %(message)s")
logger = logging.getLogger(__name__)

ROOT = Path(__file__).parent
PALETTES_DIR = ROOT / "palettes"
BASE_TEMPLATES = ROOT / "templates"
OUTPUT_DIR = ROOT / "output"
GTK_THEME_BUNDLE_DIR = "gtk-theme"
GTK_THEME_TEMPLATE_PATHS = {
    Path("index.theme"),
}
SKIPPED_VISIBLE_TEMPLATE_PATHS = {
    Path("index.theme"),
}
LEGACY_GTK_OUTPUT_PATHS = (
    Path("index.theme"),
)

TEMPLATE_EXTENSIONS = {".theme", ".toml", ".lua", ".ini", ".conf", ".rasi", ".css", ".scss", ".svg"}


class GenerationError(RuntimeError):
    pass


def is_hidden_template_path(relative_path: Path) -> bool:
    return any(part.startswith(".") for part in relative_path.parts)


def collect_templates(palette_templates: Path, base_templates: Path):
    files = {}

    if base_templates.exists():
        for path in base_templates.rglob("*"):
            if not path.is_file():
                continue

            rel = path.relative_to(base_templates)
            if is_hidden_template_path(rel):
                continue

            files[rel] = path
    else:
        logger.warning(f"Base templates directory not found: {base_templates}")

    if palette_templates.exists():
        for path in palette_templates.rglob("*"):
            if not path.is_file():
                continue

            rel = path.relative_to(palette_templates)
            if is_hidden_template_path(rel):
                continue

            files[rel] = path

    return files


def _write_atomic_text(path: Path, text: str) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.NamedTemporaryFile("w", delete=False, dir=path.parent) as handle:
        handle.write(text)
        temp_name = handle.name
    os.replace(temp_name, path)


def resolve_icon_theme_name(files, render_context: dict) -> str:
    source_path = files.get(Path("icons.theme"))
    if source_path is None:
        return "Adwaita"

    try:
        text = source_path.read_text()
        if source_path.suffix in TEMPLATE_EXTENSIONS:
            text = render_template(text, render_context, raise_on_error=True)
    except Exception as exc:
        raise GenerationError(f"Failed to resolve icons.theme for index.theme metadata: {exc}") from exc

    icon_theme_name = text.strip()
    return icon_theme_name or "Adwaita"


def render_visible_templates(files, palette, out_root: Path) -> None:
    for rel_path, src_path in files.items():
        if rel_path in SKIPPED_VISIBLE_TEMPLATE_PATHS:
            continue

        out_path = out_root / rel_path
        out_path.parent.mkdir(parents=True, exist_ok=True)

        if src_path.suffix in TEMPLATE_EXTENSIONS:
            logger.info(f"Rendering {rel_path}")
            try:
                rendered = render_template(src_path.read_text(), palette, raise_on_error=True)
            except Exception as exc:
                raise GenerationError(f"Failed to render {rel_path}: {exc}") from exc

            _write_atomic_text(out_path, rendered)
            continue

        logger.info(f"Copying {rel_path}")
        try:
            shutil.copy2(src_path, out_path)
        except Exception as exc:
            raise GenerationError(f"Failed to copy {rel_path}: {exc}") from exc


def render_gtk_theme_templates(files, palette, bundle_root: Path) -> None:
    bundle_root.mkdir(parents=True, exist_ok=True)

    for rel_path in sorted(GTK_THEME_TEMPLATE_PATHS):
        src_path = files.get(rel_path)
        if src_path is None:
            raise GenerationError(f"Missing GTK theme template source: {rel_path}")

        out_path = bundle_root / rel_path
        out_path.parent.mkdir(parents=True, exist_ok=True)

        try:
            rendered = render_template(src_path.read_text(), palette, raise_on_error=True)
        except Exception as exc:
            raise GenerationError(f"Failed to render {rel_path}: {exc}") from exc

        _write_atomic_text(out_path, rendered)


def copy_gtk_theme_payload(source_root: Path, bundle_root: Path) -> None:
    for gtk_dir_name in ("gtk-3.0", "gtk-4.0"):
        source_dir = source_root / gtk_dir_name
        if not source_dir.is_dir():
            raise GenerationError(f"Missing generated GTK payload directory: {gtk_dir_name}")

        destination_dir = bundle_root / gtk_dir_name
        if destination_dir.exists():
            shutil.rmtree(destination_dir)

        shutil.copytree(source_dir, destination_dir)

        settings_path = destination_dir / "settings.ini"
        if settings_path.exists():
            settings_path.unlink()


def remove_legacy_gtk_output(out_root: Path) -> None:
    for relative_path in LEGACY_GTK_OUTPUT_PATHS:
        target_path = out_root / relative_path
        if target_path.is_dir():
            shutil.rmtree(target_path)
        elif target_path.exists() or target_path.is_symlink():
            target_path.unlink()


def generate(palette_name: str, output_path: Path = None):
    palette_dir = PALETTES_DIR / palette_name
    palette_file = palette_dir / "palette.yaml"
    palette_templates = palette_dir / "templates"

    if not palette_file.exists():
        raise GenerationError(f"Palette not found: {palette_name} ({palette_file})")

    try:
        palette = load_palette(palette_file)
    except Exception as exc:
        raise GenerationError(f"Failed to load palette: {exc}") from exc

    render_context = dict(palette)
    render_context["palette_name"] = palette_name

    files = collect_templates(palette_templates, BASE_TEMPLATES)
    render_context["icon_theme_name"] = resolve_icon_theme_name(files, render_context)

    out_root = output_path or (OUTPUT_DIR / palette_name)
    out_root.mkdir(parents=True, exist_ok=True)
    remove_legacy_gtk_output(out_root)
    for gtk_dir_name in ("gtk-3.0", "gtk-4.0", GTK_THEME_BUNDLE_DIR):
        target_dir = out_root / gtk_dir_name
        if target_dir.exists():
            shutil.rmtree(target_dir)

    render_visible_templates(files, render_context, out_root)

    try:
        build_colloid_theme(
            palette_name=palette_name,
            palette=render_context,
            output_root=out_root,
            palette_templates=palette_templates,
            base_templates=BASE_TEMPLATES,
            template_relative_path=COLLOID_INTERNAL_TEMPLATE,
        )
    except ColloidBuildError as exc:
        raise GenerationError(str(exc)) from exc

    gtk_theme_root = out_root / GTK_THEME_BUNDLE_DIR
    render_gtk_theme_templates(files, render_context, gtk_theme_root)
    copy_gtk_theme_payload(out_root, gtk_theme_root)


def main():
    parser = argparse.ArgumentParser(description="Generate theme files from a color palette.")
    parser.add_argument("palette", help="Name of the palette to use (subdirectory in palettes/)")
    parser.add_argument("-o", "--output", help="Custom output directory")
    parser.add_argument("-v", "--verbose", action="store_true", help="Enable verbose logging")

    args = parser.parse_args()

    if args.verbose:
        logger.setLevel(logging.DEBUG)

    output_path = Path(args.output) if args.output else None

    try:
        generate(args.palette, output_path)
    except GenerationError as exc:
        logger.error(str(exc))
        sys.exit(1)


if __name__ == "__main__":
    main()
