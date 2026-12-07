"""Connector box labels: a filled header bar with knocked-out text next to an
outlined grid of pin cells, e.g.

     +-----+ +--------+--------+
     |  L  | |   L    |   L    |
     |  V  | |   V    |   V    |
     |  S  | |   +    |   -    |
     +-----+ +--------+--------+

Text reads bottom-to-top (as on our boards). The whole box is laid out in mm
from the overall width (along the connector) and length (text direction);
header padding is worked out automatically and the pin cells share the
remaining width equally.

Geometry is built in "box units" (UNITS_PER_MM per mm) as svg2mod paths so it
goes through the same export path as normal KiBuzzard labels.
"""
import copy

from svg2mod import svg

UNITS_PER_MM = 10.0

DEFAULTS = {
    'header': 'LVS',
    'header_style': 'bars',      # 'bars' = one bar per line, 'single' = one bar
    'header_side': 'left',       # 'left' | 'right'
    'width': 7.5,                # overall, along the connector (mm)
    'length': 5.0,               # overall, along the text (mm)
    'rows': 1,
    'cols': 2,
    'cells': ['LV+', 'LV-'],     # row-major, '\n' stacks a name onto 2 lines
    'text_height': 1.5,          # cap height of pin names (mm)
    'header_text_height': 1.2,   # cap height of header text (mm)
    'line_width': 0.20,          # outline width (mm)
    'header_gap': 0.20,          # gap between header and grid (mm)
    'bar_gap': 0.25,             # gap between stacked header bars (mm)
    'cell_padding': 0.3,         # min clearance text <-> cell outline (mm)
    'header_padding': 0.35,      # header text <-> bar edge (mm)
    'line_pitch': 1.35,          # line spacing for stacked text, x text height
    'min_text_height': 1.0,      # smallest text allowed (mm), JLCPCB silkscreen
    'min_line_width': 0.15,      # thinnest line allowed (mm), JLCPCB silkscreen
    'font': 'centurygothic_bold',
    'layer': 'F.SilkS',
}

# JLCPCB silkscreen capability: characters at least 1.0 mm high with
# 0.15 mm minimum line width. Smaller prints but may be illegible.
JLC_MIN_TEXT_HEIGHT = 1.0
JLC_MIN_LINE_WIDTH = 0.15


def normalise(params):
    p = copy.deepcopy(DEFAULTS)
    if params:
        for k, v in params.items():
            if k in DEFAULTS and v is not None:
                p[k] = v
    p['rows'] = max(1, int(p['rows']))
    p['cols'] = max(1, int(p['cols']))
    n = p['rows'] * p['cols']
    cells = [str(c) for c in (p['cells'] or [])]
    p['cells'] = (cells + [''] * n)[:n]
    for k in ('width', 'length', 'text_height', 'header_text_height', 'line_width',
              'header_gap', 'bar_gap', 'cell_padding', 'header_padding', 'line_pitch',
              'min_text_height', 'min_line_width'):
        p[k] = max(0.0, float(p[k]))
    return p


def split_lines(text):
    return [l.strip() for l in str(text).replace('|', '\n').split('\n')]


def stack_text(text):
    """Break a one-line name onto two lines at the space nearest the middle.
    Returns None if it can't be stacked."""
    if '\n' in text or '|' in text:
        return None
    t = text.strip()
    spaces = [i for i, ch in enumerate(t) if ch == ' ']
    if not spaces:
        return None
    mid = len(t) / 2.0
    i = min(spaces, key=lambda s: abs(s - mid))
    return t[:i].rstrip() + '\n' + t[i + 1:].lstrip()


class Overflow(object):
    def __init__(self, kind, index, text, rect, over_len, over_thick):
        self.kind = kind            # 'cell' | 'header'
        self.index = index          # cell index or header bar index
        self.text = text
        self.rect = rect            # (x0, y0, x1, y1) in mm, box coords
        self.over_len = over_len    # mm too long along the text
        self.over_thick = over_thick  # mm too thick across the text
        self.can_stack = stack_text(text) is not None

    def describe(self):
        name = self.text.replace('\n', ' / ')
        parts = []
        if self.over_len > 0.005:
            parts.append('{:.2f} mm too long'.format(self.over_len))
        if self.over_thick > 0.005:
            parts.append('{:.2f} mm too wide'.format(self.over_thick))
        where = 'Header' if self.kind == 'header' else 'Pin'
        return '{} "{}" is {}'.format(where, name, ' and '.join(parts))


