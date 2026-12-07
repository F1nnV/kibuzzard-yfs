"""Connector box presets.

Team presets ship with the plugin in <plugin>/presets/*.json and are
read-only in the dialog (curate them in the repo and push).
Personal presets live in ~/Documents/KiCad/KiBuzzard/presets/*.json so
plugin updates never overwrite them.

File format:
    {
      "kibuzzard_preset": 1,
      "name": "Micro-Fit 1x2",
      "connector": { ...connector box settings... }
    }
"""
import json
import os
import re

PLUGIN_DIR = os.path.dirname(os.path.dirname(os.path.realpath(__file__)))
TEAM_DIR = os.path.join(PLUGIN_DIR, 'presets')
USER_DIR = os.path.join(os.path.expanduser('~'), 'Documents', 'KiCad', 'KiBuzzard', 'presets')

# Settings that describe the shape. Header/pin names are optional extras.
TEXT_KEYS = ('header', 'cells')


class Preset(object):
    def __init__(self, name, source, path, connector):
        self.name = name
        self.source = source        # 'team' | 'user'
        self.path = path
        self.connector = connector

    @property
    def label(self):
        return '{}: {}'.format('Team' if self.source == 'team' else 'Mine', self.name)

    @property
    def has_text(self):
        return any(k in self.connector for k in TEXT_KEYS)


def _load_dir(folder, source):
    out = []
    if not os.path.isdir(folder):
        return out
    for fn in sorted(os.listdir(folder), key=str.lower):
        if not fn.lower().endswith('.json'):
            continue
        path = os.path.join(folder, fn)
        try:
            with open(path, 'r', encoding='utf-8') as f:
                data = json.load(f)
            conn = data.get('connector')
            if not isinstance(conn, dict):
                continue
            name = data.get('name') or os.path.splitext(fn)[0]
            out.append(Preset(str(name), source, path, conn))
        except Exception:
            # A broken file shouldn't stop the dialog opening
            continue
    return out


def list_presets(team_dir=TEAM_DIR, user_dir=USER_DIR):
    return _load_dir(team_dir, 'team') + _load_dir(user_dir, 'user')


def _slug(name):
    s = re.sub(r'[^A-Za-z0-9._ -]+', '_', name).strip().replace(' ', '_')
    return s or 'preset'


def save_user_preset(name, connector, include_text=True, user_dir=USER_DIR):
    conn = dict(connector)
    if not include_text:
        for k in TEXT_KEYS:
            conn.pop(k, None)
    os.makedirs(user_dir, exist_ok=True)
    path = os.path.join(user_dir, _slug(name) + '.json')
    with open(path, 'w', encoding='utf-8') as f:
        json.dump({'kibuzzard_preset': 1, 'name': name, 'connector': conn}, f, indent=2, sort_keys=True)
    return path


def delete_user_preset(preset):
    if preset.source != 'user':
        raise ValueError('Team presets are read-only')
    os.remove(preset.path)
