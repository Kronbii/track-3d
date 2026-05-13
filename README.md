# track-3d

A Claude Code skill that turns a 2D racing-track diagram (PDF/PNG) into a
photoreal F1-style 3D Blender scene: traced asphalt + kerbs, tire walls,
concrete barriers, surrounding forest, F1 cars, sky/sun, and hero renders.

## Install

The skill lives in this repo and is exposed to Claude Code via a symlink:

```
~/.claude/skills/track-3d -> ~/repos/track-3d
```

Recreate the symlink if it ever breaks:

```bash
ln -s ~/repos/track-3d ~/.claude/skills/track-3d
```

## Invoke

In Claude Code, type `/track-3d` (or just hand Claude a track image and ask
to "make it 3D"). The skill auto-triggers because of the description in
`SKILL.md`.

## Layout

```
SKILL.md             ← workflow Claude reads on every run
PREFERENCES.md       ← accumulated user preferences (edit freely)
CHANGELOG.md         ← log every script change here
scripts/
  trace_track.py     ← /tmp/track_input-1.png -> /tmp/track_centerline.json
  build_scene.py     ← run inside Blender via MCP; builds the whole scene
  render_shots.py    ← snippets, one per render (aerial / corner / topdown)
```

## Iterating

The intent is to refine this skill over time:

- Preference learned ("always do X"): append a bullet to `PREFERENCES.md`.
- Behavior tweak ("more trees", "wider track"): change the constants at the
  top of `scripts/build_scene.py`. Log it in `CHANGELOG.md`.
- New element (grandstand, pit lane, weather): add behind a feature flag in
  `build_scene.py`, default OFF until proven.

## Requirements

- Blender with the Blender MCP connected to Claude Code (port 9876 by default)
- `pdftoppm` for PDF input
- `python3` with `numpy`, `Pillow`, `opencv-python` (incl. `cv2.ximgproc`)
