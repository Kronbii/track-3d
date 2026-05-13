---
name: track-3d
description: Turn a 2D racing-track diagram (PDF/PNG/JPG) into a 3D Blender scene — traced track, surroundings, vehicles, lighting, rendered hero shots. Trigger when the user provides a track layout and asks to recreate, model, render, visualize, or build it in 3D/Blender. Also covers iterating on an already-built track scene.
---

# Track → 3D Blender Scene

A reference workflow + working scripts, not a rigid pipeline. You have room to experiment.

## Read first

- `PREFERENCES.md` — current taste calls from past sessions. Apply unless this run signals otherwise.
- `CHANGELOG.md` — what changed last time, so you don't undo it accidentally.

## The shape of the job

1. **Trace** the centerline from the input image into points.
2. **Build** a Blender scene around those points: track surface, edges, surroundings, lights.
3. **Render** a few hero shots that show the result.
4. **Iterate** with the user; capture anything worth keeping in `PREFERENCES.md` / `CHANGELOG.md`.

That's the whole job. Everything below is a starting point — not a contract.

## Reference scripts

`scripts/trace_track.py` — extracts a closed-loop centerline from `/tmp/track_input-1.png` to `/tmp/track_centerline.json`. Reasonable defaults. Use as-is unless the trace fails (low coverage, many branch points), then dig in.

`scripts/build_scene.py` — a known-good Blender build: traced curve → asphalt + kerbs → tire walls + concrete → forest → F1 cars → sky + sun → Cycles. Has feature flags at the top. Treat it as the **current baseline**, not the only way. You're encouraged to:
- Tweak constants for this run (tree density, track width, camera angle, etc.).
- Skip elements that don't fit what the user asked for.
- Add new elements (grandstands, pit lane, weather, time of day, different vehicles). If they prove worth keeping, fold them in and log the change.
- Try a different aesthetic if the user signals one (rallycross with dirt, oval with banking, night race, rain — go for it).

`scripts/render_shots.py` — single-shot render snippets. Framing values are tuned for a ~50×35m layout; recalculate if the layout differs a lot.

## Things worth knowing (learned the hard way)

- Blender MCP must be available. If it isn't, say so and stop.
- The trace assumes a darker-than-background single closed loop. Weird inputs need a different approach (manual point picking, vector extraction).
- Each `mcp__blender__execute_blender_code` call is its own Python process — globals don't survive between calls. Re-import / re-derive what you need per call.
- One render per MCP call. Bundling renders has consistently timed out the socket.
- Volumetric haze + 1800 trees in Cycles = timeout. Prefer compositing for atmospheric fog.
- `Sky Texture` may or may not expose `NISHITA`. `HOSEK_WILKIE` is a safe fallback.
- Track width can be derived from the trace (`track_pixels / skeleton_pixels × scale`). Hardcode only when the user asks for a specific width.

## Iteration loop

After each run, when the user reacts:
- **Aesthetic preference** ("more realistic", "less green") → update `PREFERENCES.md`.
- **Specific tweak** ("wider track", "fewer trees") → adjust constants in `build_scene.py`; log it in `CHANGELOG.md`.
- **New capability** (grandstand, pit lane, night, rain) → add it. If the user keeps it, default it on and document it.
- **Something didn't work** → write it down so we don't repeat it.

Tell the user what you're changing in the skill, then do it. Don't silently rewrite their setup.

## File map

```
SKILL.md             — this file (high-level guide)
PREFERENCES.md       — current taste calls
CHANGELOG.md         — script-level changes per date
README.md            — outside-of-Claude docs
scripts/
  trace_track.py     — image → /tmp/track_centerline.json
  build_scene.py     — Blender code; full baseline scene
  render_shots.py    — per-shot render snippets
```
