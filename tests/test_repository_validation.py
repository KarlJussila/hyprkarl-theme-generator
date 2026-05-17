import shutil
import tempfile
import unittest
from pathlib import Path

from generate import generate
from validation import iter_palette_names, validate_repository


class RepositoryValidationTests(unittest.TestCase):
    def test_every_palette_generates_cleanly(self):
        issues = validate_repository()

        if issues:
            details = "\n".join(
                f"{issue.palette}:{issue.relative_path}: {issue.message}"
                for issue in issues
            )
            self.fail(f"Repository validation failed:\n{details}")

    @unittest.skipUnless(shutil.which("sassc"), "sassc is required for Colloid integration tests")
    def test_every_palette_builds_colloid_gtk_payload(self):
        for palette_name in iter_palette_names():
            with self.subTest(palette=palette_name):
                with tempfile.TemporaryDirectory(prefix=f"test-{palette_name}-") as temp_dir:
                    output_root = Path(temp_dir) / palette_name
                    generate(palette_name, output_root)

                    self.assertFalse((output_root / "index.theme").exists())
                    self.assertTrue((output_root / "gtk-3.0" / "gtk.css").exists())
                    self.assertTrue((output_root / "gtk-3.0" / "gtk-dark.css").exists())
                    self.assertTrue((output_root / "gtk-3.0" / "settings.ini").exists())
                    self.assertTrue((output_root / "gtk-3.0" / "assets").is_dir())
                    self.assertTrue((output_root / "gtk-4.0" / "gtk.css").exists())
                    self.assertTrue((output_root / "gtk-4.0" / "gtk-dark.css").exists())
                    self.assertTrue((output_root / "gtk-4.0" / "settings.ini").exists())
                    self.assertTrue((output_root / "gtk-4.0" / "assets").is_dir())
                    self.assertTrue((output_root / "gtk-theme" / "index.theme").exists())
                    self.assertTrue((output_root / "gtk-theme" / "gtk-3.0" / "gtk.css").exists())
                    self.assertTrue((output_root / "gtk-theme" / "gtk-3.0" / "gtk-dark.css").exists())
                    self.assertFalse((output_root / "gtk-theme" / "gtk-3.0" / "settings.ini").exists())
                    self.assertTrue((output_root / "gtk-theme" / "gtk-3.0" / "assets").is_dir())
                    self.assertTrue((output_root / "gtk-theme" / "gtk-4.0" / "gtk.css").exists())
                    self.assertFalse((output_root / "gtk-theme" / "gtk-4.0" / "settings.ini").exists())
                    self.assertTrue((output_root / "gtk-theme" / "gtk-4.0" / "assets").is_dir())
                    index_theme = (output_root / "gtk-theme" / "index.theme").read_text()
                    self.assertNotIn("CursorTheme=", index_theme)
                    expected_icon = (output_root / "icons.theme").read_text().strip()
                    self.assertIn(f"IconTheme={expected_icon}", index_theme)

                    leaked_internal = list(output_root.rglob(".internal"))
                    self.assertEqual(leaked_internal, [])

    def test_qt_color_schemes_are_palette_derived(self):
        with tempfile.TemporaryDirectory(prefix="test-qt-palettes-") as temp_dir:
            temp_root = Path(temp_dir)
            hyprkarl_root = temp_root / "hyprkarl"
            gruvbox_root = temp_root / "gruvbox"

            generate("hyprkarl", hyprkarl_root)
            generate("gruvbox", gruvbox_root)

            self.assertNotEqual(
                (hyprkarl_root / "qt5ct" / "style-colors.conf").read_text(),
                (gruvbox_root / "qt5ct" / "style-colors.conf").read_text(),
            )
            self.assertNotEqual(
                (hyprkarl_root / "qt6ct" / "style-colors.conf").read_text(),
                (gruvbox_root / "qt6ct" / "style-colors.conf").read_text(),
            )


if __name__ == "__main__":
    unittest.main()
