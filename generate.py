from pathlib import Path
import sys
from palette_utils import load_palette, render_template

ROOT = Path(__file__).parent

PALETTES_DIR = ROOT / "palettes"
BASE_TEMPLATES = ROOT / "templates"
OUTPUT_DIR = ROOT / "output"

TEMPLATE_EXTENSIONS = {".theme", ".toml", ".lua", ".ini", ".conf", ".rasi", ".css"}


def collect_templates(palette_templates, base_templates):
    files = {}

    # First add base templates
    for path in base_templates.rglob("*"):
        if path.is_file():
            rel = path.relative_to(base_templates)
            files[rel] = path

    # Override with palette-specific templates
    if palette_templates.exists():
        for path in palette_templates.rglob("*"):
            if path.is_file():
                rel = path.relative_to(palette_templates)
                files[rel] = path

    return files


def generate(palette_name):
    palette_dir = PALETTES_DIR / palette_name
    palette_file = palette_dir / "palette.yaml"
    palette_templates = palette_dir / "templates"

    if not palette_file.exists():
        print(f"Palette not found: {palette_name}")
        sys.exit(1)

    palette = load_palette(palette_file)

    out_root = OUTPUT_DIR / palette_name

    files = collect_templates(palette_templates, BASE_TEMPLATES)

    for rel_path, src_path in files.items():
        out_path = out_root / rel_path
        out_path.parent.mkdir(parents=True, exist_ok=True)

        print(f"Processing {rel_path}")

        if src_path.suffix in TEMPLATE_EXTENSIONS:
            content = src_path.read_text()
            rendered = render_template(content, palette)
            out_path.write_text(rendered)
            print("  → rendered")
        else:
            out_path.write_bytes(src_path.read_bytes())
            print("  → copied")

        print("Generated", out_path)


if __name__ == "__main__":
    if len(sys.argv) < 2:
        print("Usage: python generate.py <palette>")
        sys.exit(1)

    generate(sys.argv[1])