import argparse
import sys
from pathlib import Path
from palette_utils import load_palette, hex_to_rgb, nearest_xterm256, generate_xterm256

def fg(hexcolor, text):
    r, g, b = hex_to_rgb(hexcolor)
    return f"\033[38;2;{r};{g};{b}m{text}\033[0m"


def bg(hexcolor, text):
    r, g, b = hex_to_rgb(hexcolor)
    return f"\033[48;2;{r};{g};{b}m{text}\033[0m"


def fgbg(fgcolor, bgcolor, text):
    r, g, b = hex_to_rgb(fgcolor)
    br, bg_, bb = hex_to_rgb(bgcolor)
    return f"\033[38;2;{r};{g};{b}m\033[48;2;{br};{bg_};{bb}m{text}\033[0m"


def divider(palette, title):
    line = "─" * 60
    print()
    print(fg(palette["accent.primary.bright"], f"{title}"))
    print(fg(palette["base.foreground_dim"], line))


def preview_prompt(palette):
    divider(palette, "Shell Prompt")
    user = fg(palette["accent.primary.soft"], "karl")
    host = fg(palette["ansi.blue"], "hyprbox")
    path = fg(palette["ansi.cyan"], "~/projects/theme-generator")
    print(f"{user}@{host} {path}")
    print(fg(palette["ui.cursor"], "❯ ") + fg(palette["base.foreground"], "python generate.py"))


def preview_code(palette):
    divider(palette, "Code Sample")
    kw = palette["ansi.magenta"]
    fn = palette["ansi.blue"]
    st = palette["ansi.green"]
    cm = palette["base.foreground_dim"]

    print(fg(cm, "# palette generation example"))
    print(
        fg(kw, "def ") +
        fg(fn, "generate_theme") +
        fg(palette["base.foreground"], "():")
    )
    print(
        "    " +
        fg(kw, "return ") +
        fg(st, '"theme generated successfully"')
    )


def preview_logs(palette):
    divider(palette, "Log Output")
    print(fg(palette["status.success"], "✔ Build succeeded"))
    print(fg(palette["status.warning"], "⚠ Warning: palette contrast low"))
    print(fg(palette["status.error"], "✖ Error: template variable missing"))
    print(fg(palette["status.urgent"], "‼ Critical: config not found"))


def preview_selection(palette):
    divider(palette, "Selection")
    print(fgbg(
        palette["ui.selection_fg"],
        palette["ui.selection_bg"],
        " This text is selected in the terminal "
    ))


def preview_ansi(palette):
    divider(palette, "ANSI Colors")
    names = ["black", "red", "green", "yellow", "blue", "magenta", "cyan", "white"]
    for name in names:
        print(bg(palette[f"ansi.{name}"], "   "), end=" ")
    print()
    for name in names:
        print(bg(palette[f"bright.{name}"], "   "), end=" ")
    print("\n")


def preview_layers(palette):
    divider(palette, "Background Layers")
    for i in range(5):
        key = f"base.layer{i}"
        print(
            bg(
                palette[key],
                fg(palette["base.foreground"], f"  {key}  {palette[key]}  ")
            )
        )


def preview_ui(palette):
    print("\nUI COLORS\n")
    for k, v in palette.items():
        if isinstance(v, str) and v.startswith("#") and k.startswith(("base", "accent", "status", "ui")):
            print(bg(v, "   "), k, v)


def main():
    parser = argparse.ArgumentParser(description="Preview a color palette in the terminal.")
    parser.add_argument("palette", help="Name of the palette or path to palette.yaml")
    args = parser.parse_args()

    palette_path = Path(args.palette)
    if not palette_path.exists():
        # Try local palettes directory
        palette_path = Path(__file__).parent / "palettes" / args.palette / "palette.yaml"

    if not palette_path.exists():
        print(f"Error: Palette not found at {args.palette} or {palette_path}")
        sys.exit(1)

    try:
        palette = load_palette(palette_path)
    except Exception as e:
        print(f"Error loading palette: {e}")
        sys.exit(1)

    preview_ui(palette)
    preview_logs(palette)
    preview_selection(palette)
    preview_ansi(palette)
    preview_layers(palette)
    preview_prompt(palette)
    preview_code(palette)


if __name__ == "__main__":
    main()
