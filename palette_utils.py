import yaml
import re
import colorsys
import math
from typing import Dict, Any, Tuple, Callable, Optional, Union
import colour # Import the colour library

# Configure logging for the templating engine
import logging
templating_logger = logging.getLogger(__name__)

# ------------------------------------------------
# Palette loading / flattening
# ------------------------------------------------

def flatten(d: Dict[str, Any], prefix: str = "") -> Dict[str, Any]:
    """Flattens a nested dictionary into a dot-notated flat dictionary."""
    result = {}
    for k, v in d.items():
        if isinstance(v, dict):
            result.update(flatten(v, prefix + k + "."))
        else:
            result[prefix + k] = v
    return result


def load_palette(path: Union[str, Any]) -> Dict[str, Any]:
    """Loads a YAML palette file, flattens it, and resolves all expressions."""
    with open(path, 'r') as f:
        palette_raw = yaml.safe_load(f)

    flat = flatten(palette_raw)

    # Auto-generate bright versions if missing
    ansi = {k.split(".")[1]: v for k, v in flat.items() if k.startswith("ansi.")}
    if ansi:
        for name, color in ansi.items():
            bright_key = f"bright.{name}"
            if bright_key not in flat:
                # Use lighten for auto-bright colors now that brighten is removed
                flat[bright_key] = lighten(color, 20)

    flat = resolve_palette(flat)
    flat.update(generate_xterm256())

    return flat

# ------------------------------------------------
# Format colors
# ------------------------------------------------

def clamp(v: float) -> int:
    return max(0, min(255, int(round(v))))

def hex_to_rgb(hexcolor: str) -> Tuple[int, int, int]:
    """Converts a hex color string to an RGB tuple (0-255)."""
    # Use colour library for robust hex parsing
    try:
        rgb_c = colour.Color(hexcolor).rgb
        return (clamp(rgb_c[0] * 255), clamp(rgb_c[1] * 255), clamp(rgb_c[2] * 255))
    except (ValueError, AttributeError):
        templating_logger.error(f"Invalid hex color format: {hexcolor}")
        return (0, 0, 0)


def rgb_to_hex(r: int, g: int, b: int) -> str:
    """Converts an RGB tuple (0-255) to a hex color string."""
    return colour.Color(rgb=(r/255, g/255, b/255)).hex_l

def rgba(hexcolor: str, alpha: float = 1.0) -> str:
    r, g, b = hex_to_rgb(hexcolor)
    return f"rgba({r},{g},{b},{alpha})"


def strip_hash(hexcolor: str) -> str:
    """Returns the hex color string without the leading '#'."""
    return hexcolor.lstrip("#")


def hyprrgb(hexcolor: str) -> str:
    return f"rgb({hexcolor.lstrip('#')})"

# ------------------------------------------------
# Color math with 'colour' library
# ------------------------------------------------

def color_distance(a: str, b: str) -> float:
    # Using Euclidean distance in CIELAB for perceptual accuracy
    try:
        color_a = colour.Color(a).lab
        color_b = colour.Color(b).lab
        return math.sqrt((color_a.L - color_b.L)**2 + (color_a.a - color_b.a)**2 + (color_a.b - color_b.b)**2)
    except (ValueError, AttributeError):
        templating_logger.error(f"Could not calculate distance for colors {a}, {b}")
        return float('inf')


def lighten(hexcolor: str, percent: float) -> str:
    try:
        c = colour.Color(hexcolor)
        h, s, l = c.get_hsl()
        l = min(1.0, l + (percent / 100.0))
        c.set_hsl((h, s, l))
        return c.hex_l
    except (ValueError, AttributeError):
        templating_logger.error(f"Failed to lighten color {hexcolor} by {percent}%")
        return hexcolor


def darken(hexcolor: str, percent: float) -> str:
    try:
        c = colour.Color(hexcolor)
        h, s, l = c.get_hsl()
        l = max(0.0, l - (percent / 100.0))
        c.set_hsl((h, s, l))
        return c.hex_l
    except (ValueError, AttributeError):
        templating_logger.error(f"Failed to darken color {hexcolor} by {percent}%")
        return hexcolor

