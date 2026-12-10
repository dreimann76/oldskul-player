# Creating a skin

OldSkul Player's appearance is entirely declarative. A skin is a folder
under `src/oldskul/themes/` holding a `theme.json` and its artwork. Add
the folder, register its package data, and the skin appears in
**View ▸ Theme**.

**A skin may not contain executable code.** The theme package's
`__init__.py` must be empty. Themes are discovered by reading
`theme.json`; the package is never imported, so a skin cannot run
anything.

---

## 1. The folder

```
src/oldskul/themes/<yourname>/
    __init__.py        # empty
    theme.json
    *.svg              # your artwork
```

Register the artwork so it is packaged:

```toml
# pyproject.toml
[tool.setuptools.package-data]
"oldskul.themes.<yourname>" = ["*.svg", "*.json"]
```

Then re-run `.\scripts\setup.ps1` and restart the app. The skin shows up
in **View ▸ Theme** automatically — nothing else to wire up.

---

## 2. The manifest

`theme.json` has four required sections and one optional one.

```json
{
  "name": "yourname",
  "display_name": "Your Skin",
  "colors": { ... },
  "fonts":  { ... },
  "assets": { ... },
  "widgets": { ... }
}
```

### `colors` — the palette

Nineteen colours are **required**. Six more are optional; a missing one
falls back to a sensible default derived from the rest.

| Colour | Purpose |
|---|---|
| `window_bg` | window and widget background |
| `panel_bg` | panel background |
| `text_primary` / `text_secondary` | body and dimmed text |
| `accent` | highlights, sliders, the spectrum bars |
| `button_bg` / `button_hover_bg` / `button_pressed_bg` | button states |
| `button_disabled_fg` / `button_disabled_bg` | disabled buttons |
| `border` | default border colour |
| `menu_bg` / `status_bg` | menu bar and status bar |
| `lcd_bg` / `lcd_fg` | the readout's well and its text |
| `lcd_inset_top` / `lcd_inset_bottom` | the bezel gradient (legacy skins) |
| `scanline` | the CRT scanline colour (legacy skins) |
| `slider_track` | *optional* — groove colour, defaults to `button_bg` |
| `slider_handle` | *optional* — handle colour, defaults to `accent` |
| `accent_hover` | *optional* — border colour on button hover |
| `selection_bg` / `selection_fg` | *optional* — playlist selection colours, default to `accent` / `window_bg` |
| `spectrum_bg` | *optional* — visualiser background, defaults to `#0a0a0a` |
| `peak_indicator` | *optional* — peak marker colour, defaults to `#ffffff` |

### `fonts` — the typography

```json
"fonts": {
  "ui_family": "Segoe UI, Inter, sans-serif",
  "ui_size": 9,
  "mono_family": "Consolas, Courier New, monospace",
  "title_size": 14,
  "time_size": 10,
  "meta_size": 10
}
```

`ui_family` and `mono_family` are CSS-ish font stacks; the first family
is used for the LCD. Sizes are in points.

### `assets` — the artwork

Eight filenames are **required**:

```json
"assets": {
  "background_tile": "background.svg",
  "icon_prev": "icon_prev.svg",
  "icon_play": "icon_play.svg",
  "icon_pause": "icon_pause.svg",
  "icon_stop": "icon_stop.svg",
  "icon_next": "icon_next.svg",
  "icon_speaker": "icon_speaker.svg",
  "icon_muted": "icon_muted.svg"
}
```

You may declare **any number of extra assets**. They are looked up by
name, so a skin can ship whatever it needs:

| Extra key | Meaning |
|---|---|
| `icon_play_hover`, `icon_play_pressed`, `icon_play_disabled` | per-state artwork for the play button (and likewise for `icon_prev`, `icon_next`, `icon_stop`, `icon_speaker`, `icon_muted`, `icon_pause`) |
| `slider_track`, `slider_handle` | slider artwork |
| `lcd_frame`, `panel_frame` | 9-sliced frame graphics (see below) |
| `runes`, `panel_texture` | tiled overlay for a panel |

Per-state artwork is opt-in per state: declare `icon_play_hover` and the
button shows it while hovered, and falls back to `icon_play` in every
other state.

**Asset filenames may be nested.** `"background_tile": "assets/metal.svg"`
resolves to `<theme>/assets/metal.svg`. Keep your artwork in a
subdirectory if you like — just mirror it in the package layout and the
bundler will follow it.

> **Unknown keys are an error.** A typo like `bar_gapp_px` raises
> `ThemeError` rather than being silently ignored, so a mistyped skin
> fails loudly instead of rendering subtly wrong.

### `widgets` — per-widget appearance

**Entirely optional.** Omit it and the theme renders exactly as it did
before Phase 7 — the defaults are derived from the theme's own colours,
so a legacy `theme.json` is not just valid, it is pixel-identical.

