"""Connector box mode for the KiBuzzard dialog.

Adds a "Type" dropdown (Label / Connector box), the connector box settings,
a pin-name table, overflow warnings with Shrink/Stack fixes, and presets.
Mixed into dialog.Dialog; relies on its _num/_bind_live helpers.
"""
import os

import wx
import wx.adv
import wx.grid

try:
    from ..buzzard import presets as presets_mod
    from ..buzzard import connector_box as cbox
except (ImportError, ValueError):  # running test_dialog.py from the plugin dir
    from buzzard import presets as presets_mod
    from buzzard import connector_box as cbox

MODE_LABEL = 'Label'
MODE_CONNECTOR = 'Connector box'

HEADER_STYLES = [('bars', 'Separate bars'), ('single', 'One bar')]
HEADER_SIDES = [('left', 'Left'), ('right', 'Right')]

# key, label, min, max, increment, digits, advanced?, hover help
SPINS = [
    ('width', 'Overall width', 0.5, 200, 0.1, 2, False,
     'Total width of the label, along the connector. Match it to the connector body.'),
    ('length', 'Overall length', 0.5, 200, 0.1, 2, False,
     'Total length of the label, in the direction the text reads.'),
    ('text_height', 'Pin text height', 0.2, 20, 0.05, 2, False,
     'Height of the capital letters in the pin names. Every pin uses the same height.'),
    ('header_text_height', 'Header text height', 0.2, 20, 0.05, 2, False,
     'Height of the capital letters in the header. The header bar gets thicker to fit it.'),
    ('line_width', 'Line width', 0.05, 2, 0.05, 2, True,
     'Thickness of the outline around the pin boxes and of the lines between them.'),
    ('header_gap', 'Header gap', 0, 10, 0.05, 2, True,
     'Space between the header bar and the pin boxes.'),
    ('cell_padding', 'Pin text clearance', 0, 10, 0.05, 2, True,
     'Minimum space to keep between a pin name and its box outline. A name that '
     'comes closer than this is flagged as too long or too wide.'),
    ('header_padding', 'Header text margin', 0, 10, 0.05, 2, True,
     'Space between the header text and the edges of its bar. The bar is as thick '
     'as the header text plus this margin on each side.'),
    ('bar_gap', 'Gap between bars', 0, 10, 0.05, 2, True,
     'With Separate bars, the space between the bars (e.g. between RESET and UPS).'),
    ('line_pitch', 'Stacked line spacing', 1.0, 3.0, 0.05, 2, True,
     'Distance between stacked lines (PRE|INT), as a multiple of the text height. '
     '1.35 leaves a gap of about a third of a letter.'),
    ('min_text_height', 'Minimum text height', 0.3, 5, 0.05, 2, True,
     'Smallest text allowed. Anything smaller gets a warning, and Shrink text to fit '
     'stops here. 1.0 mm is the JLCPCB silkscreen minimum.'),
    ('min_line_width', 'Minimum line width', 0.05, 1, 0.01, 2, True,
     'Thinnest line allowed before a warning, for the outline and for the strokes of the '
     'letters. 0.15 mm is the JLCPCB silkscreen minimum.'),
]

