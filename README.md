# KiBuzzard (YFS fork)

**For internal use by the York Formula Student electronics team.** Others are welcome
to look, but this version is set up for our boards and isn't supported.

Our copy of [KiBuzzard](https://github.com/gregdavill/KiBuzzard) by Greg Davill
(MIT licence, see [LICENSE](LICENSE)), which builds on SparkFun's
[Buzzard](https://github.com/sparkfunX/Buzzard). It fixes several bugs in the original
and adds **connector boxes**: pinout labels with a header bar and a box for each pin.

## Installation

You need **KiCad 10**. The steps are the same on macOS and Windows.

**1. Remove any other KiBuzzard.** In KiCad, open **Plugin and Content Manager**. If
KiBuzzard is listed under *Installed*, click **Uninstall**, then **Apply Pending
Changes**. Quit KiCad.

**2. Download this plugin.** On this page click the green **Code** button, then
**Download ZIP**, and unzip it.

**3. Put it in KiCad's plugins folder.** Rename the unzipped folder to
`com_github_gregdavill_KiBuzzard` and move it into:

| | Folder |
|---|---|
| macOS | `Documents/KiCad/10.0/3rdparty/plugins/` (in your home folder) |
| Windows | `Documents\KiCad\10.0\3rdparty\plugins\` |

Create the `3rdparty` and `plugins` folders if they don't exist yet. The result should
be `.../plugins/com_github_gregdavill_KiBuzzard/plugin.py`.

**4. Start KiCad** and open a board in the PCB Editor. The KiBuzzard button is in the
top toolbar. If it isn't there, go to **Tools > External Plugins > Refresh Plugins**.

**Updating:** delete the `com_github_gregdavill_KiBuzzard` folder and repeat steps 2–4.
Your personal presets are stored separately (in `Documents/KiCad/KiBuzzard/presets`),
so updating doesn't touch them.

**If you use git**, you can clone into the plugins folder instead of steps 2–3, and
update later with `git pull` (macOS path shown; on Windows use the folder from the
table above):

```bash
git clone https://github.com/F1nnV/kibuzzard-yfs.git ~/Documents/KiCad/10.0/3rdparty/plugins/com_github_gregdavill_KiBuzzard
```

## Installing Century Gothic

Our labels use **Century Gothic**. It's a commercial font, so it isn't included in this
repo; KiBuzzard loads it from your computer instead. You probably have it already:

- **Windows with Microsoft Office:** it's already installed. Nothing to do.
- **Mac with Microsoft Office** (Word, Excel or PowerPoint): KiBuzzard finds Office's
  copy automatically. Nothing to do.

If KiBuzzard says *"Century Gothic is not installed on this computer"*:

1. **Get the font**, either by installing Microsoft Office (students can usually get
   Microsoft 365 free through their university account) or by downloading the font
   files (Century Gothic and Century Gothic Bold) from a licensed source.
2. **Install the font files**, if you have them as files:
   - **Windows:** right-click each `.ttf` file and choose **Install**.
   - **Mac:** double-click each `.ttf` file and click **Install Font**.
3. **Restart KiCad.**

Until then KiBuzzard still works, using a different font.

The labels are ordinary footprints made of filled shapes, so anyone can open, plot,
copy and paste them without the plugin. You only need it to change a label's settings.

## Making a label

Click the KiBuzzard button, choose a **Type**, and press **OK**. The label appears on
the cursor; click to place it. To change a placed label, select it and click the button
again: all its settings come back, and OK replaces it in place.

The footprint's anchor is the exact centre of the label (for a connector box, the
centre of the box outline), so it snaps cleanly to the grid and to other items.

Hover over any setting for a short explanation. **Cmd/Ctrl+Z** undoes changes in the
dialog and **Shift+Cmd/Ctrl+Z** redoes them.

### Connector box

A filled header bar (LVS, TSAL, PRECHARGE…) next to a grid with one box per pin.

- **Header:** the header text. Type `|` where it should break onto two lines
  (`RESET|UPS`). With **Style**, *Separate bars* gives each line its own bar and
  *One bar* puts both lines in a single bar. **Side** puts the header on the left or right.
- **Overall width / length:** the size of the whole label. Width runs along the
  connector, so match it to the connector body. Length is the direction the text reads.
- **Pin text height / Header text height:** the letter height in mm. The header bar
  gets thicker to fit its text, and the pin boxes share the rest of the width equally.
  To make the header bigger, raise **Header text height**.
- **Pin columns / rows:** the grid. Type the names into the table as they appear on
  the board. `|` stacks a name onto two lines (`PRE|INT`).
- **Text that doesn't fit** is outlined in red, with a message saying how much too
  long or too wide it is. **Shrink text to fit** lowers the height of all the pin
  names together, so the label stays uniform. **Stack long names** breaks names
  with a space onto two lines.
- **Presets:** choose one to load a saved size and style. **Save...** keeps the current
  settings as one of your own presets. Team presets come with the plugin; see
  [presets/README.md](presets/README.md).
- **Advanced settings:** line width, gaps, margins, stacked line spacing and the
  minimum sizes.

### Label

The original KiBuzzard free-text label: text with an optional box, end-cap shapes,
padding and alignment.

### Both types

- **Minimum sizes:** text under 1.0 mm, lines under 0.15 mm, and letter strokes thinner
  than 0.15 mm get a warning. These are JLCPCB's silkscreen limits. Thin fonts need taller
  text; regular Century Gothic needs about 1.5 mm. Shrink text to fit never goes
  below the limits. You can change them under Advanced settings.
- **Back of the board:** the B.* layers make a mirrored label that reads correctly
  from underneath.
- Century Gothic Bold is the default font (see [Installing Century Gothic](#installing-century-gothic)).

## Fixes compared with the original KiBuzzard

- Each line of a multi-line label now follows the Left/Center/Right alignment. Before,
  every line started at the left edge.
- Padding, width, height and line spacing update the preview as you type. Before, a
  value only took effect after you clicked into another box.
- Inline formatting honours Line Spacing and finds `[ ... ]` cap characters across
  several lines.
- The preview uses the same fill rule as KiCad, is antialiased, and has a white background
  so it stays readable in dark mode.
- Re-editing a label on the back of the board no longer flips it to the wrong side.
