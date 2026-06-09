# AGENTS.md — authoring a new theme

You are an LLM agent helping a user create a new theme in this repository. This
file is your brief. Follow it directly.

For what the project is and how the build pipeline works, read `README.md`. The
short version: this repo is the theme build tool for
[Hyprkarl](https://github.com/KarlJussila/hyprkarl). A **theme** is generated
from a single **palette** — a YAML file of colors. Everything downstream
(terminals, AGS bar, rofi, mako, Hyprland, GTK, Qt, …) is rendered from that one
palette. **So authoring a new theme is almost entirely about writing a good
`palette.yaml`.**

Your task, almost always, is to **translate a reference color scheme the user
provides into the palette format** — typically a terminal colorscheme
(Alacritty/Kitty/iTerm/base16/etc.), but any source with a background, a
foreground, and a set of accent colors works. If the user hasn't given you a
reference, ask for one (or for the mood/colors they want) before writing the
palette. The rest of this document tells you how.

---

## 1. The workflow

```bash
# 1. Write palettes/<name>/palette.yaml  (see §2–§4)

# 2. Preview the colors in the terminal (show the user)
python preview_palette.py <name>

# 3. Generate the theme
python generate.py <name>                   # writes output/<name>/

# 4. Confirm it generates cleanly
python -m pytest tests/

# 5. (optional) install into a Hyprkarl checkout and activate
export HYPRKARL_PATH=~/.local/share/hyprkarl
./sync_theme.sh <name>
hk-theme set <name>
```

Most themes need **only** `palettes/<name>/palette.yaml`. Per-palette template
overrides and wallpapers are optional (see §6).

---

## 2. Palette structure

A palette has six groups. Any value may be a literal hex string (`"#rrggbb"`) or
a Jinja2 expression that references another palette value and/or calls a color
function (see §5). Values are resolved over multiple passes, so derived values
can reference other derived values.

### `base` — surfaces and text

| Key | Meaning | Typical source |
|---|---|---|
| `background` | Deepest color; the terminal/desktop background | scheme background |
| `layer0`–`layer4` | Layered surfaces, progressively lighter (`layer0` == background) | `lighten(background, 3/7/10/14)`, or hand-picked surface colors |
| `surface_soft` / `surface` / `surface_alt` | Semantic aliases, usually `layer1` / `layer2` / `layer4` | derived |
| `foreground` | Primary text | scheme foreground |
| `foreground_muted` | Secondary/dimmer text | `darken(foreground, ~13)` or a "comment" gray |
| `foreground_dim` | Faint text (e.g. inactive) | `darken(foreground, ~30)` |

### `ansi` — the 8 normal terminal colors

`black red green yellow blue magenta cyan white`. Map these **directly** from the
reference scheme's normal colors (color0–color7).

### `bright` — the 8 bright terminal colors

Same keys as `ansi`. Map from the scheme's bright colors (color8–color15). **Any
missing key is auto-derived as `lighten(ansi.<key>, 20)`** — so you can omit the
whole group, or only specify the ones you want to pin (e.g. `bright.black`).

### `accent` — identity colors (`primary`, `secondary`, `tertiary`)

Each accent has three shades:

```yaml
accent:
  primary:
    base:   "{{ansi.magenta}}"                       # the theme's signature hue
    soft:   "{{darken(accent.primary.base, 25)}}"    # muted variant
    bright: "{{bright.magenta}}"                      # vivid variant
```

- **primary** — the theme's signature/identity color (what makes it recognizable).
- **secondary** — the main contrasting accent.
- **tertiary** — a calmer/semantic accent.

Pick the three `base` colors from the `ansi` group (occasionally a literal). A
good default for `soft` is `darken(base, 25)` and for `bright` the matching
`bright.<color>`.

### `status` — semantic state colors

`success warning error urgent`. Conventionally green / yellow / red / bright-red,
sourced from `ansi`/`bright` or the accents:

```yaml
status:
  success: "{{ansi.green}}"
  warning: "{{ansi.yellow}}"
  error:   "{{ansi.red}}"
  urgent:  "{{bright.red}}"
```

### `ui` — semantic UI roles

| Key | Meaning | Common value |
|---|---|---|
| `cursor` | Cursor color | scheme cursor, or `base.foreground` |
| `text` | Default UI text | `{{base.foreground}}` |
| `text_secondary` | Secondary UI text | `{{accent.tertiary.base}}` |
| `selection_bg` / `selection_fg` | Selection highlight | `base.layer4` / `base.foreground` |
| `panel` | Panel/surface background | `{{base.surface}}` |
| `border` | Primary border | `{{accent.primary.base}}` |
| `border_inner` | Secondary/inner border | a muted gray or second accent |
| `border_soft` | Muted border | `{{accent.primary.soft}}` |
| `highlight` | Active/highlight color | `{{accent.primary.bright}}` |

---

## 3. Generating a palette from a reference color scheme

This is the recommended path. Given a reference scheme, follow these steps.

**Step 1 — Extract the source colors.** From the reference, pull:
`background`, `foreground`, `cursor` (if present), `selection` bg/fg (if
present), and the 16 terminal colors (`color0`–`color15`). base16 schemes give
you `base00`–`base0F`; standard terminal configs give you the 16 directly.

**Step 2 — Fill the obvious 1:1 mappings.**

| Palette key | Source |
|---|---|
| `base.background` | scheme `background` |
| `base.foreground` | scheme `foreground` |
| `ansi.{black…white}` | `color0`–`color7` |
| `bright.{black…white}` | `color8`–`color15` (omit any you want auto-derived) |
| `ui.cursor` | scheme cursor (else `base.foreground`) |
| `ui.selection_bg` / `ui.selection_fg` | scheme selection (else `base.layer4` / `base.foreground`) |

**Step 3 — Derive the surface layers.** If the scheme ships explicit surface
shades (many base16 schemes do — `base01`/`base02`), use them for `layer1`–
`layer4`. Otherwise derive them: `layer1 = "{{lighten(base.background, 3)}}"`,
then `7`, `10`, `14`. Keep `layer0 = "{{base.background}}"`.

**Step 4 — Derive the muted foregrounds.** Use the scheme's "comment"/gray color
for `foreground_muted` if it has one; otherwise `darken(base.foreground, 13)`
and `darken(base.foreground, 30)` for muted/dim.

**Step 5 — Choose the accents.** This is the one judgment call. Pick:
- **primary.base** — the scheme's most identifying hue (its "brand" color).
- **secondary.base** — a strong contrasting hue.
- **tertiary.base** — a calmer third hue.

Source each from `ansi.*` and fill `soft`/`bright` with `darken(base, 25)` and
`bright.<color>`. When in doubt, look at how `palettes/hyprkarl`,
`palettes/gruvbox`, and `palettes/everforest` assign accents — they are the
reference implementations.

**Step 6 — Wire up `status` and `ui`** using the conventional mappings in §2.
Prefer expressions (`{{ansi.green}}`, `{{accent.primary.base}}`) over duplicated
literals so the palette stays internally consistent.

**Step 7 — Check contrast.** Text colors must be readable on their backgrounds.
Where a chosen color may be too low-contrast, wrap it with `ensure_contrast`,
e.g. `"{{ensure_contrast(accent.tertiary.base, base.surface, 4.5)}}"`.

**Step 8 — Generate, preview, and iterate** (§1). `preview_palette.py` is the
fast feedback loop; `generate.py` produces the full theme.

---

## 4. A minimal starting template

```yaml
base:
  background: "#1e1e2e"
  layer0: "{{base.background}}"
  layer1: "{{lighten(base.layer0, 3)}}"
  layer2: "{{lighten(base.layer0, 7)}}"
  layer3: "{{lighten(base.layer0, 10)}}"
  layer4: "{{lighten(base.layer0, 14)}}"
  surface_soft: "{{base.layer1}}"
  surface: "{{base.layer2}}"
  surface_alt: "{{base.layer4}}"
  foreground: "#cdd6f4"
  foreground_muted: "{{darken(base.foreground, 13)}}"
  foreground_dim: "{{darken(base.foreground, 30)}}"

ansi:        # map color0–color7 here
  black: "#45475a"
  red: "#f38ba8"
  green: "#a6e3a1"
  yellow: "#f9e2af"
  blue: "#89b4fa"
  magenta: "#f5c2e7"
  cyan: "#94e2d5"
  white: "#bac2de"

# bright: omitted — auto-derived as lighten(ansi.*, 20). Pin keys only if needed.

accent:
  primary:
    base: "{{ansi.blue}}"
    soft: "{{darken(accent.primary.base, 25)}}"
    bright: "{{bright.blue}}"
  secondary:
    base: "{{ansi.magenta}}"
    soft: "{{darken(accent.secondary.base, 25)}}"
    bright: "{{bright.magenta}}"
  tertiary:
    base: "{{ansi.green}}"
    soft: "{{darken(accent.tertiary.base, 25)}}"
    bright: "{{bright.green}}"

status:
  success: "{{ansi.green}}"
  warning: "{{ansi.yellow}}"
  error: "{{ansi.red}}"
  urgent: "{{bright.red}}"

ui:
  cursor: "{{base.foreground}}"
  text: "{{base.foreground}}"
  text_secondary: "{{accent.tertiary.base}}"
  selection_bg: "{{base.layer4}}"
  selection_fg: "{{base.foreground}}"
  panel: "{{base.surface}}"
  border: "{{accent.primary.base}}"
  border_inner: "{{ansi.black}}"
  border_soft: "{{accent.primary.soft}}"
  highlight: "{{accent.primary.bright}}"
```

---

## 5. Color functions

Usable as functions (`lighten(x, 10)`) or Jinja2 filters (`x | lighten(10)`):

| Function | Effect |
|---|---|
| `lighten(c, pct)` / `darken(c, pct)` | Shift HSL lightness by ±pct |
| `saturate(c, pct)` | Shift HSL saturation |
| `rotate(c, deg)` | Rotate hue by degrees |
| `mix(c1, c2, pct)` | Blend `pct`% of `c2` into `c1` |
| `ensure_contrast(fg, bg, target=4.5)` | Nudge `fg` until it meets a WCAG contrast ratio against `bg` |
| `contrast(c1, c2)` / `luminance(c)` | Measure contrast ratio / relative luminance |
| `rgba(c, alpha)` | `rgba(r,g,b,alpha)` string |
| `hyprrgb(c)` | `rgb(rrggbb)` (Hyprland format) |
| `strip_hash(c)` | hex without the leading `#` |

Percentages are absolute HSL points (e.g. `lighten(c, 10)` adds 0.10 to
lightness), not relative.

---

## 6. Optional: template overrides and wallpapers

The base templates in `templates/` apply to every palette and derive all their
colors from the palette, so most themes need no overrides. Add files under
`palettes/<name>/templates/` only when:

- the base template's color choices don't look good for your palette, or
- you want structurally different output for a tool.

A palette-specific file at the same relative path **replaces** the base one.

To ship wallpapers and preview screenshots with the theme, add:

- `palettes/<name>/templates/wallpapers/` — wallpaper images (copied verbatim
  into the theme). By convention `01-*` is the primary wallpaper. **Only include
  images you have the right to redistribute.**
- `palettes/<name>/templates/screenshots/` — `busy.png`, `launcher.png`,
  `menu.png`, `wallpapers.png` previews.

---

## 7. Definition of done

- `python generate.py <name>` succeeds and `output/<name>/` looks right.
- `python -m pytest tests/` passes (validates that the palette generates cleanly;
  the GTK build test is skipped without `sassc`).
- Text is readable on its backgrounds; accents are distinct and on-theme.
- Derived values use expressions rather than duplicated literals where practical.
