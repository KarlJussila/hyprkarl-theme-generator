import unittest
from pathlib import Path

from palette_utils import darken, lighten, load_palette


ROOT = Path(__file__).resolve().parents[1]


class LoadPaletteTests(unittest.TestCase):
    def test_hyprkarl_nested_derivations_resolve_before_color_functions(self):
        palette = load_palette(ROOT / "palettes" / "hyprkarl" / "palette.yaml")

        self.assertEqual(palette["base.layer0"], "#1b1519")
        self.assertEqual(palette["base.layer1"], lighten("#1b1519", 3))
        self.assertEqual(palette["base.layer2"], lighten("#1b1519", 7))
        self.assertEqual(palette["base.layer3"], lighten("#1b1519", 10))
        self.assertEqual(palette["base.layer4"], lighten("#1b1519", 14))
        self.assertEqual(palette["base.surface"], palette["base.layer2"])
        self.assertEqual(palette["base.foreground_muted"], darken("#d2ccd2", 13))


if __name__ == "__main__":
    unittest.main()
