# Team connector presets

Every `.json` file in this folder appears in the KiBuzzard **Preset** dropdown as
`Team: <name>`. Team presets are read-only in the dialog, so nobody overwrites them
by accident.

## Adding or updating a team preset

1. In KiBuzzard, choose **Type: Connector box** and set up the box (size, grid,
   text heights and so on).
2. Click **Save...**, give it a name (e.g. `Micro-Fit 1x2`), and choose whether the
   header and pin names are saved with it.
3. Click **Folder** to open your personal presets folder
   (`~/Documents/KiCad/KiBuzzard/presets`) and copy the new `.json` file into this
   `presets/` folder in the repo.
4. Commit and push. Teammates get it after a `git pull` and a KiCad restart.

## What a preset can hold

Only the keys you include are applied. A preset without `header`/`cells` keeps
whatever names are already typed in and only sets the size and style.

| key | meaning |
|---|---|
| `width`, `length` | overall size in mm (width runs along the connector, length runs along the text) |
| `rows`, `cols` | pin grid |
| `cells` | pin names, row by row; `|` stacks a name onto two lines (`PRE|INT`) |
| `header` | header text; `|` stacks it (`RESET|UPS`) |
| `header_style` | `bars` (one filled bar per line) or `single` (one bar) |
| `header_side` | `left` or `right` |
| `text_height`, `header_text_height` | cap height in mm |
| `line_width`, `header_gap`, `bar_gap`, `cell_padding`, `header_padding` | mm |
| `line_pitch` | line spacing for stacked text, as a multiple of text height |
| `font`, `layer` | e.g. `centurygothic_bold`, `F.SilkS` |
