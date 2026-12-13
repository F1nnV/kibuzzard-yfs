#!/usr/bin/env python3
"""Build the KiCad Plugin and Content Manager (PCM) package and catalogue.

Usage (from the repo root):

    python3 pcm/build_pcm.py 1.0.1

This writes:
  dist/KiBuzzard-YFS-<version>.zip   the package (upload it to the GitHub release)
  pcm/packages.json                  the package list KiCad reads
  pcm/repository.json                the catalogue whose link people paste into KiCad

Then publish (see pcm/README.md):

    gh release create v<version> dist/KiBuzzard-YFS-<version>.zip --title v<version> --notes "..."
    git add pcm && git commit -m "Release <version>" && git push

Only files tracked by git go into the package, so Century Gothic can never be included.
"""
import datetime
import hashlib
import io
import json
import os
import subprocess
import sys
import zipfile

REPO = 'F1nnV/kibuzzard-yfs'
IDENTIFIER = 'com.github.F1nnV.kibuzzardyfs'
NAME = 'KiBuzzard (York Formula Student)'
KICAD_VERSION = '10.0'

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
PCM_DIR = os.path.join(ROOT, 'pcm')
DIST_DIR = os.path.join(ROOT, 'dist')
RAW = 'https://raw.githubusercontent.com/{}/main/pcm'.format(REPO)

CONTACT = {'name': 'York Formula Student', 'contact': {'web': 'https://github.com/{}'.format(REPO)}}

PACKAGE = {
    'name': NAME,
    'description': 'Silkscreen labels and connector pinout boxes, for internal use by York Formula Student.',
    'description_full': (
        'A fork of KiBuzzard by Greg Davill for the York Formula Student electronics team.\n\n'
        'Makes text labels and connector pinout boxes (a header bar plus a box for each pin) '
        'as silkscreen or copper footprints, with team presets, JLCPCB minimum-size checks and '
        'back-side support.\n\n'
        'Uses Century Gothic, which is not included: it is loaded from your computer '
        '(it comes with Microsoft Office). See the GitHub page for details.'),
    'identifier': IDENTIFIER,
    'type': 'plugin',
    'author': {'name': 'Greg Davill', 'contact': {'web': 'https://github.com/gregdavill/KiBuzzard'}},
    'maintainer': CONTACT,
    'license': 'MIT',
    'resources': {'homepage': 'https://github.com/{}'.format(REPO)},
    'tags': ['label', 'silkscreen', 'connector', 'pinout'],
}

# Files that are part of the repo but not the plugin
NOT_IN_PLUGIN = ('pcm/', 'dist/', '.gitignore')


def tracked_files():
    out = subprocess.check_output(['git', 'ls-files', '-z'], cwd=ROOT)
    return [f for f in out.decode('utf-8').split('\0') if f and not f.startswith(NOT_IN_PLUGIN)]


def icon_64():
    """64x64 PNG for the Plugin Manager (the toolbar icon scaled up)."""
    src = os.path.join(ROOT, 'icon.png')
    tmp = os.path.join(DIST_DIR, 'icon64.png')
    if sys.platform == 'darwin':
        subprocess.check_call(['sips', '-z', '64', '64', src, '--out', tmp],
                              stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        with open(tmp, 'rb') as f:
            return f.read()
    try:                            # elsewhere: scale with Pillow if it's installed
        from PIL import Image
        Image.open(src).resize((64, 64), Image.LANCZOS).save(tmp)
        with open(tmp, 'rb') as f:
            return f.read()
    except ImportError:
        with open(src, 'rb') as f:  # no Pillow: use the original size
            return f.read()


def main():
    if len(sys.argv) != 2:
        sys.exit(__doc__)
    version = sys.argv[1]
    os.makedirs(DIST_DIR, exist_ok=True)
    zip_name = 'KiBuzzard-YFS-{}.zip'.format(version)
    zip_path = os.path.join(DIST_DIR, zip_name)
    download_url = 'https://github.com/{}/releases/download/v{}/{}'.format(REPO, version, zip_name)

    metadata = dict(PACKAGE)
    metadata['$schema'] = 'https://go.kicad.org/pcm/schemas/v1'
    metadata['versions'] = [{'version': version, 'status': 'stable', 'kicad_version': KICAD_VERSION}]

    install_size = 0
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, 'w', zipfile.ZIP_DEFLATED) as z:
        for f in tracked_files():
            data = open(os.path.join(ROOT, f), 'rb').read()
            install_size += len(data)
            z.writestr('plugins/' + f, data)
        icon = icon_64()
        install_size += len(icon)
        z.writestr('resources/icon.png', icon)
        z.writestr('metadata.json', json.dumps(metadata, indent=2))
    data = buf.getvalue()
    with open(zip_path, 'wb') as f:
        f.write(data)

    entry = dict(PACKAGE)
    entry['versions'] = [{
        'version': version,
        'status': 'stable',
        'kicad_version': KICAD_VERSION,
        'download_url': download_url,
        'download_sha256': hashlib.sha256(data).hexdigest(),
        'download_size': len(data),
        'install_size': install_size,
    }]
    packages_bytes = (json.dumps({'packages': [entry]}, indent=2) + '\n').encode('utf-8')
    with open(os.path.join(PCM_DIR, 'packages.json'), 'wb') as f:
        f.write(packages_bytes)

    now = datetime.datetime.now(datetime.timezone.utc).replace(microsecond=0)
    repository = {
        '$schema': 'https://go.kicad.org/pcm/schemas/v1#/definitions/Repository',
        'name': 'York Formula Student KiCad plugins',
        'maintainer': CONTACT,
        'packages': {
            'url': RAW + '/packages.json',
            'sha256': hashlib.sha256(packages_bytes).hexdigest(),
            'update_time_utc': now.strftime('%Y-%m-%d %H:%M:%S'),
            'update_timestamp': int(now.timestamp()),
        },
    }
    with open(os.path.join(PCM_DIR, 'repository.json'), 'w') as f:
        json.dump(repository, f, indent=2)
        f.write('\n')

    print('Built {} ({:.1f} MB)'.format(os.path.relpath(zip_path, ROOT), len(data) / 1e6))
    print('Catalogue link for KiCad: {}/repository.json'.format(RAW))


if __name__ == '__main__':
    main()
