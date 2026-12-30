# Timeline cookbook

Use seconds relative to the start of the **output**, not source time, except for explicit trims. The same JSON runs through CLI and MCP. [Field notes](../examples/field-notes.json) is a complete 16.5-second edit with all six graphic types, a speed change, a moving crop, captions, an audio bed and synchronized effects. Media is not bundled.

## Reproduce the example

Run PowerShell 7 from the repository root after setup, using assets you have permission to edit. Put these four distinct files in `studio/inbox` after creating the project. Use an SDR landscape or portrait clip at least ten seconds long, one image, background audio and a short effect. Do not move or replace inputs until the job finishes.

```powershell
$py = (Resolve-Path .venv/Scripts/python.exe).Path
$p = (& $py reels.py create_project '{}' | ConvertFrom-Json).project
# Copy clip.mp4, ridge.png, bed.wav and accent.wav into studio/inbox now.
foreach ($file in 'clip.mp4','ridge.png','bed.wav','accent.wav') {
  @{project=$p;filename=$file} | ConvertTo-Json -Compress | & $py reels.py add_asset
  if ($LASTEXITCODE) { throw 'Check the input and start with a blank project.' }
}
$edit = Get-Content examples/field-notes.json -Raw | ConvertFrom-Json
@{project=$p;timeline=$edit} | ConvertTo-Json -Depth 12 -Compress | & $py reels.py set_timeline
if ($LASTEXITCODE) { throw 'Invalid edit' }
$job = (@{project=$p;profile='preview'} | ConvertTo-Json -Compress | & $py reels.py start_render | ConvertFrom-Json).job
@{job=$job} | ConvertTo-Json -Compress | & $py reels.py get_render_status
```

Use the same project with profile `final` after review. The CLI waits for its worker when the process exits; MCP returns the job ID immediately. Use ASCII filenames or send UTF-8 JSON. Re-registering a file in a project reuses its ID.

## Direct the edit

- **Scenes.** A clip of duration 4 at speed 1.5 consumes 6 seconds of source after `trim`. Video speed ranges from 0.5 to 2 and affects its own audio tempo. Use `transition: "cut"` to hit a precise boundary. Otherwise subtract half a second per outgoing transition when computing total time. Place a `wipe` graphic across a cut for a graphic transition without shortening the reel.
- **Camera.** Set `camera` on a video or photo instead of a photo motion preset. Coordinates range from 0 (left/top) through 0.5 (center) to 1 (right/bottom) within available crop travel. Zoom ranges from 1 to 4. Set `to_x`, `to_y` or `to_zoom` to ease to a new composition. A missing end holds its start. For a punch-in, cut to a short scene with higher zoom and a small `shake` (0–1). There is no object tracking.
- **Layers.** Up to 48 globally timed drawings. Use `start` and `end` within the reel, at least 0.09 s apart. For positioned graphics set `x` and `y` from 0 to 1, `size` from 0.25 to 1.5 and `tilt` in degrees from −30 to 30. Palette: gold, ivory, coral, mint, rose. Use `pop` and `tag` with up to 28 characters of plain text. Use `burst`, `pointer`, `meter` or a full-screen `wipe` without text. Wipes use a fixed angle and path. Later drawings can cover earlier ones. Check clipping, contrast and platform controls in the preview.
- **Mix.** The optional `soundtrack` starts at zero. With it, use `clip_mix` from 0 to 1 to retain source sound underneath. Without it, original scene sound is kept. The `volume` fader applies to this combined background. Use up to 24 entries in `sounds`. Each takes a registered audio-bearing asset and global `at` time. Optional: source `trim`, maximum output `length` (0.05–60, default 3), `rate` (0.5–2, changes pitch), `reverse`, `gain` (0–2), stereo balance `pan` (−1 left to 1 right) and `duck` (0–1, remaining background level during the cue). Overlapping duck values multiply. The master has short fades; layered mixes use peak limiting. This is not loudness normalization.
- **Poster.** Set `poster` to a time before the end. The status response includes the path to the corresponding PNG from the encoded video. The poster matches the selected render resolution.

## Canvas cards and game footage

Open [motion cards](../canvas/index.html) directly from a trusted checkout in a recent desktop browser supporting the [directory picker](https://developer.mozilla.org/en-US/docs/Web/API/Window/showDirectoryPicker). No web server, script input, network connection or browser extension is required. Enter a title, supporting line, accent and optional local PNG/JPEG. Preview, then choose an **empty** folder such as `studio/inbox/card` and allow writes only there. Export writes one PNG per frame; interrupted exports can leave partial files. Pick a new empty folder for a retry. If the picker is unavailable, use the regular timeline layers instead.

Run `python capture.py frames --folder card` to convert the sequence. Register the returned filename with `add_asset` and use a scene matching its duration. The same [capture adapter](capture.md) accepts other deterministic PNG sequences, or an explicitly selected local game window. It never runs an arbitrary game, injects input or reads a private codebase. Bringing a particular game simulation into this workflow is the asset owner's responsibility.
