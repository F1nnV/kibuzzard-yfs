"""Find fonts for KiBuzzard.

The free fonts ship in buzzard/typeface. Century Gothic is a commercial font, so it
is not included: it is loaded from the computer instead (Windows and Microsoft Office
install it). Font files are recognised by the family/style names stored inside them,
so any file name works.
"""
import os
import sys

TYPEFACE_DIR = os.path.join(os.path.dirname(os.path.realpath(__file__)), 'typeface')

# KiBuzzard font name -> (family, style) inside the font file
SYSTEM_FONTS = {
    'centurygothic': ('century gothic', 'regular'),
    'centurygothic_bold': ('century gothic', 'bold'),
}
DEFAULT_FONT = 'centurygothic_bold'
FALLBACK_FONT = 'UbuntuMono-B'
INSTALL_HELP_URL = 'https://github.com/F1nnV/kibuzzard-yfs#installing-century-gothic'

_found = None


def _search_dirs():
    home = os.path.expanduser('~')
    dirs = []
    if sys.platform == 'darwin':
        dirs += [os.path.join(home, 'Library', 'Fonts'), '/Library/Fonts',
                 '/Library/Fonts/Microsoft', '/Network/Library/Fonts']
        # Microsoft Office for Mac keeps its fonts inside the apps
        for app in ('Word', 'Excel', 'PowerPoint', 'Outlook', 'OneNote'):
            dirs.append('/Applications/Microsoft {}.app/Contents/Resources/DFonts'.format(app))
    elif sys.platform.startswith('win'):
        windir = os.environ.get('WINDIR', r'C:\Windows')
        dirs.append(os.path.join(windir, 'Fonts'))
        local = os.environ.get('LOCALAPPDATA')
        if local:
            dirs.append(os.path.join(local, 'Microsoft', 'Windows', 'Fonts'))
    else:
        dirs += [os.path.join(home, '.local', 'share', 'fonts'), os.path.join(home, '.fonts'),
                 '/usr/share/fonts', '/usr/local/share/fonts']
    return dirs


def _names(path):
    """(family, style) from a font file's name table, lower case."""
    from fontTools.ttLib import TTFont
    f = TTFont(path, lazy=True, fontNumber=0)
    try:
        table = f['name']
        def get(*ids):
            for i in ids:
                rec = table.getName(i, 3, 1, 0x409) or table.getName(i, 1, 0, 0)
                if rec is not None:
                    return rec.toUnicode().strip().lower()
            return ''
        return get(16, 1), get(17, 2)
    finally:
        f.close()


def find_system_fonts():
    """{kibuzzard name: path} for the commercial fonts found on this computer.
    The plugin's own typeface folder is checked first."""
    global _found
    if _found is not None:
        return _found
    found = {}
    for folder in [TYPEFACE_DIR] + _search_dirs():
        if len(found) == len(SYSTEM_FONTS):
            break
        try:
            entries = os.listdir(folder)
        except OSError:
            continue
        for fn in entries:
            low = fn.lower()
            if 'gothic' not in low or not low.endswith(('.ttf', '.otf')):
                continue
            path = os.path.join(folder, fn)
            try:
                family, style = _names(path)
            except Exception:
                continue
            for key, (fam, sty) in SYSTEM_FONTS.items():
                if key not in found and family.startswith(fam) and style == sty:
                    found[key] = path
    _found = found
    return found


def bundled_fonts():
    names = {}
    try:
        for fn in os.listdir(TYPEFACE_DIR):
            if fn.lower().endswith(('.ttf', '.otf')):
                names[os.path.splitext(fn)[0]] = os.path.join(TYPEFACE_DIR, fn)
    except OSError:
        pass
    return names


def all_fonts():
    """{name: path} of every font KiBuzzard can use on this computer."""
    system = find_system_fonts()
    used = set(os.path.normcase(p) for p in system.values())
    # (a Century Gothic file dropped into the typeface folder is listed once,
    # under its KiBuzzard name)
    fonts = {n: p for n, p in bundled_fonts().items() if os.path.normcase(p) not in used}
    fonts.update(system)
    return fonts


def available(name):
    return name in all_fonts()


def resolve(name):
    """The font to actually draw with: the requested one if present, else the fallback."""
    return name if available(name) else FALLBACK_FONT


def century_gothic_missing():
    return 'centurygothic_bold' not in all_fonts()
