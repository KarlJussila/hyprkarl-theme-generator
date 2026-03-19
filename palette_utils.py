import yaml
import re
import colorsys
import math

# ------------------------------------------------
# Palette loading / flattening
# ------------------------------------------------

def flatten(d, prefix=""):
    result = {}
    for k, v in d.items():
        if isinstance(v, dict):
            result.update(flatten(v, prefix + k + "."))
        else:
            result[prefix + k] = v
    return result


def load_palette(path):

    palette_raw = yaml.safe_load(open(path))

    flat = flatten(palette_raw)

    ansi = {k.split(".")[1]:v for k,v in flat.items() if k.startswith("ansi.")}

    if ansi:

        for name,color in ansi.items():

            bright_key = f"bright.{name}"

            if bright_key not in flat:
                flat[bright_key] = brighten(color)

    flat = resolve_palette(flat)

    flat.update(generate_xterm256())

    return flat

# ------------------------------------------------
# Format colors
# ------------------------------------------------

def clamp(v):
    return max(0, min(255, int(v)))

def hex_to_rgb(hexcolor):
    hexcolor = hexcolor.lstrip("#")
    return tuple(int(hexcolor[i:i+2], 16) for i in (0, 2, 4))


def rgb_to_hex(r, g, b):
    return "#{:02x}{:02x}{:02x}".format(r, g, b)

def rgba(hexcolor, alpha=1):
    r, g, b = hex_to_rgb(hexcolor)
    return f"rgba({r},{g},{b},{alpha})"


def foot(hexcolor):
    return hexcolor.lstrip("#")


def hyprrgb(hexcolor):
    return f"rgb({hexcolor.lstrip('#')})"

# ------------------------------------------------
# Color math
# ------------------------------------------------

def color_distance(a, b):
    ar,ag,ab = hex_to_rgb(a)
    br,bg,bb = hex_to_rgb(b)

    return ((ar-br)**2 + (ag-bg)**2 + (ab-bb)**2) ** 0.5

def lighten(hexcolor, percent):
    r, g, b = hex_to_rgb(hexcolor)

    r += (255 - r) * percent / 100
    g += (255 - g) * percent / 100
    b += (255 - b) * percent / 100

    return rgb_to_hex(clamp(r), clamp(g), clamp(b))


def darken(hexcolor, percent):
    r, g, b = hex_to_rgb(hexcolor)

    r *= 1 - percent / 100
    g *= 1 - percent / 100
    b *= 1 - percent / 100

    return rgb_to_hex(clamp(r), clamp(g), clamp(b))

def mix(c1, c2, percent):

    r1,g1,b1 = hex_to_rgb(c1)
    r2,g2,b2 = hex_to_rgb(c2)

    p = percent / 100

    r = r1*(1-p) + r2*p
    g = g1*(1-p) + g2*p
    b = b1*(1-p) + b2*p

    return rgb_to_hex(clamp(r),clamp(g),clamp(b))

def saturate(hexcolor, percent):

    r,g,b = hex_to_rgb(hexcolor)

    r /= 255
    g /= 255
    b /= 255

    h,s,v = colorsys.rgb_to_hsv(r,g,b)

    s = max(0,min(1,s + percent/100))

    r,g,b = colorsys.hsv_to_rgb(h,s,v)

    return rgb_to_hex(clamp(r*255),clamp(g*255),clamp(b*255))

def rotate(hexcolor, degrees):

    r,g,b = hex_to_rgb(hexcolor)

    r /= 255
    g /= 255
    b /= 255

    h,s,v = colorsys.rgb_to_hsv(r,g,b)

    h = (h + degrees/360) % 1

    r,g,b = colorsys.hsv_to_rgb(h,s,v)

    return rgb_to_hex(clamp(r*255),clamp(g*255),clamp(b*255))

