import os
import tempfile
import yaml
import re
import colorsys
import math
import copy
from pathlib import Path
from typing import Dict, Any, Tuple, Callable, Optional, Union
import colour
import jinja2

# Regex to parse Jinja2 expressions like {{ ... }}
EXPR_PATTERN = re.compile(r"\{\{(.*?)\}\}")

# Regex to parse function calls within a Jinja2 expression (simplified)
# This captures function name and arguments. It's not a full parser and assumes
# arguments are simple or already resolved Jinja2 expressions.
# It's designed to handle cases like 'function(arg1, arg2)'
FUNCTION_CALL_PARSE = re.compile(r"^\s*(\w+)\s*\((.*)\)\s*$")

# Configure logging for the templating engine
import logging
templating_logger = logging.getLogger(__name__)

# ------------------------------------------------
# Format colors
# ------------------------------------------------

def clamp(v: float) -> int:
    return max(0, min(255, int(round(v))))

def hex_to_rgb(hexcolor: str) -> Tuple[int, int, int]:
    """Converts a hex color string to an RGB tuple (0-255)."""
    try:
        rgb_c = colour.Color(hexcolor).rgb
        return (clamp(rgb_c[0] * 255), clamp(rgb_c[1] * 255), clamp(rgb_c[2] * 255))
    except (ValueError, AttributeError):
        templating_logger.error(f"Invalid hex color format: {hexcolor}")
        return (0, 0, 0)


def rgb_to_hex(r: int, g: int, b: int) -> str:
    """Converts an RGB tuple (0-255) to a hex color string."""
    return colour.Color(rgb=(r/255, g/255, b/255)).hex_l


def luminance(hexcolor: str) -> float:
    """Calculates the relative luminance of a color (0.0 to 1.0)."""
    try:
        return colour.Color(hexcolor).luminance
    except (ValueError, AttributeError):
        templating_logger.error(f"Could not get luminance for color {hexcolor}")
        return 0.0


# ------------------------------------------------
# Jinja2 Environment Setup & Color Functions
# ------------------------------------------------

def rgba(hexcolor: str, alpha: float = 1.0) -> str:
    r, g, b = hex_to_rgb(hexcolor)
    return f"rgba({r},{g},{b},{alpha})"


def strip_hash(hexcolor: str) -> str:
    """Returns the hex color string without the leading '#'."""
    return hexcolor.lstrip("#")


def hyprrgb(hexcolor: str) -> str:
    return f"rgb({hexcolor.lstrip('#')})"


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

# Initialize Jinja2 Environment
env = jinja2.Environment(undefined=jinja2.StrictUndefined)

COLOR_FUNCTIONS = {
    "rgba": rgba,
    "strip_hash": strip_hash,
    "hyprrgb": hyprrgb,
    "lighten": lighten,
    "darken": darken,
    "mix": mix,
    "saturate": saturate,
    "rotate": rotate,
    "ensure_contrast": ensure_contrast,
    "contrast": contrast,
    "luminance": luminance,
}

env.globals.update(COLOR_FUNCTIONS)
env.filters.update(COLOR_FUNCTIONS)


# ------------------------------------------------
# Palette loading & Recursive Resolution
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


def resolve_recursive(obj: Any, context: Dict[str, Any]) -> Any:
    """Recursively resolves Jinja2 expressions in strings within a data structure."""
    if isinstance(obj, str) and "{{" in obj:
        try:
            return env.from_string(obj).render(context)
        except Exception as e:
            # If resolution fails (e.g. variable not yet available), keep as-is for next pass
            return obj
    elif isinstance(obj, dict):
        return {k: resolve_recursive(v, context) for k, v in obj.items()}
    elif isinstance(obj, list):
        return [resolve_recursive(v, context) for v in obj]
    return obj


