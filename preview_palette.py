from palette_utils import load_palette, hex_to_rgb, nearest_xterm256, generate_xterm256

PALETTE = "everforest-palette.yaml"

palette = load_palette(PALETTE)


def fg(hexcolor, text):
    r,g,b = hex_to_rgb(hexcolor)
    return f"\033[38;2;{r};{g};{b}m{text}\033[0m"


def bg(hexcolor, text):
    r,g,b = hex_to_rgb(hexcolor)
    return f"\033[48;2;{r};{g};{b}m{text}\033[0m"


def fgbg(fgcolor,bgcolor,text):
    r,g,b = hex_to_rgb(fgcolor)
    br,bg_,bb = hex_to_rgb(bgcolor)
    return f"\033[38;2;{r};{g};{b}m\033[48;2;{br};{bg_};{bb}m{text}\033[0m"


def divider(title):

    line = "─"*60
    print()
    print(fg(palette["accent.primary_bright"], f"{title}"))
    print(fg(palette["base.foreground_dim"], line))


def preview_prompt():

    divider("Shell Prompt")

    user = fg(palette["accent.primary_soft"], "karl")
    host = fg(palette["ansi.blue"], "hyprbox")
    path = fg(palette["ansi.cyan"], "~/projects/theme-generator")

    print(f"{user}@{host} {path}")
    print(fg(palette["ui.cursor"], "❯ ") + fg(palette["base.foreground"], "python generate_theme.py"))


def preview_code():

    divider("Code Sample")

    kw = palette["ansi.magenta"]
    fn = palette["ansi.blue"]
    st = palette["ansi.green"]
    cm = palette["base.foreground_dim"]

    print(fg(cm, "# palette generation example"))
    print(
        fg(kw,"def ") +
        fg(fn,"generate_theme") +
        fg(palette["base.foreground"], "():" )
    )

    print(
        "    " +
        fg(kw,"return ") +
        fg(st,'"theme generated successfully"')
    )


def preview_logs():

    divider("Log Output")

    print(fg(palette["status.success"], "✔ Build succeeded"))
    print(fg(palette["status.warning"], "⚠ Warning: palette contrast low"))
    print(fg(palette["status.error"], "✖ Error: template variable missing"))
    print(fg(palette["status.urgent"], "‼ Critical: config not found"))


def preview_selection():

    divider("Selection")

    print(fgbg(
        palette["ui.selection_fg"],
        palette["ui.selection_bg"],
        " This text is selected in the terminal "
    ))


def preview_panels():

    divider("Panel / UI Surfaces")

    panel = palette["ui.panel"]
    text = palette["base.foreground"]

    for i in range(3):

        print(
            bg(panel,
                fg(text,"   Panel surface preview with foreground text   ")
            )
        )


def preview_ansi():

    divider("ANSI Colors")

    names = ["black","red","green","yellow","blue","magenta","cyan","white"]

    for name in names:
        print(bg(palette[f"ansi.{name}"],"   "),end=" ")

    print()

    for name in names:
        print(bg(palette[f"bright.{name}"],"   "),end=" ")

    print("\n")

def preview_layers():

    divider("Background Layers")

    for i in range(5):

        key = f"base.layer{i}"

        print(
            bg(
                palette[key],
                fg(palette["base.foreground"], f"  {key}  {palette[key]}  ")
            )
        )

def preview_ui():

    print("\nUI COLORS\n")

    for k,v in palette.items():

        if v.startswith("#") and k.startswith(("base","accent","status","ui")):
            print(bg(v, "   "), k, v)


def preview_xterm():

    print("\nXTERM 256\n")

    for i in range(16,232):

        print(bg(palette[f"xterm.{i}"],"  "), end="")

        if (i-15) % 36 == 0:
            print()

    print("\nGrayscale\n")

    for i in range(232,256):
        print(bg(palette[f"xterm.{i}"],"  "), end="")

    print("\n")

def preview_xterm_matches():

    divider("XTerm-256 Palette Matches")

    xterm = generate_xterm256()

    test_colors = {
        "accent.primary": palette["accent.primary"],
        "accent.primary_soft": palette["accent.primary_soft"],
        "accent.primary_bright": palette["accent.primary_bright"],
        "accent.secondary": palette["accent.secondary"],
        "accent.secondary_soft": palette["accent.secondary_soft"],
        "accent.secondary_bright": palette["accent.secondary_bright"],
        "highlight": palette["ui.highlight"],
        "cursor": palette["ui.cursor"],
        "success": palette["status.success"],
        "warning": palette["status.warning"],
        "error": palette["status.error"],
    }

    name_width = max(len(name) for name in test_colors) + 2

    for name, col in test_colors.items():

        idx, match, dist = nearest_xterm256(col, xterm)

        swatch1 = bg(col, "   ")
        swatch2 = bg(match, "   ")

        print(
            f"{name:<{name_width}} {col} {swatch1}  "
            f"→  {match} {swatch2}  "
            f"(xterm {idx:3d}, Δ={dist:.1f})"
        )


def main():

    preview_ui()
    #preview_xterm()
    #preview_prompt()
    #preview_code()
    preview_logs()
    preview_selection()
    #preview_panels()
    preview_ansi()
    preview_layers()
    #preview_xterm_matches()


if __name__ == "__main__":
    main()
