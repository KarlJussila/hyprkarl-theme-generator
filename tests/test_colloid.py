import shutil
import tempfile
import unittest
from pathlib import Path

from colloid import (
    COLLOID_INTERNAL_TEMPLATE,
    render_internal_colloid_palette,
    resolve_internal_template,
)
from generate import BASE_TEMPLATES, collect_templates
from palette_utils import load_palette

ROOT = Path(__file__).resolve().parent.parent


class ColloidTemplateTests(unittest.TestCase):
    def test_hidden_directories_are_skipped_from_normal_output_mapping(self):
        with tempfile.TemporaryDirectory(prefix="templates-") as temp_dir:
            base_templates = Path(temp_dir) / "templates"
            palette_templates = Path(temp_dir) / "palette-templates"
            (base_templates / "visible").mkdir(parents=True)
            (base_templates / ".internal" / "colloid").mkdir(parents=True)
            (palette_templates / ".internal" / "colloid").mkdir(parents=True)

            (base_templates / "visible" / "file.conf").write_text("visible")
            (base_templates / ".internal" / "colloid" / "_color-palette.scss").write_text("internal")
            (palette_templates / ".internal" / "colloid" / "_color-palette.scss").write_text("override")

            files = collect_templates(palette_templates, base_templates)

            self.assertEqual(set(files.keys()), {Path("visible/file.conf")})

    def test_default_internal_colloid_template_is_used_without_override(self):
        with tempfile.TemporaryDirectory(prefix="templates-") as temp_dir:
            base_templates = Path(temp_dir) / "templates"
            palette_templates = Path(temp_dir) / "palette-templates"
            (base_templates / ".internal" / "colloid").mkdir(parents=True)
            base_template = base_templates / COLLOID_INTERNAL_TEMPLATE
            base_template.write_text("base")

            resolved = resolve_internal_template(palette_templates, base_templates, COLLOID_INTERNAL_TEMPLATE)

            self.assertEqual(resolved, base_template)

    def test_palette_internal_colloid_override_wins(self):
        with tempfile.TemporaryDirectory(prefix="templates-") as temp_dir:
            base_templates = Path(temp_dir) / "templates"
            palette_templates = Path(temp_dir) / "palette-templates"
            (base_templates / ".internal" / "colloid").mkdir(parents=True)
            (palette_templates / ".internal" / "colloid").mkdir(parents=True)

            (base_templates / COLLOID_INTERNAL_TEMPLATE).write_text("base")
            palette_override = palette_templates / COLLOID_INTERNAL_TEMPLATE
            palette_override.write_text("override")

            resolved = resolve_internal_template(palette_templates, base_templates, COLLOID_INTERNAL_TEMPLATE)

            self.assertEqual(resolved, palette_override)

    def test_default_internal_template_renders_expected_variables(self):
        palette = load_palette(ROOT / "palettes" / "hyprkarl" / "palette.yaml")

        rendered = render_internal_colloid_palette(
            palette_name="hyprkarl",
            palette=palette,
            palette_templates=ROOT / "palettes" / "hyprkarl" / "templates",
            base_templates=BASE_TEMPLATES,
        )

        self.assertIn("$red-light: #dd6666;", rendered)
        self.assertIn("$purple-dark: #63005A;", rendered)
        self.assertIn("$default-dark: #a46fd6;", rendered)
        self.assertIn("$grey-950: #1b1519;", rendered)


if __name__ == "__main__":
    unittest.main()
