import os

from .util import add_paths

dir_path = os.path.dirname(os.path.realpath(__file__))
paths = [
    os.path.join(dir_path, 'deps'),
    os.path.join(dir_path, 'deps', 'fonttools', 'Lib'),
    os.path.join(dir_path, 'deps', 'svg2mod'),
]

# A load error propagates to KiCad, which lists it under
# Tools > External Plugins > Show Plugin Errors.
with add_paths(paths):
    from .plugin import KiBuzzardPlugin
KiBuzzardPlugin().register()