def brighten(hexcolor, value_boost=0.25, sat_boost=0.08):

    r,g,b = hex_to_rgb(hexcolor)

    r /= 255
    g /= 255
    b /= 255

    h,s,v = colorsys.rgb_to_hsv(r,g,b)

    v = min(1, v + value_boost)
    s = min(1, s + sat_boost)

    r,g,b = colorsys.hsv_to_rgb(h,s,v)

    return rgb_to_hex(clamp(r*255), clamp(g*255), clamp(b*255))

# ------------------------------------------------
# Contrast check
# ------------------------------------------------

def luminance(hexcolor):

    r,g,b = hex_to_rgb(hexcolor)

    def channel(c):

        c = c/255

        if c <= 0.03928:
            return c/12.92

        return ((c+0.055)/1.055)**2.4

    r = channel(r)
    g = channel(g)
    b = channel(b)

    return 0.2126*r + 0.7152*g + 0.0722*b

def contrast(c1,c2):

    l1 = luminance(c1)
    l2 = luminance(c2)

    lighter = max(l1,l2)
    darker = min(l1,l2)

    return (lighter + 0.05) / (darker + 0.05)

def ensure_contrast(fg, bg, target=4.5):

    if contrast(fg,bg) >= target:
        return fg

    fg_lum = luminance(fg)
    bg_lum = luminance(bg)

    direction = 1 if fg_lum <= bg_lum else -1

    color = fg

    for i in range(20):

        if direction > 0:
            color = lighten(color,5)
        else:
            color = darken(color,5)

        if contrast(color,bg) >= target:
            return color

    return color

# ------------------------------------------------
# Template expressions
# ------------------------------------------------

VAR_PATTERN = re.compile(r"\{\{([a-zA-Z0-9_.]+)\}\}")
RGBA_PATTERN = re.compile(r"\{\{rgba\(([a-zA-Z0-9_.]+)(?:,([0-9.]+))?\)\}\}")
FOOT_PATTERN = re.compile(r"\{\{foot\(([a-zA-Z0-9_.]+)\)\}\}")
HYPR_PATTERN = re.compile(r"\{\{hyprrgb\(([a-zA-Z0-9_.]+)\)\}\}")
LIGHTEN_PATTERN = re.compile(r"\{\{lighten\(([a-zA-Z0-9_.]+),([0-9.]+)\)\}\}")
DARKEN_PATTERN = re.compile(r"\{\{darken\(([a-zA-Z0-9_.]+),([0-9.]+)\)\}\}")
MIX_PATTERN = re.compile(r"\{\{mix\(([a-zA-Z0-9_.]+),([a-zA-Z0-9_.]+),([0-9.]+)\)\}\}")
SAT_PATTERN = re.compile(r"\{\{saturate\(([a-zA-Z0-9_.]+),([0-9.\-]+)\)\}\}")
ROT_PATTERN = re.compile(r"\{\{rotate\(([a-zA-Z0-9_.]+),([0-9.\-]+)\)\}\}")
BRIGHTEN_PATTERN = re.compile(r"\{\{brighten\(([a-zA-Z0-9_.]+)(?:,([0-9.]+),([0-9.]+))?\)\}\}")
CONTRAST_PATTERN = re.compile(r"\{\{ensure_contrast\(([a-zA-Z0-9_.]+),([a-zA-Z0-9_.]+),([0-9.]+)\)\}\}")