```json
"widgets": {
  "lcd": {
    "bezel": {
      "gradient": [
        {"position": 0.0, "color": "#141430"},
        {"position": 0.5, "color": "#0d0d1c"},
        {"position": 1.0, "color": "#1c1c38"}
      ],
      "border_top": "#00e5ff",
      "border_bottom": "#ff2e88",
      "border_width": 1,
      "texture": "lcd_texture",
      "texture_alpha": 1.0
    },
    "well_color": "#04040c",
    "well_inset": 2,
    "scanlines": true,
    "scanline_color": "#00e5ff",
    "scanline_alpha": 0.10,
    "scanline_spacing": 3,
    "text_color": "#7ff3ff"
  },
  "transport": {
    "width": 52,
    "height": 44,
    "icon_size": 34
  },
  "slider": {
    "track_asset": "slider_track",
    "handle_asset": "slider_handle",
    "groove_height": 8,
    "handle_width": 16,
    "handle_height": 16
  },
  "spectrum": {
    "background": "#04040c",
    "border_top": "#00e5ff",
    "border_bottom": "#ff2e88",
    "gradient": [
      {"position": 0.0, "color": "#0a0a1a"},
      {"position": 1.0, "color": "#141428"}
    ],
    "bar_gap_ratio": 0.16,
    "bar_min_height": 0,
    "bar_gradient": [
      {"position": 0.0, "color": "#00e5ff"},
      {"position": 1.0, "color": "#ff2e88"}
    ],
    "bar_gradient_alpha": 0.85,
    "peak_indicator": true,
    "peak_color": "#ff2e88",
    "peak_height": 2,
    "peak_decay": 0.94
  },
  "playlist": {
    "frame_art": "panel_frame",
    "frame_slice": 10
  }
}
```

Notes on the fiddly bits:

- **Gradients** are vertical, `position` runs 0 (top) to 1 (bottom). A
  gradient replaces the solid fill.
- **`texture`** names an *asset key*, not a filename. The image is tiled
  over the panel. `texture_scale` shrinks the tile first (a 128px tile at
  `0.35` becomes ~45px) and `texture_alpha` fades it. The texture is
  painted *under* the panel's content, so it never obscures text.
- **`frame_art`** names an asset key holding a 9-sliced frame graphic,
  and `frame_slice` is the cut thickness in source pixels. The corners
  are drawn 1:1 and the edges are stretched, so a square source can
  frame a widget of any shape — a rivet on a corner stays round however
  wide the frame ends up. Use it for `widgets.lcd.frame_art` (the bezel)
  and `widgets.playlist.frame_art` (the list frame).
- **`track_asset` / `handle_asset`** likewise name asset keys. Slider
  artwork is applied through QSS, so author the SVGs at the exact pixel
  size of the handle (`handle_width` × `handle_height`); the groove tile
  repeats horizontally and must be seamless. QSS does not scale
  background images, so a handle graphic drawn on a larger canvas has to
  be pre-cropped and pre-sized — see
  `src/oldskul/themes/relic/assets/DERIVED.md` for how the Relic skin
  did it.
- **`bar_gradient`** paints each bar from bottom to top. Leave it out
  for flat bars in the accent colour.
- **`bar_gap_px`** sets the gap between bars in pixels and overrides
  `bar_gap_ratio`, which is a proportion of the bar width.
- **`peak_indicator`** draws a thin marker at the highest recent value of
  each bar. It is only visible when the bar falls away from its peak, so
  `peak_decay` should be slower than the analyser's own smoothing
  (which is 0.72 per frame).

---

## 3. What is drawn by QSS and what is painted

Most of the window is standard Qt widgets styled with QSS: the menu bar,
labels, buttons, sliders, the playlist list. Those follow your
`colors` and `fonts` automatically.

Three widgets paint themselves, because QSS cannot express what they do:

| Widget | Paints |
|---|---|
| `LcdDisplay` | bezel gradient, inset well, scanline overlay, texture |
| `SpectrumVisualizer` | background gradient, borders, bars, peak markers |
| `ScrollingLabel` | the marquee text |

That is why `widgets.lcd` and `widgets.spectrum` exist as separate
sections: they describe things a stylesheet has no syntax for.

---

## 4. Switching skins at runtime

Picking a skin from **View ▸ Theme** re-applies it live — no restart.
The stylesheet, the background tile, the LCD, the visualiser, the
playlist and the transport artwork are all updated in place, and the
choice is remembered across sessions.

---

## 5. The example skins

`src/oldskul/themes/neon/` is a complete worked example. It demonstrates
a three-stop bezel gradient, a textured LCD, per-state transport
artwork, custom slider artwork, and a gradient spectrum with peak
indicators.

`src/oldskul/themes/relic/` was written for this project. It
demonstrates 9-sliced frame art on both the LCD bezel and the playlist
panel, artwork in a nested `assets/` directory, and a derived slider
handle. The picture it frames is the Skull Relic's, and where that
came from is written down in [artwork-provenance.md](artwork-provenance.md).