def resolve_recursive_in_place(obj: Any, root_context: Dict[str, Any]) -> Any:
    """Resolve nested values against the progressively updated palette for this pass."""
    if isinstance(obj, dict):
        for k, v in obj.items():
            obj[k] = resolve_recursive_in_place(v, root_context)
        return obj
    if isinstance(obj, list):
        for i, v in enumerate(obj):
            obj[i] = resolve_recursive_in_place(v, root_context)
        return obj
    if isinstance(obj, str) and "{{" in obj:
        try:
            return env.from_string(obj).render(root_context)
        except Exception:
            return obj
    return obj


def resolve_palette(palette: Dict[str, Any], max_depth: int = 10) -> Dict[str, Any]:
    """Resolves all derived expressions in the palette using multiple passes."""
    current = copy.deepcopy(palette)
    for _ in range(max_depth):
        new = copy.deepcopy(current)
        resolve_recursive_in_place(new, new)
        if new == current:
            return new
        current = new
    
    # Check for unresolved expressions
    flat = flatten(current)
    unresolved = [k for k, v in flat.items() if isinstance(v, str) and "{{" in v]
    if unresolved:
        templating_logger.warning(f"Circular dependency or too deep nesting in palette for keys: {unresolved}")
    
    return current


def load_palette(path: Union[str, Any]) -> Dict[str, Any]:
    """Loads a YAML palette file, resolves all expressions, and returns a flat dictionary."""
    with open(path, 'r') as f:
        palette = yaml.safe_load(f)

    # Auto-generate bright versions if missing
    if "ansi" in palette:
        if "bright" not in palette:
            palette["bright"] = {}
        for name in palette["ansi"]:
            if name not in palette["bright"]:
                # Use a template string for deferred resolution
                palette["bright"][name] = f"{{{{ ansi.{name} | lighten(20) }}}}"

    # Resolve recursively (returns nested dict)
    palette = resolve_palette(palette)
    
    # Generate flattened version for templates and xterm
    flat = flatten(palette)
    flat.update(generate_xterm256())

    return flat


def write_atomic_text(path: Path, text: str) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.NamedTemporaryFile("w", delete=False, dir=path.parent) as handle:
        handle.write(text)
        temp_name = handle.name
    os.replace(temp_name, path)


def build_jinja2_context(flat_palette: Dict[str, Any]) -> Dict[str, Any]:
    """Convert a flat palette dict to a Jinja2-ready context with both flat and nested keys.

    Call once per generation run and pass the result to all render_template calls.
    """
    context = dict(flat_palette)
    nested: Dict[str, Any] = {}
    for k, v in flat_palette.items():
        parts = k.split(".")
        d = nested
        for part in parts[:-1]:
            if part not in d:
                d[part] = {}
            d = d[part]
        d[parts[-1]] = v
    context.update(nested)
    return context


def render_template(text: str, context: Dict[str, Any], raise_on_error: bool = False) -> str:
    """Render a Jinja2 template against a pre-built context (from build_jinja2_context)."""
    try:
        return env.from_string(text).render(context)
    except Exception as e:
        templating_logger.error(f"Template rendering failed: {e}")
        if raise_on_error:
            raise
        return text


def resolve_reference_map(
    raw: Dict[str, str],
    is_terminal: Callable[[str], bool],
    deref: Callable[[str, Dict[str, str]], Optional[str]],
) -> Dict[str, str]:
    """Iteratively resolve a flat str→str map until stable or no further progress.

    is_terminal(value) → True when a value needs no further resolution.
    deref(value, resolved) → the resolved string, or None if not yet resolvable.
    Unresolvable entries (circular or missing refs) are omitted from the output.
    """
    resolved: Dict[str, str] = {}
    pending = dict(raw)
    for _ in range(len(pending) + 1):
        progress = False
        for name, value in list(pending.items()):
            if is_terminal(value):
                resolved[name] = value
                del pending[name]
                progress = True
                continue
            target = deref(value, resolved)
            if target is not None:
                resolved[name] = target
                del pending[name]
                progress = True
        if not pending or not progress:
            break
    return resolved


# ------------------------------------------------
# xterm 256 colors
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