TIPS = {
    'mode': 'Label: free text label (the original KiBuzzard).\n'
            'Connector box: header bar plus a box for each pin.',
    'preset': 'Load a saved connector box. Team presets come with the plugin; '
              '"Mine" are your own.',
    'save': 'Save the current settings as one of your own presets.',
    'delete': 'Delete the selected preset (only your own presets can be deleted).',
    'folder': 'Open your personal presets folder (to copy a preset into the team repo).',
    'header': 'Header text. Type | where it should break onto two lines, '
              'e.g. RESET|UPS or PRE|CHARGE. Cmd/Ctrl+Z undoes changes.',
    'style': 'Separate bars: each header line gets its own bar (RESET | UPS).\n'
             'One bar: all header lines share a single bar.',
    'side': 'Which end of the label the header bar sits on.',
    'cols': 'Number of pin boxes across the label.',
    'rows': 'Number of pin box rows (2 for a dual-row connector like PRECHARGE).',
    'font': 'Font for all text in the box.',
    'layer': 'Board layer the label goes on. B.* layers put it on the back, mirrored so it '
             'reads correctly from underneath.',
    'grid': 'Pin names, laid out as they appear on the board. Double-click a cell to edit; '
            'type | to stack a name onto two lines (PRE|INT).',
    'shrink': 'Lower the text height so everything fits. All pins shrink together so the '
              'label stays uniform; it never goes below the minimum text height.',
    'stack': 'Break long names that contain a space onto two lines.',
    'advanced': 'Show fine-tuning settings: line width, gaps, margins, spacing and minimum sizes.',
    'jlc': 'Reset the minimum text height and line width to the JLCPCB silkscreen limits '
           '(1.0 mm text, 0.15 mm lines).',
}


def set_tip(win, text):
    """Tooltip on a control and its children (spin boxes are composite on macOS)."""
    win.SetToolTip(text)
    for c in win.GetChildren():
        c.SetToolTip(text)