class Result(object):
    def __init__(self):
        self.svg = None             # svg.Text container, box units
        self.overflows = []
        self.warnings = []          # rule warnings (minimum sizes)
        self.error = None
        self.scale_factor = (96 / 25.4) / UNITS_PER_MM  # for Svg2Mod export
        self.width = 0.0
        self.length = 0.0
        self.shrink_cells = None    # text height that makes every pin fit
        self.shrink_header = None   # header height that makes it fit
        self.cant_shrink = False    # fitting would need text below the minimum


class ConnectorBox(object):
    """Builds connector box geometry. `measure` caches glyph extents."""

    def __init__(self):
        self._cache = {}
        self._cap = {}
        # Geometry is built in box coordinates (0..width, 0..length) and
        # shifted by this so the footprint anchor is the box centre.
        self._ox = self._oy = 0.0

    # -- font helpers ------------------------------------------------------
    def _cap_height(self, font):
        if font not in self._cap:
            t = svg.Text()
            t.set_font(font)
            t.add_text('H')
            t.convert_to_path()
            b = t.bbox()
            self._cap[font] = (b[1].y - b[0].y) or 1.0
        return self._cap[font]

    def stroke_ratio(self, font):
        '''Letter stroke thickness as a fraction of cap height, measured across
        the left stem of an "H", a quarter of the way up (below the crossbar).'''
        key = ('__stem__', font)
        if key not in self._cache:
            ratio = 0.15
            try:
                t = svg.Text()
                t.set_font(font)
                t.add_text('H')
                t.convert_to_path()
                b = t.bbox()
                y = b[1].y - (b[1].y - b[0].y) * 0.25
                xs = []
                for seg in t.segments(precision=1):
                    pts = list(seg) + [seg[0]]
                    for p0, p1 in zip(pts, pts[1:]):
                        if (p0.y - y) * (p1.y - y) < 0:
                            xs.append(p0.x + (y - p0.y) * (p1.x - p0.x) / (p1.y - p0.y))
                xs.sort()
                if len(xs) >= 2:
                    ratio = (xs[1] - xs[0]) / self._cap_height(font)
            except Exception:
                pass
            self._cache[key] = ratio
        return self._cache[key]

    def min_height_for(self, p):
        '''Smallest text height allowed: the minimum text height, or the
        height at which letter strokes reach the minimum line width,
        whichever is larger.'''
        r = self.stroke_ratio(p['font'])
        by_stroke = p['min_line_width'] / r if r > 0 else 0
        return max(p['min_text_height'], by_stroke)

    def _measure(self, font, line):
        key = (font, line)
        if key not in self._cache:
            ext = None
            if line.strip():
                t = svg.Text()
                t.set_font(font)
                t.add_text(line)
                t.convert_to_path()
                if t.paths and any(len(p) for p in t.paths):
                    b = t.bbox()
                    ext = (b[0].x, b[1].x)
            self._cache[key] = ext
        return self._cache[key]

    def block_size(self, font, lines, height_mm, pitch):
        """(length, thickness) in mm of a block of centred lines."""
        H = self._cap_height(font)
        s = height_mm / H
        widths = [(e[1] - e[0]) for e in (self._measure(font, l) for l in lines) if e]
        if not widths:
            return 0.0, 0.0
        n = len(lines)
        return max(widths) * s, height_mm * (1 + (n - 1) * pitch)

    def _text_paths(self, font, lines, height_mm, pitch, cx, cy):
        """Paths for a block of lines centred on (cx, cy) mm, reading
        bottom-to-top. Returns a list of svg path lists in box units."""
        H = self._cap_height(font)
        s = (height_mm * UNITS_PER_MM) / H        # text units -> box units
        pitch_u = H * pitch
        n = len(lines)
        t = svg.Text()
        t.set_font(font)
        any_text = False
        for i, line in enumerate(lines):
            ext = self._measure(font, line)
            if ext is None:
                continue
            any_text = True
            t.add_text(line, origin=svg.Point(-(ext[0] + ext[1]) / 2.0, i * pitch_u), inherit=False)
        if not any_text:
            return []
        # Cap top of the first line is at y=-H, last baseline at (n-1)*pitch
        vc = ((n - 1) * pitch_u - H) / 2.0
        X = (cx - self._ox) * UNITS_PER_MM
        Y = (cy - self._oy) * UNITS_PER_MM
        # (u, v) text frame -> box: x = X + s*(v - vc), y = Y - s*u
        # svg2mod's Matrix.xscale() divides by the cos term, so a pure 90 deg
        # rotation crashes it; an epsilon keeps it happy (error ~1e-12 mm).
        eps = s * 1e-9
        t.matrix = svg.Matrix([eps, -s, s, eps, X - s * vc, Y])
        t.convert_to_path()
        return t.paths

    # -- geometry ----------------------------------------------------------
    def _rect(self, x0, y0, x1, y1, sign=1):
        '''Rectangle path. sign=+1 / -1 picks the winding direction (signed
        area sign). KiCad fills polygons by winding, so a hole only shows
        if it winds the opposite way to the shape it's cut from.'''
        u = UNITS_PER_MM
        x0, x1, y0, y1 = x0 - self._ox, x1 - self._ox, y0 - self._oy, y1 - self._oy
        pts = [(x0, y0), (x1, y0), (x1, y1), (x0, y1)]   # positive area (y down)
        if sign < 0:
            pts.reverse()
        p = svg.Path()
        p.parse('M ' + ' L '.join('{},{}'.format(x * u, y * u) for x, y in pts) + ' Z')
        return p

    def _glyph_sign(self, font):
        '''Winding sign of a letter's outline once placed in the box (the
        letters' holes need the opposite sign to the bar around them).'''
        key = ('__sign__', font)
        if key not in self._cache:
            sign = -1
            try:
                for path in self._text_paths(font, ['I'], 1.0, 1.0, 0, 0):
                    for seg in path[0].segments(precision=1) if hasattr(path[0], 'segments') else []:
                        pts = list(seg)
                        a = sum(p.x * q.y - q.x * p.y for p, q in zip(pts, pts[1:] + pts[:1]))
                        if abs(a) > 1e-9:
                            sign = 1 if a > 0 else -1
                            raise StopIteration
            except StopIteration:
                pass
            except Exception:
                pass
            self._cache[key] = sign
        return self._cache[key]

    def header_bars(self, p):
        """List of (lines, thickness_mm) per header bar."""
        lines = [l for l in split_lines(p['header']) if l]
        if not lines:
            return []
        th = p['header_text_height']
        if p['header_style'] == 'single':
            n = len(lines)
            thick = th * (1 + (n - 1) * p['line_pitch']) + 2 * p['header_padding']
            return [(lines, thick)]
        return [([l], th + 2 * p['header_padding']) for l in lines]

    def build(self, params):
        p = normalise(params)
        r = Result()
        W, L = p['width'], p['length']
        r.width, r.length = W, L
        self._ox, self._oy = 0.0, 0.0      # (measuring helpers below use 0,0)
        mt, ml = p['min_text_height'], p['min_line_width']
        sr = self.stroke_ratio(p['font'])
        # Bar and grid outline wind opposite to the letters; pin boxes (holes
        # in the grid) wind like the letters, i.e. opposite to the grid.
        gs = self._glyph_sign(p['font'])
        for what, h, used in (('Pin', p['text_height'], True),
                              ('Header', p['header_text_height'], bool(p['header'].strip()))):
            if not used:
                continue
            if h < mt - 1e-9:
                r.warnings.append('{} text {:.2f} mm is below the {:.2f} mm minimum'.format(what, h, mt))
            elif h * sr < ml - 1e-9:
                # Thin fonts: letters are tall enough but their strokes aren't
                r.warnings.append('{} text strokes are {:.2f} mm thick, below the {:.2f} mm minimum '
                                  '(needs {:.2f} mm text in this font)'.format(what, h * sr, ml, ml / sr))
        mt = self.min_height_for(p)   # shrinking also respects stroke thickness
        if p['line_width'] < ml - 1e-9:
            r.warnings.append('Line width {:.2f} mm is below the {:.2f} mm minimum'.format(p['line_width'], ml))
        font = p['font']
        lw = p['line_width']
        if W <= 0 or L <= 0:
            r.error = 'Width and length must be more than 0'
            return r

        # Anchor = centre of the box outline, whatever the text does
        self._ox, self._oy = W / 2.0, L / 2.0
        paths = []
        pin_paths = []

        # Header bars -------------------------------------------------------
        bars = self.header_bars(p)
        header_total = sum(b[1] for b in bars) + p['bar_gap'] * max(0, len(bars) - 1)
        grid_w = W - (header_total + p['header_gap'] if bars else 0)
        if grid_w <= 2 * lw + 0.1:
            r.error = 'Header is too thick for the overall width ({:.2f} mm left for pins)'.format(max(grid_w, 0))
            return r

        left = p['header_side'] != 'right'
        if left:
            hx = 0.0
            gx0, gx1 = W - grid_w, W
        else:
            hx = grid_w + p['header_gap']
            gx0, gx1 = 0.0, grid_w

        max_header_scale = None
        for bi, (lines, thick) in enumerate(bars):
            x0, x1 = hx, hx + thick
            paths.append([self._rect(x0, 0, x1, L, -gs)])
            paths.extend(self._text_paths(font, lines, p['header_text_height'], p['line_pitch'],
                                          (x0 + x1) / 2.0, L / 2.0))
            tl, _ = self.block_size(font, lines, p['header_text_height'], p['line_pitch'])
            avail = L - 2 * p['header_padding']
            if tl > avail + 1e-6:
                r.overflows.append(Overflow('header', bi, '\n'.join(lines), (x0, 0, x1, L), tl - avail, 0))
                sc = avail / tl if tl > 0 else 1
                max_header_scale = sc if max_header_scale is None else min(max_header_scale, sc)
            hx = x1 + p['bar_gap']

        # Pin grid ------------------------------------------------------------
        rows, cols = p['rows'], p['cols']
        ix0, ix1, iy0, iy1 = gx0 + lw, gx1 - lw, lw, L - lw
        cw = (ix1 - ix0 - (cols - 1) * lw) / cols
        ch = (iy1 - iy0 - (rows - 1) * lw) / rows
        if cw <= 0 or ch <= 0:
            r.error = 'Too many rows/columns for the size'
            return r

        grid = [self._rect(gx0, 0, gx1, L, -gs)]
        max_cell_scale = None
        for ri in range(rows):
            for ci in range(cols):
                x0 = ix0 + ci * (cw + lw)
                y0 = iy0 + ri * (ch + lw)
                grid.append(self._rect(x0, y0, x0 + cw, y0 + ch, gs))
                idx = ri * cols + ci
                lines = split_lines(p['cells'][idx])
                if not any(lines):
                    continue
                pin_paths.extend(self._text_paths(font, lines, p['text_height'], p['line_pitch'],
                                              x0 + cw / 2.0, y0 + ch / 2.0))
                tl, tt = self.block_size(font, lines, p['text_height'], p['line_pitch'])
                avail_l = ch - 2 * p['cell_padding']
                avail_t = cw - 2 * p['cell_padding']
                ol, ot = tl - avail_l, tt - avail_t
                if ol > 1e-6 or ot > 1e-6:
                    r.overflows.append(Overflow('cell', idx, '\n'.join(lines),
                                                (x0, y0, x0 + cw, y0 + ch), max(ol, 0), max(ot, 0)))
                sc = min(avail_l / tl if tl > 0 else 9e9, avail_t / tt if tt > 0 else 9e9)
                max_cell_scale = sc if max_cell_scale is None else min(max_cell_scale, sc)
        paths.insert(0, grid)

        # Shrink never goes below the minimum text height
        if max_header_scale is not None:
            r.shrink_header = max(mt, _floor(p['header_text_height'] * max_header_scale))
        if max_cell_scale is not None and max_cell_scale < 1:
            r.shrink_cells = max(mt, _floor(p['text_height'] * max_cell_scale))
        r.cant_shrink = (
            (max_header_scale is not None and _floor(p['header_text_height'] * max_header_scale) < mt) or
            (max_cell_scale is not None and max_cell_scale < 1 and _floor(p['text_height'] * max_cell_scale) < mt))

        # Header bars + their knocked-out text + the grid form one shape
        # (letters become holes in the bars, pin boxes holes in the grid).
        # Pin names are a separate shape so a name that overflows its box
        # can't get merged into the grid outline.
        def container(groups):
            c = svg.Text()
            c.paths = [g for g in groups if g]
            c.style['fill'] = True
            c.style['stroke-width'] = 0.0   # filled shapes only, no stroke
            return c
        g = svg.Group()
        g.items = [container(paths)]
        if pin_paths:
            g.items.append(container(pin_paths))
        r.svg = g
        return r


def _floor(v, step=0.05):
    import math
    return round(max(step, math.floor(v / step + 1e-9) * step), 2)