def mix(c1: str, c2: str, percent: float) -> str:
    try:
        color1 = colour.Color(c1)
        color2 = colour.Color(c2)
        mixed_rgb = [c1_val * (1 - percent / 100.0) + c2_val * (percent / 100.0) for c1_val, c2_val in zip(color1.rgb, color2.rgb)]
        return colour.Color(rgb=mixed_rgb).hex_l
    except (ValueError, AttributeError):
        templating_logger.error(f"Failed to mix colors {c1}, {c2} at {percent}%")
        return c1


def saturate(hexcolor: str, percent: float) -> str:
    try:
        c = colour.Color(hexcolor)
        h, s, l = c.get_hsl()
        s = min(1.0, max(0.0, s + (percent / 100.0)))
        c.set_hsl((h, s, l))
        return c.hex_l
    except (ValueError, AttributeError):
        templating_logger.error(f"Failed to saturate color {hexcolor} by {percent}%")
        return hexcolor

def rotate(hexcolor: str, degrees: float) -> str:
    try:
        c = colour.Color(hexcolor)
        h, s, l = c.get_hsl()
        h = (h + degrees / 360.0) % 1.0
        c.set_hsl((h, s, l))
        return c.hex_l
    except (ValueError, AttributeError):
        templating_logger.error(f"Failed to rotate color {hexcolor} by {degrees} degrees")
        return hexcolor

# ------------------------------------------------
# Contrast check with 'colour' library luminance
# ------------------------------------------------

def luminance(hexcolor: str) -> float:
    """Calculates the relative luminance of a color (0.0 to 1.0)."""
    try:
        return colour.Color(hexcolor).luminance
    except (ValueError, AttributeError):
        templating_logger.error(f"Could not get luminance for color {hexcolor}")
        return 0.0


def contrast(c1: str, c2: str) -> float:
    l1 = luminance(c1)
    l2 = luminance(c2)
    return (max(l1, l2) + 0.05) / (min(l1, l2) + 0.05)


def ensure_contrast(fg: str, bg: str, target: float = 4.5) -> str:
    """Binary search for the closest color to fg that satisfies contrast target against bg."""
    try:
        if contrast(fg, bg) >= target:
            return fg

        fg_oklab = colour.Color(fg).oklab
        bg_lum = luminance(bg)

        if bg_lum < 0.5:
            low_L, high_L = fg_oklab.L, 1.0
        else:
            low_L, high_L = 0.0, fg_oklab.L

        best_L = fg_oklab.L
        for _ in range(15):
            mid_L = (low_L + high_L) / 2
            test_color_oklab_obj = colour.Oklab(mid_L, fg_oklab.a, fg_oklab.b)
            test_color_rgb_norm = colour.XYZ_to_RGB(colour.Oklab_to_XYZ(test_color_oklab_obj)).get_srgb()[0]
            candidate = colour.Color(rgb=test_color_rgb_norm).hex_l
            
            if contrast(candidate, bg) >= target:
                best_L = mid_L
                if bg_lum < 0.5: high_L = mid_L
                else: low_L = mid_L
            else:
                if bg_lum < 0.5: low_L = mid_L
                else: high_L = mid_L
        
        final_oklab_obj = colour.Oklab(best_L, fg_oklab.a, fg_oklab.b)
        final_rgb_norm = colour.XYZ_to_RGB(colour.Oklab_to_XYZ(final_oklab_obj)).get_srgb()[0]
        return colour.Color(rgb=final_rgb_norm).hex_l
    except (ValueError, AttributeError):
        templating_logger.error(f"Could not ensure contrast for fg={fg}, bg={bg}, target={target}")
        return fg

# ------------------------------------------------
# Template expressions (Single-Pass)
# ------------------------------------------------

EXPR_PATTERN = re.compile(r"\{\{(.*?)\}\}")