class ConnectorMixin(object):

    # ------------------------------------------------------------------ UI
    def _init_connector_ui(self, fonts, layers):
        main = self.GetSizer()
        # Remember the label-mode rows so they can be hidden as a block
        self._label_rows = [c.GetSizer() or c.GetWindow() for c in list(main.GetChildren())]
        # Everything except preview (index 1) and the OK/Cancel row (last)
        self._label_only = [self._label_rows[i] for i in (0, 2, 3, 4, 5, 6, 7, 8)]

        self.connector_result = None
        self._grid_live = None
        self._grid_edit_rc = None
        self._presets = []

        # --- Type + preset row --------------------------------------------
        top = wx.BoxSizer(wx.HORIZONTAL)
        top.Add(wx.StaticText(self, label='Type:'), 0, wx.ALIGN_CENTER_VERTICAL | wx.RIGHT, 5)
        self.m_ModeChoice = wx.Choice(self, choices=[MODE_LABEL, MODE_CONNECTOR])
        self.m_ModeChoice.SetSelection(0)
        top.Add(self.m_ModeChoice, 0, wx.ALIGN_CENTER_VERTICAL)
        top.AddSpacer(20)
        self.m_PresetLabel = wx.StaticText(self, label='Preset:')
        top.Add(self.m_PresetLabel, 0, wx.ALIGN_CENTER_VERTICAL | wx.RIGHT, 5)
        self.m_PresetChoice = wx.Choice(self)
        self.m_PresetChoice.SetMinSize((220, -1))
        top.Add(self.m_PresetChoice, 1, wx.ALIGN_CENTER_VERTICAL)
        self.m_PresetSave = wx.Button(self, label='Save...', style=wx.BU_EXACTFIT)
        self.m_PresetDelete = wx.Button(self, label='Delete', style=wx.BU_EXACTFIT)
        self.m_PresetFolder = wx.Button(self, label='Folder', style=wx.BU_EXACTFIT)
        for b in (self.m_PresetSave, self.m_PresetDelete, self.m_PresetFolder):
            top.Add(b, 0, wx.ALIGN_CENTER_VERTICAL | wx.LEFT, 4)
        main.Insert(0, top, 0, wx.EXPAND | wx.LEFT | wx.RIGHT | wx.TOP, 10)

        # --- Century Gothic not installed notice --------------------------
        try:
            from ..buzzard import fonts as font_finder
        except (ImportError, ValueError):
            from buzzard import fonts as font_finder
        self.m_FontNotice = None
        if font_finder.century_gothic_missing():
            ns = wx.BoxSizer(wx.HORIZONTAL)
            msg = wx.StaticText(self, label='Century Gothic is not installed on this computer, so labels use '
                                           '{} for now.'.format(font_finder.FALLBACK_FONT))
            msg.SetForegroundColour(wx.Colour(200, 0, 0))
            ns.Add(msg, 0, wx.ALIGN_CENTER_VERTICAL | wx.RIGHT, 6)
            link = wx.adv.HyperlinkCtrl(self, label='How to install it', url=font_finder.INSTALL_HELP_URL)
            ns.Add(link, 0, wx.ALIGN_CENTER_VERTICAL)
            main.Insert(1, ns, 0, wx.EXPAND | wx.LEFT | wx.RIGHT | wx.TOP, 10)
            self.m_FontNotice = ns
        self._preset_widgets = [self.m_PresetLabel, self.m_PresetChoice, self.m_PresetSave,
                                self.m_PresetDelete, self.m_PresetFolder]

        # --- Connector panel ----------------------------------------------
        p = self.m_ConnectorPanel = wx.Panel(self)
        vs = wx.BoxSizer(wx.VERTICAL)

        def label(parent, text, tip):
            st = wx.StaticText(parent, label=text)
            st.SetToolTip(tip)
            return st

        hs = wx.BoxSizer(wx.HORIZONTAL)
        hs.Add(label(p, 'Header:', TIPS['header']), 0, wx.ALIGN_CENTER_VERTICAL | wx.RIGHT, 5)
        self.m_cbHeader = wx.TextCtrl(p, value='')
        hs.Add(self.m_cbHeader, 1, wx.ALIGN_CENTER_VERTICAL | wx.RIGHT, 10)
        hs.Add(label(p, 'Style:', TIPS['style']), 0, wx.ALIGN_CENTER_VERTICAL | wx.RIGHT, 5)
        self.m_cbHeaderStyle = wx.Choice(p, choices=[s[1] for s in HEADER_STYLES])
        hs.Add(self.m_cbHeaderStyle, 0, wx.ALIGN_CENTER_VERTICAL | wx.RIGHT, 10)
        hs.Add(label(p, 'Side:', TIPS['side']), 0, wx.ALIGN_CENTER_VERTICAL | wx.RIGHT, 5)
        self.m_cbHeaderSide = wx.Choice(p, choices=[s[1] for s in HEADER_SIDES])
        hs.Add(self.m_cbHeaderSide, 0, wx.ALIGN_CENTER_VERTICAL)
        vs.Add(hs, 0, wx.EXPAND | wx.BOTTOM, 6)

        def grid_sizer():
            g = wx.FlexGridSizer(0, 6, 4, 6)
            g.AddGrowableCol(1)
            g.AddGrowableCol(4)
            return g
        fg = grid_sizer()

        # Advanced panel (hidden unless "Advanced settings" is ticked)
        self.m_cbAdvancedPanel = ap = wx.Panel(p)
        afg = grid_sizer()

        self.m_cbSpins = {}
        for key, text, lo, hi, inc, digits, adv, tip in SPINS:
            parent, sizer = (ap, afg) if adv else (p, fg)
            sizer.Add(label(parent, text + ':', tip), 0, wx.ALIGN_CENTER_VERTICAL)
            ctrl = wx.SpinCtrlDouble(parent, min=lo, max=hi, inc=inc, style=wx.SP_ARROW_KEYS)
            ctrl.SetDigits(digits)
            set_tip(ctrl, tip)
            self._bind_live(ctrl)
            self.m_cbSpins[key] = ctrl
            sizer.Add(ctrl, 0, wx.EXPAND)
            sizer.Add(wx.StaticText(parent, label='' if key == 'line_pitch' else 'mm'), 0,
                      wx.ALIGN_CENTER_VERTICAL | wx.RIGHT, 10)

        fg.Add(label(p, 'Pin columns:', TIPS['cols']), 0, wx.ALIGN_CENTER_VERTICAL)
        self.m_cbCols = wx.SpinCtrl(p, min=1, max=24, initial=2)
        set_tip(self.m_cbCols, TIPS['cols'])
        self._bind_live(self.m_cbCols)
        fg.Add(self.m_cbCols, 0, wx.EXPAND)
        fg.AddSpacer(0)
        fg.Add(label(p, 'Pin rows:', TIPS['rows']), 0, wx.ALIGN_CENTER_VERTICAL)
        self.m_cbRows = wx.SpinCtrl(p, min=1, max=8, initial=1)
        set_tip(self.m_cbRows, TIPS['rows'])
        self._bind_live(self.m_cbRows)
        fg.Add(self.m_cbRows, 0, wx.EXPAND)
        fg.AddSpacer(0)

        fg.Add(label(p, 'Font:', TIPS['font']), 0, wx.ALIGN_CENTER_VERTICAL)
        self.m_cbFont = wx.Choice(p, choices=fonts)
        fg.Add(self.m_cbFont, 0, wx.EXPAND)
        fg.AddSpacer(0)
        fg.Add(label(p, 'Layer:', TIPS['layer']), 0, wx.ALIGN_CENTER_VERTICAL)
        self.m_cbLayer = wx.Choice(p, choices=layers)
        fg.Add(self.m_cbLayer, 0, wx.EXPAND)
        fg.AddSpacer(0)
        vs.Add(fg, 0, wx.EXPAND | wx.BOTTOM, 6)

        vs.Add(label(p, 'Pin names (laid out as on the board; use | to stack, e.g. PRE|INT):', TIPS['grid']),
               0, wx.BOTTOM, 3)
        self.m_cbGrid = wx.grid.Grid(p)
        self.m_cbGrid.CreateGrid(1, 2)
        self.m_cbGrid.SetRowLabelSize(30)
        self.m_cbGrid.SetColLabelSize(20)
        self.m_cbGrid.SetDefaultColSize(80)
        self.m_cbGrid.SetMinSize((-1, 75))
        self.m_cbGrid.GetGridWindow().SetToolTip(TIPS['grid'])
        vs.Add(self.m_cbGrid, 0, wx.EXPAND | wx.BOTTOM, 6)

        ws = wx.BoxSizer(wx.HORIZONTAL)
        self.m_cbWarning = wx.StaticText(p, label='')
        self.m_cbWarning.SetForegroundColour(wx.Colour(200, 0, 0))
        ws.Add(self.m_cbWarning, 1, wx.ALIGN_CENTER_VERTICAL | wx.RIGHT, 6)
        self.m_cbShrink = wx.Button(p, label='Shrink text to fit')
        self.m_cbStack = wx.Button(p, label='Stack long names')
        ws.Add(self.m_cbShrink, 0, wx.ALIGN_CENTER_VERTICAL | wx.RIGHT, 4)
        ws.Add(self.m_cbStack, 0, wx.ALIGN_CENTER_VERTICAL)
        vs.Add(ws, 0, wx.EXPAND | wx.BOTTOM, 6)

        self.m_cbAdvanced = wx.CheckBox(p, label='Advanced settings')
        vs.Add(self.m_cbAdvanced, 0, wx.BOTTOM, 4)
        avs = wx.BoxSizer(wx.VERTICAL)
        avs.Add(afg, 0, wx.EXPAND | wx.BOTTOM, 4)
        self.m_cbJlc = wx.Button(ap, label='Use JLCPCB minimums')
        avs.Add(self.m_cbJlc, 0)
        ap.SetSizer(avs)
        vs.Add(ap, 0, wx.EXPAND)
        ap.Hide()

        for w, t in ((self.m_ModeChoice, 'mode'), (self.m_PresetChoice, 'preset'),
                     (self.m_PresetSave, 'save'), (self.m_PresetDelete, 'delete'),
                     (self.m_PresetFolder, 'folder'), (self.m_cbHeader, 'header'),
                     (self.m_cbHeaderStyle, 'style'), (self.m_cbHeaderSide, 'side'),
                     (self.m_cbFont, 'font'), (self.m_cbLayer, 'layer'),
                     (self.m_cbShrink, 'shrink'), (self.m_cbStack, 'stack'),
                     (self.m_cbAdvanced, 'advanced'), (self.m_cbJlc, 'jlc')):
            set_tip(w, TIPS[t])

        p.SetSizer(vs)
        main.Insert(2 if self.m_FontNotice is not None else 1, p, 0, wx.EXPAND | wx.ALL, 10)

        self.m_PreviewPanel.SetMinSize((-1, 170))

        # --- events ---------------------------------------------------------
        self.m_ModeChoice.Bind(wx.EVT_CHOICE, self._OnModeChange)
        self.m_PresetChoice.Bind(wx.EVT_CHOICE, self._OnPresetChoice)
        self.m_PresetSave.Bind(wx.EVT_BUTTON, self._OnPresetSave)
        self.m_PresetDelete.Bind(wx.EVT_BUTTON, self._OnPresetDelete)
        self.m_PresetFolder.Bind(wx.EVT_BUTTON, self._OnPresetFolder)
        self.m_cbShrink.Bind(wx.EVT_BUTTON, self._OnShrink)
        self.m_cbStack.Bind(wx.EVT_BUTTON, self._OnStack)
        self.m_cbAdvanced.Bind(wx.EVT_CHECKBOX, lambda e: self.ApplyMode())
        self.m_cbJlc.Bind(wx.EVT_BUTTON, self._OnJlcMinimums)
        self.m_cbGrid.Bind(wx.grid.EVT_GRID_EDITOR_CREATED, self._OnGridEditorCreated)
        self.m_cbGrid.Bind(wx.grid.EVT_GRID_EDITOR_SHOWN, self._OnGridEditorShown)
        self.m_cbGrid.Bind(wx.grid.EVT_GRID_EDITOR_HIDDEN, self._OnGridEditorHidden)
        self.Bind(wx.EVT_CHAR_HOOK, self._OnUndoKey)

        # Undo/redo history of connector settings (Cmd/Ctrl+Z, Shift+Cmd/Ctrl+Z or Ctrl+Y)
        self._undo = []
        self._redo = []
        self._last_conn = None

        self.SetConnectorSettings(cbox.DEFAULTS)
        self._reload_presets()

    # ------------------------------------------------------------ helpers
    def Mode(self):
        return self.m_ModeChoice.GetStringSelection() or MODE_LABEL

    def IsConnectorMode(self):
        return self.Mode() == MODE_CONNECTOR

    def ApplyMode(self):
        conn = self.IsConnectorMode()
        main = self.GetSizer()
        for item in self._label_only:
            main.Show(item, not conn, True)
        if not conn:
            adv = self.m_advancedCheckbox.IsChecked()
            for w in (self.m_lineoverPanel, self.m_spCharPanel, self.m_AdvancedDivider):
                w.Show(adv)
        self.m_advancedCheckbox.Show(not conn)
        self.m_ConnectorPanel.Show(conn)
        self.m_cbAdvancedPanel.Show(conn and self.m_cbAdvanced.IsChecked())
        for w in self._preset_widgets:
            w.Show(conn)
        self.Layout()
        self.Fit()

    def _resize_grid(self, rows, cols):
        g = self.m_cbGrid
        if g.IsCellEditControlEnabled():
            g.DisableCellEditControl()
        if g.GetNumberRows() < rows:
            g.AppendRows(rows - g.GetNumberRows())
        elif g.GetNumberRows() > rows:
            g.DeleteRows(rows, g.GetNumberRows() - rows)
        if g.GetNumberCols() < cols:
            g.AppendCols(cols - g.GetNumberCols())
        elif g.GetNumberCols() > cols:
            g.DeleteCols(cols, g.GetNumberCols() - cols)
        for c in range(cols):
            g.SetColLabelValue(c, str(c + 1))
        for r in range(rows):
            g.SetRowLabelValue(r, chr(ord('A') + r))

    def _grid_cells(self):
        g = self.m_cbGrid
        cells = []
        for r in range(g.GetNumberRows()):
            for c in range(g.GetNumberCols()):
                v = g.GetCellValue(r, c)
                if self._grid_live and self._grid_live[0] == (r, c):
                    v = self._grid_live[1]
                cells.append(v)
        return cells

    @staticmethod
    def _to_ui(text):
        return str(text).replace('\n', '|')

    def ConnectorSettings(self):
        rows = int(self._num(self.m_cbRows))
        cols = int(self._num(self.m_cbCols))
        if (rows, cols) != (self.m_cbGrid.GetNumberRows(), self.m_cbGrid.GetNumberCols()):
            self._resize_grid(rows, cols)
        s = {
            'header': self.m_cbHeader.GetValue(),
            'header_style': HEADER_STYLES[max(0, self.m_cbHeaderStyle.GetSelection())][0],
            'header_side': HEADER_SIDES[max(0, self.m_cbHeaderSide.GetSelection())][0],
            'rows': rows,
            'cols': cols,
            'cells': self._grid_cells(),
            'font': self.m_cbFont.GetStringSelection() or cbox.DEFAULTS['font'],
            'layer': self.m_cbLayer.GetStringSelection() or cbox.DEFAULTS['layer'],
        }
        for key, ctrl in self.m_cbSpins.items():
            s[key] = round(float(self._num(ctrl)), 4)
        return s

    def SetConnectorSettings(self, settings, keep_text=False):
        cur = self.ConnectorSettings() if keep_text else None
        p = cbox.normalise(settings)
        if keep_text:
            if 'header' not in settings:
                p['header'] = cur['header']
            if 'cells' not in settings:
                n = p['rows'] * p['cols']
                p['cells'] = (cur['cells'] + [''] * n)[:n]
        self._typed_text = {}
        self._grid_live = None
        self._grid_edit_rc = None
        self.m_cbHeader.ChangeValue(self._to_ui(p['header']))
        self.m_cbHeaderStyle.SetSelection([s[0] for s in HEADER_STYLES].index(p['header_style'])
                                          if p['header_style'] in dict(HEADER_STYLES) else 0)
        self.m_cbHeaderSide.SetSelection([s[0] for s in HEADER_SIDES].index(p['header_side'])
                                         if p['header_side'] in dict(HEADER_SIDES) else 0)
        for key, ctrl in self.m_cbSpins.items():
            ctrl.SetValue(float(p[key]))
        self.m_cbRows.SetValue(p['rows'])
        self.m_cbCols.SetValue(p['cols'])
        self._resize_grid(p['rows'], p['cols'])
        for i, v in enumerate(p['cells']):
            self.m_cbGrid.SetCellValue(i // p['cols'], i % p['cols'], self._to_ui(v))
        if not self.m_cbFont.SetStringSelection(p['font']) and self.m_cbFont.GetCount():
            if not self.m_cbFont.SetStringSelection(cbox.DEFAULTS['font']):
                if not self.m_cbFont.SetStringSelection('UbuntuMono-B'):
                    self.m_cbFont.SetSelection(0)
        if not self.m_cbLayer.SetStringSelection(p['layer']):
            self.m_cbLayer.SetStringSelection(cbox.DEFAULTS['layer'])

    # ------------------------------------------------------------ preview
    def ReGenerateConnector(self):
        self.polys = []
        self.error = None
        self.overflow_rects = []
        settings = self.ConnectorSettings()
        self._record_history(settings)
        res = self.buzzard.generate_connector(settings)
        self.connector_result = res
        if res.error:
            self.error = res.error
        else:
            self.polys = res.polys
            u = cbox.UNITS_PER_MM
            k = 25.4 / 96.0   # preview polys go through svg2mod's px->mm step
            cx, cy = res.center
            for o in res.overflows:
                x0, y0, x1, y1 = o.rect
                self.overflow_rects.append(((x0 * u - cx) * k, (y0 * u - cy) * k,
                                            (x1 * u - cx) * k, (y1 * u - cy) * k))
        self._update_warning(res)
        self.RePaint()

    def _update_warning(self, res):
        msgs = list(res.warnings) + [o.describe() for o in res.overflows]
        if res.cant_shrink:
            msgs.append('Shrinking stops at the minimum text height: stack names or enlarge the box')
        if len(msgs) > 3:
            msgs = msgs[:3] + ['...and {} more'.format(len(msgs) - 3)]
        self.m_cbWarning.SetLabel('\n'.join(msgs))
        self.m_cbShrink.Enable(bool(res.overflows))
        self.m_cbStack.Enable(any(o.can_stack for o in res.overflows))
        n = len(msgs)
        if n != getattr(self, '_warning_lines', 0):
            self._warning_lines = n
            self.m_ConnectorPanel.Layout()
            self.Layout()

    # ------------------------------------------------------------ undo
    def _record_history(self, settings):
        # Called on every regenerate (at most every 250 ms of editing), so
        # each step back is one change, or one burst of typing.
        if self._last_conn is not None and settings != self._last_conn:
            self._undo.append(self._last_conn)
            del self._undo[:-100]
            self._redo = []
        self._last_conn = settings

    def _OnUndoKey(self, event):
        key = event.GetKeyCode()
        if self.IsConnectorMode() and event.CmdDown() and key in (ord('Z'), ord('Y')) \
                and not self.m_cbGrid.IsCellEditControlEnabled():
            if key == ord('Y') or event.ShiftDown():
                self.Redo()
            else:
                self.Undo()
            return
        event.Skip()

    def _restore(self, settings):
        self.SetConnectorSettings(settings)
        self._last_conn = self.ConnectorSettings()
        self.ReGenerateConnector()
        self.label_params = self.CurrentSettings()

    def Undo(self):
        if not self._undo:
            wx.Bell()
            return
        self._redo.append(self.ConnectorSettings())
        self._restore(self._undo.pop())

    def Redo(self):
        if not self._redo:
            wx.Bell()
            return
        self._undo.append(self.ConnectorSettings())
        self._restore(self._redo.pop())

    def _OnJlcMinimums(self, event):
        self.m_cbSpins['min_text_height'].SetValue(cbox.JLC_MIN_TEXT_HEIGHT)
        self.m_cbSpins['min_line_width'].SetValue(cbox.JLC_MIN_LINE_WIDTH)
        self._typed_text = {}
        self.ReGenerateConnector()

    def MinTextHeight(self):
        return float(self._num(self.m_cbSpins['min_text_height']))

    # ------------------------------------------------------------ fixes
    def _OnShrink(self, event):
        for _ in range(4):
            res = self.buzzard.generate_connector(self.ConnectorSettings())
            if not res.overflows:
                break
            if res.shrink_header is not None:
                self.m_cbSpins['header_text_height'].SetValue(res.shrink_header)
            if res.shrink_cells is not None:
                self.m_cbSpins['text_height'].SetValue(res.shrink_cells)
            self._typed_text = {}
        self.ReGenerateConnector()

    def _OnStack(self, event):
        res = self.connector_result
        if res is None:
            return
        cols = self.m_cbGrid.GetNumberCols()
        for o in res.overflows:
            st = cbox.stack_text(o.text)
            if st is None:
                continue
            if o.kind == 'header':
                # Bars: stacking a bar splits it into two bars (RESET UPS ->
                # RESET|UPS). One bar: it becomes two lines in that bar.
                lines = [l for l in self.m_cbHeader.GetValue().split('|') if l.strip()]
                if 0 <= o.index < len(lines) and (len(lines) == 1 or self.m_cbHeaderStyle.GetSelection() == 0):
                    lines[o.index] = self._to_ui(st)
                    self.m_cbHeader.ChangeValue('|'.join(lines))
            else:
                self.m_cbGrid.SetCellValue(o.index // cols, o.index % cols, self._to_ui(st))
        self.ReGenerateConnector()

    # ------------------------------------------------------------ grid live edit
    def _OnGridEditorShown(self, event):
        self._grid_edit_rc = (event.GetRow(), event.GetCol())
        event.Skip()

    def _OnGridEditorCreated(self, event):
        # wx.grid.Grid reuses one editor control across cells, so this event only
        # fires on the first cell edited; look up the active cell when text changes.
        self._grid_edit_rc = (event.GetRow(), event.GetCol())
        ctrl = event.GetControl()

        def on_text(e):
            rc = self._grid_edit_rc
            if rc is None:
                rc = (self.m_cbGrid.GetGridCursorRow(), self.m_cbGrid.GetGridCursorCol())
            self._grid_live = (rc, e.GetString())
            e.Skip()
        if ctrl is not None:
            ctrl.Bind(wx.EVT_TEXT, on_text)
        event.Skip()

    def _OnGridEditorHidden(self, event):
        self._grid_live = None
        self._grid_edit_rc = None
        event.Skip()

    # ------------------------------------------------------------ mode
    def _OnModeChange(self, event):
        self.ApplyMode()
        self.label_params = {}

    # ------------------------------------------------------------ presets
    def _reload_presets(self, select_path=None):
        self._presets = presets_mod.list_presets()
        self.m_PresetChoice.Clear()
        self.m_PresetChoice.Append('(no preset)')
        for pr in self._presets:
            self.m_PresetChoice.Append(pr.label)
        sel = 0
        if select_path:
            for i, pr in enumerate(self._presets):
                if os.path.normcase(pr.path) == os.path.normcase(select_path):
                    sel = i + 1
        self.m_PresetChoice.SetSelection(sel)
        self._update_preset_buttons()

    def _selected_preset(self):
        i = self.m_PresetChoice.GetSelection()
        if i <= 0 or i - 1 >= len(self._presets):
            return None
        return self._presets[i - 1]

    def _update_preset_buttons(self):
        pr = self._selected_preset()
        self.m_PresetDelete.Enable(pr is not None and pr.source == 'user')

    def _OnPresetChoice(self, event):
        pr = self._selected_preset()
        self._update_preset_buttons()
        if pr is None:
            return
        self.SetConnectorSettings(pr.connector, keep_text=True)
        self.label_params = {}

    def _OnPresetSave(self, event):
        pr = self._selected_preset()
        default = pr.name if pr is not None else ''
        dlg = wx.TextEntryDialog(self, 'Preset name (e.g. Micro-Fit 1x2):', 'Save preset', default)
        try:
            if dlg.ShowModal() != wx.ID_OK:
                return
            name = dlg.GetValue().strip()
        finally:
            dlg.Destroy()
        if not name:
            return
        for other in self._presets:
            if other.source == 'user' and other.name.lower() == name.lower():
                if wx.MessageBox('Overwrite your preset "{}"?'.format(name), 'Save preset',
                                 wx.YES_NO | wx.ICON_QUESTION, self) != wx.YES:
                    return
        include = wx.MessageBox('Also save the header text and pin names in this preset?\n\n'
                                'Yes: the preset fills them in.\nNo: it only sets the size and style.',
                                'Save preset', wx.YES_NO | wx.ICON_QUESTION, self) == wx.YES
        try:
            path = presets_mod.save_user_preset(name, self.ConnectorSettings(), include_text=include)
        except Exception as e:
            wx.MessageBox('Could not save preset:\n{}'.format(e), 'Save preset', wx.ICON_ERROR, self)
            return
        self._reload_presets(select_path=path)

    def _OnPresetDelete(self, event):
        pr = self._selected_preset()
        if pr is None or pr.source != 'user':
            return
        if wx.MessageBox('Delete your preset "{}"?\n{}'.format(pr.name, pr.path), 'Delete preset',
                         wx.YES_NO | wx.ICON_WARNING, self) != wx.YES:
            return
        try:
            presets_mod.delete_user_preset(pr)
        except Exception as e:
            wx.MessageBox('Could not delete preset:\n{}'.format(e), 'Delete preset', wx.ICON_ERROR, self)
        self._reload_presets()

    def _OnPresetFolder(self, event):
        try:
            os.makedirs(presets_mod.USER_DIR, exist_ok=True)
        except Exception:
            pass
        wx.LaunchDefaultApplication(presets_mod.USER_DIR)
