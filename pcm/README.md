# Publishing a new version

The team installs KiBuzzard through KiCad's Plugin and Content Manager, from the link

    https://raw.githubusercontent.com/F1nnV/kibuzzard-yfs/main/pcm/repository.json

To release an update (you need `git` and the GitHub CLI `gh`):

1. Commit your changes to `main`.
2. Build the package with a higher version number than the last release:

   ```bash
   python3 pcm/build_pcm.py 1.0.1
   ```

   This creates `dist/KiBuzzard-YFS-1.0.1.zip` and updates `pcm/packages.json` and
   `pcm/repository.json`.
3. Publish the ZIP as a GitHub release:

   ```bash
   gh release create v1.0.1 dist/KiBuzzard-YFS-1.0.1.zip --title "v1.0.1" --notes "What changed"
   ```

4. Commit and push the updated catalogue:

   ```bash
   git add pcm && git commit -m "Release 1.0.1" && git push
   ```

KiCad offers the update the next time someone opens the Plugin and Content Manager.

Notes:
- Only files tracked by git are packaged, so Century Gothic is never included.
- Team presets (`presets/*.json`) ship in the package; add or change them before building.
- The release must exist before people update; publish the release, then push `pcm/`.