def render_template(text: str, palette: Dict[str, Any]) -> str:
    """Renders all template expressions in a single regex pass."""
    
    def evaluate_expression(expr_content: str) -> str:
        paren_start = expr_content.find("(")
        if paren_start != -1 and expr_content.endswith(")"):
            name = expr_content[:paren_start].strip()
            args_str = expr_content[paren_start + 1 : -1].strip()
            
            args = [a.strip() for a in args_str.split(",") if a.strip()]
            
            resolved_args = []
            for arg in args:
                if arg in palette:
                    resolved_args.append(palette[arg])
                else:
                    try:
                        resolved_args.append(float(arg))
                    except ValueError:
                        resolved_args.append(arg)

            if name == "rgba":
                if len(resolved_args) < 1: raise ValueError("rgba() requires at least one argument (color)")
                return rgba(resolved_args[0], resolved_args[1] if len(resolved_args) > 1 else 1.0)
            elif name == "strip_hash":
                if len(resolved_args) < 1: raise ValueError("strip_hash() requires one argument (color)")
                return strip_hash(resolved_args[0])
            elif name == "hyprrgb":
                if len(resolved_args) < 1: raise ValueError("hyprrgb() requires one argument (color)")
                return hyprrgb(resolved_args[0])
            elif name == "lighten":
                if len(resolved_args) < 2: raise ValueError("lighten() requires two arguments (color, percent)")
                return lighten(resolved_args[0], resolved_args[1])
            elif name == "darken":
                if len(resolved_args) < 2: raise ValueError("darken() requires two arguments (color, percent)")
                return darken(resolved_args[0], resolved_args[1])
            elif name == "mix":
                if len(resolved_args) < 3: raise ValueError("mix() requires three arguments (color1, color2, percent)")
                return mix(resolved_args[0], resolved_args[1], resolved_args[2])
            elif name == "saturate":
                if len(resolved_args) < 2: raise ValueError("saturate() requires two arguments (color, percent)")
                return saturate(resolved_args[0], resolved_args[1])
            elif name == "rotate":
                if len(resolved_args) < 2: raise ValueError("rotate() requires two arguments (color, degrees)")
                return rotate(resolved_args[0], resolved_args[1])
            elif name == "ensure_contrast":
                if len(resolved_args) < 3: raise ValueError("ensure_contrast() requires three arguments (fg, bg, target_ratio)")
                return ensure_contrast(resolved_args[0], resolved_args[1], resolved_args[2])
            else:
                templating_logger.warning(f"Unknown function: {name}")
                return f"{{{{{expr_content}}}}}"

        if expr_content in palette:
            return str(palette[expr_content])
        
        templating_logger.warning(f"Variable or function not found: {expr_content}")
        return f"{{{{{expr_content}}}}}"

    def replace_match(match: re.Match) -> str:
        expr_content = match.group(1)
        try:
            return evaluate_expression(expr_content)
        except Exception as e:
            templating_logger.error(f"Error evaluating '{{{{{expr_content}}}}}': {e}")
            return f"{{{{{expr_content}}}}}"

    return EXPR_PATTERN.sub(replace_match, text)


# ------------------------------------------------
# Resolve derived palette expressions
# ------------------------------------------------

def resolve_palette(palette: Dict[str, Any], max_depth: int = 10) -> Dict[str, Any]:
    """Resolves nested references in the palette with cycle detection."""
    
    for _ in range(max_depth):
        changed = False
        for k, v in palette.items():
            if isinstance(v, str) and "{{" in v:
                try:
                    new = render_template(v, palette)
                    if new != v:
                        palette[k] = new
                        changed = True
                except (KeyError, RuntimeError, ValueError, TypeError):
                    continue
        
        if not changed:
            return palette

    unresolved = [k for k, v in palette.items() if isinstance(v, str) and "{{" in v]
    if unresolved:
        templating_logger.warning(f"Circular dependency or too deep nesting in palette for keys: {unresolved}")
    
    return palette

# ------------------------------------------------
# xterm 256 colors
# ------------------------------------------------

def generate_xterm256() -> Dict[str, str]:
    colors = {}
    steps = [0, 95, 135, 175, 215, 255]
    index = 16
    for r in range(6):
        for g in range(6):
            for b in range(6):
                colors[f"xterm.{index}"] = rgb_to_hex(steps[r], steps[g], steps[b])
                index += 1
    for i in range(24):
        level = 8 + i * 10
        colors[f"xterm.{232+i}"] = rgb_to_hex(level, level, level)
    return colors


def nearest_xterm256(hexcolor: str, xterm_palette: Dict[str, str]) -> Tuple[int, str, float]:
    best_index = -1
    best_color = ""
    best_dist = float("inf")
    for name, col in xterm_palette.items():
        d = color_distance(hexcolor, col)
        if d < best_dist:
            best_dist = d
            best_index = int(name.split(".")[1])
            best_color = col
    return best_index, best_color, best_dist