def render_template(text, palette):

    def repl_rgba(m):
        key = m.group(1)
        alpha = float(m.group(2)) if m.group(2) else 1
        return rgba(palette[key], alpha)

    try:
        text = RGBA_PATTERN.sub(repl_rgba, text)
    except Exception as e:
        raise RuntimeError(f"Error evaluating rgba() in '{text}'") from e

    def repl_foot(m):
        return foot(palette[m.group(1)])

    try:
        text = FOOT_PATTERN.sub(repl_foot, text)
    except Exception as e:
        raise RuntimeError(f"Error evaluating foot() in '{text}'") from e

    def repl_hypr(m):
        return hyprrgb(palette[m.group(1)])

    try:
        text = HYPR_PATTERN.sub(repl_hypr, text)
    except Exception as e:
        raise RuntimeError(f"Error evaluating hyprrgb() in '{text}'") from e

    def repl_lighten(m):
        return lighten(palette[m.group(1)], float(m.group(2)))

    try:
        text = LIGHTEN_PATTERN.sub(repl_lighten, text)
    except Exception as e:
        raise RuntimeError(f"Error evaluating lighten() in '{text}'") from e

    def repl_darken(m):
        return darken(palette[m.group(1)], float(m.group(2)))

    try:
        text = DARKEN_PATTERN.sub(repl_darken, text)
    except Exception as e:
        raise RuntimeError(f"Error evaluating darken() in '{text}'") from e

    def repl_mix(m):
        return mix(palette[m.group(1)], palette[m.group(2)], float(m.group(3)))

    try:
        text = MIX_PATTERN.sub(repl_mix, text)
    except Exception as e:
        raise RuntimeError(f"Error evaluating mix() in '{text}'") from e


    def repl_sat(m):
        return saturate(palette[m.group(1)], float(m.group(2)))

    try:
        text = SAT_PATTERN.sub(repl_sat, text)
    except Exception as e:
        raise RuntimeError(f"Error evaluating saturate() in '{text}'") from e


    def repl_rot(m):
        return rotate(palette[m.group(1)], float(m.group(2)))

    try:
        text = ROT_PATTERN.sub(repl_rot, text)
    except Exception as e:
        raise RuntimeError(f"Error evaluating rotate() in '{text}'") from e

    def repl_bright(m):

        key = m.group(1)
        value_boost = float(m.group(2)) if m.group(2) else 0.25
        sat_boost = float(m.group(3)) if m.group(3) else 0.08

        return brighten(palette[key], value_boost, sat_boost)

    try:
        text = BRIGHTEN_PATTERN.sub(repl_bright, text)
    except Exception as e:
        raise RuntimeError(f"Error evaluating brighten() in '{text}'") from e


    def repl_contrast(m):
        return ensure_contrast(
            palette[m.group(1)],
            palette[m.group(2)],
            float(m.group(3))
        )

    try:
        text = CONTRAST_PATTERN.sub(repl_contrast, text)
    except Exception as e:
        raise RuntimeError(f"Error evaluating ensure_contrast() in '{text}'") from e

    def repl_var(m):
        return palette[m.group(1)]

    try:
        text = VAR_PATTERN.sub(repl_var, text)
    except Exception as e:
        raise RuntimeError(f"Error evaluating variable in '{text}'") from e

    return text


# ------------------------------------------------
# Resolve derived palette expressions
# ------------------------------------------------

def resolve_palette(palette):

    changed = True

    while changed:
        changed = False

        for k, v in palette.items():

            if isinstance(v, str) and "{{" in v:
                new = render_template(v, palette)

                if new != v:
                    palette[k] = new
                    changed = True

    return palette

# ------------------------------------------------
# xterm 256 colors
# ------------------------------------------------

def generate_xterm256():

    colors = {}

    # 6x6x6 cube
    steps = [0, 95, 135, 175, 215, 255]

    index = 16

    for r in range(6):
        for g in range(6):
            for b in range(6):

                rr = steps[r]
                gg = steps[g]
                bb = steps[b]

                colors[f"xterm.{index}"] = rgb_to_hex(rr, gg, bb)

                index += 1

    # grayscale ramp
    for i in range(24):

        level = 8 + i * 10
        colors[f"xterm.{232+i}"] = rgb_to_hex(level, level, level)

    return colors


def nearest_xterm256(hexcolor, xterm_palette):

    best_index = None
    best_color = None
    best_dist = float("inf")

    for name, col in xterm_palette.items():

        d = color_distance(hexcolor, col)

        if d < best_dist:
            best_dist = d
            best_index = int(name.split(".")[1])
            best_color = col

    return best_index, best_color, best_dist