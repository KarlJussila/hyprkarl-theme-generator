# theme-generator

The theme build tool for [**Hyprkarl**](https://github.com/KarlJussila/hyprkarl)
— a desktop configuration for CachyOS + Hyprland.

A Hyprkarl theme is a directory of coordinated config files (terminals, AGS bar,
rofi, mako, Hyprland, GTK, Qt, …) that `hk-theme set` swaps in to restyle the
whole desktop. Writing all of those files by hand and keeping their colors in
sync is tedious. This tool generates a complete theme from a **single YAML color
palette**: define your colors once, and it renders every config Hyprkarl needs.

![Desktop](palettes/hyprkarl/templates/screenshots/busy.png)

<p align="center">
  <img src="palettes/hyprkarl/templates/screenshots/launcher.png" width="49%" alt="Launcher" />
  <img src="palettes/hyprkarl/templates/screenshots/menu.png" width="49%" alt="Menu" />
</p>

## Where this fits in Hyprkarl

```
palettes/<name>/palette.yaml   ──►  python generate.py <name>  ──►  output/<name>/
                                                                        │
                                          ./sync_theme.sh <name>        │
                                                                        ▼
                                   ~/.local/share/hyprkarl/themes/<name>/
                                                                        │
                                                hk-theme set <name>     ▼
                                                                  live desktop
```

This repo produces the contents of a `themes/<name>/` directory; Hyprkarl
consumes it. See Hyprkarl's [themes documentation](https://github.com/KarlJussila/hyprkarl/blob/main/docs/themes.md)
for how themes are structured and switched on the consuming side.

The three palettes here — **hyprkarl**, **gruvbox**, and **everforest** — match
the three themes shipped with Hyprkarl.

## What a generated theme includes

From one palette, a single run renders every config a Hyprkarl theme uses:

| Category | Tools |
|---|---|
| Terminals | Alacritty, Kitty, Ghostty, foot |
| Launcher / bar | Rofi, AGS bar (`bar.scss`, `bar-layout.ts`) |
| Notifications | mako |
| Window manager | Hyprland, Hyprlock, hyprtoolkit |
| File manager | yazi |
| Editor | Neovim colorscheme |
| System monitor | btop |
| GTK | GTK 3 + GTK 4 theme bundle (compiled from [Colloid](https://github.com/vinceliuice/Colloid-gtk-theme)) |
| Qt | qt5ct / qt6ct |
| Misc | icon theme + recolored symbolic icons, wallpapers |

## Requirements

- **Python 3.9+**
- Python packages (see `requirements.txt`): `jinja2`, `colour`, `pyyaml`
- **`sassc`** — required only for GTK theme generation. Install via your system
  package manager (e.g. `pacman -S sassc`, `apt install sassc`). If `sassc` is
  missing, GTK generation fails but the rest of the pipeline is unaffected.

```bash
pip install -r requirements.txt
```

## Usage

```bash
# Render a palette into output/<palette>/
python generate.py hyprkarl

# Render into a custom directory
python generate.py hyprkarl -o /path/to/dir

# Verbose logging
python generate.py hyprkarl -v

# Preview a palette's colors in the terminal before generating
python preview_palette.py hyprkarl
```

Generated files land in `output/<palette>/` (git-ignored — it's build output;
regenerate it any time).

### Syncing into your Hyprkarl install

`sync_theme.sh` rsyncs a generated theme into your Hyprkarl checkout's
`themes/` directory. Point `HYPRKARL_PATH` at your Hyprkarl root, then:

```bash
export HYPRKARL_PATH=~/.local/share/hyprkarl
./sync_theme.sh hyprkarl            # theme name defaults to palette name
./sync_theme.sh hyprkarl mytheme    # or override the target theme name
```

Afterwards, activate it from the Hyprkarl side with `hk-theme set <name>`.

## How it works

1. **Palette loading** (`palette_utils.py`): reads the nested YAML palette,
   resolves Jinja2 expressions inside it over multiple passes (so values can
   reference other values), then flattens to a dot-notation dict
   (`base.background`, `ansi.red`, …). xterm-256 colors are injected as
   `xterm.16` … `xterm.255`.
2. **Template collection** (`generate.py`): merges base `templates/` with
   per-palette `palettes/<name>/templates/` overrides (palette-specific wins).
3. **Rendering**: files with extensions `.theme .toml .lua .ini .conf .rasi
   .css .scss .svg` are rendered as Jinja2 templates against the palette
   context; everything else (wallpapers, screenshots) is copied verbatim.
4. **GTK build** (`colloid.py`): injects palette colors into the vendored
   Colloid SCSS source and compiles dark GTK 3/4 CSS with `sassc`; SVG assets
   are recolored to match.

## Palette format

A palette is the sole input to generation. Colors are organized into semantic
groups, and any value may reference another value or call a color function via
a Jinja2 expression:

```yaml
base:
  background: "#1b1519"
  layer0: "{{base.background}}"
  layer1: "{{lighten(base.layer0, 3)}}"   # derived from another value
  foreground: "#d2ccd2"
  foreground_muted: "{{darken(base.foreground, 13)}}"

ansi:      # 8 standard ANSI terminal colors
bright:    # bright variants; auto-derived as lighten(ansi.*, 20) for any missing key
accent:    # primary / secondary / tertiary, each with base / soft / bright
status:    # success / warning / error / urgent
ui:        # semantic UI colors (cursor, border, selection, panel, …)
```

**Available color functions** (usable as functions or Jinja2 filters):
`lighten`, `darken`, `mix`, `saturate`, `rotate`, `rgba`, `hyprrgb`,
`strip_hash`, `contrast`, `luminance`, and `ensure_contrast` (binary-searches
for a color near the foreground that meets a target WCAG contrast ratio).

## Adding a palette / theme

1. Create `palettes/<name>/palette.yaml` following the structure above.
2. Optionally add `palettes/<name>/templates/` to override any base template
   for that palette — including a `wallpapers/` directory for the theme's
   wallpapers and `screenshots/` for previews.
3. Run `python generate.py <name>` and inspect `output/<name>/`.
4. Run `python -m pytest tests/` to confirm the palette generates cleanly.
5. `./sync_theme.sh <name>` to install it into Hyprkarl, then `hk-theme set <name>`.

## Development

```bash
python -m pytest tests/                 # run all tests
python -m pytest tests/test_palette_utils.py   # a single file

# Validate that every palette generates without errors
python -c "from validation import validate_repository; print(validate_repository())"
```

The Colloid GTK build test is skipped unless `sassc` is installed.

### Repository layout

| Path | Role |
|---|---|
| `generate.py` | Entry point: template collection, rendering, GTK build orchestration |
| `palette_utils.py` | Palette loading, recursive resolution, Jinja2 color functions |
| `colloid.py` | Colloid GTK theme compilation via `sassc` |
| `validation.py` | Validates all palettes by generating to temp dirs |
| `preview_palette.py` | Terminal color preview for a palette |
| `sync_theme.sh` | rsync a generated theme into a Hyprkarl checkout |
| `templates/` | Base templates shared across all palettes |
| `palettes/<name>/` | A palette's `palette.yaml`, template overrides, wallpapers, screenshots |
| `vendor/colloid/` | Vendored Colloid GTK source (pinned commit, GPL-3.0) |

## Credits & license

This project vendors the [Colloid GTK theme](https://github.com/vinceliuice/Colloid-gtk-theme)
by Vince Liu for GTK theming. Because Colloid is GPL-3.0, this repository is
licensed under the **GNU General Public License v3.0** — see [LICENSE](LICENSE).
