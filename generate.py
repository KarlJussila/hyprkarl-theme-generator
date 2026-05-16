import sys
import argparse
import logging
import shutil
import tempfile
import os
from pathlib import Path
from palette_utils import load_palette, render_template

# Configure logging
logging.basicConfig(level=logging.INFO, format="%(levelname)s: %(message)s")
logger = logging.getLogger(__name__)

ROOT = Path(__file__).parent
PALETTES_DIR = ROOT / "palettes"
BASE_TEMPLATES = ROOT / "templates"
OUTPUT_DIR = ROOT / "output"

TEMPLATE_EXTENSIONS = {".theme", ".toml", ".lua", ".ini", ".conf", ".rasi", ".css", ".svg"}


def collect_templates(palette_templates: Path, base_templates: Path):
    files = {}

    # First add base templates
    if base_templates.exists():
        for path in base_templates.rglob("*"):
            if path.is_file():
                rel = path.relative_to(base_templates)
                files[rel] = path
    else:
        logger.warning(f"Base templates directory not found: {base_templates}")

    # Override with palette-specific templates
    if palette_templates.exists():
        for path in palette_templates.rglob("*"):
            if path.is_file():
                rel = path.relative_to(palette_templates)
                files[rel] = path

    return files


def generate(palette_name: str, output_path: Path = None):
    palette_dir = PALETTES_DIR / palette_name
    palette_file = palette_dir / "palette.yaml"
    palette_templates = palette_dir / "templates"

    if not palette_file.exists():
        logger.error(f"Palette not found: {palette_name} ({palette_file})")
        sys.exit(1)

    try:
        palette = load_palette(palette_file)
    except Exception as e:
        logger.error(f"Failed to load palette: {e}")
        sys.exit(1)

    out_root = output_path or (OUTPUT_DIR / palette_name)
    out_root.mkdir(parents=True, exist_ok=True)

    files = collect_templates(palette_templates, BASE_TEMPLATES)

    for rel_path, src_path in files.items():
        out_path = out_root / rel_path
        out_path.parent.mkdir(parents=True, exist_ok=True)

        if src_path.suffix in TEMPLATE_EXTENSIONS:
            logger.info(f"Rendering {rel_path}")
            try:
                content = src_path.read_text()
                rendered = render_template(content, palette)
                
                # Atomic write
                with tempfile.NamedTemporaryFile('w', delete=False, dir=out_path.parent) as tf:
                    tf.write(rendered)
                    tempname = tf.name
                os.replace(tempname, out_path)
                
            except Exception as e:
                logger.error(f"Failed to render {rel_path}: {e}")
        else:
            logger.info(f"Copying {rel_path}")
            try:
                shutil.copy2(src_path, out_path)
            except Exception as e:
                logger.error(f"Failed to copy {rel_path}: {e}")


def main():
    parser = argparse.ArgumentParser(description="Generate theme files from a color palette.")
    parser.add_argument("palette", help="Name of the palette to use (subdirectory in palettes/)")
    parser.add_argument("-o", "--output", help="Custom output directory")
    parser.add_argument("-v", "--verbose", action="store_true", help="Enable verbose logging")
    
    args = parser.parse_args()

    if args.verbose:
        logger.setLevel(logging.DEBUG)

    output_path = Path(args.output) if args.output else None
    generate(args.palette, output_path)


if __name__ == "__main__":
    main()
