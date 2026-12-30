# Local gameplay capture

`capture.py` is an optional, local-only CLI. It is deliberately **not exposed over
MCP**. It produces a silent H.264 MP4 in `studio/inbox`, ready for the existing
`add_asset(project, filename)` operation through the engine CLI or MCP. It does
not create a project or register an asset automatically.

## Record one named game window

On Windows, with the configured local FFmpeg binaries available:

```powershell
python capture.py window --title "Example Game" --seconds 10 --confirm-window-capture
```

The confirmation flag is required for every invocation. Confirm that you have
permission to record and that this specific window contains only the intended
gameplay. The title must match the intended window; if multiple windows have the
same title, give the intended window a unique title first. There is no desktop,
region, automatic-window-selection, audio, microphone, mouse-cursor, arbitrary
FFmpeg-argument or background-recording option. Recording is limited to 1–60
whole seconds at 30 fps. Closing the window, capture restrictions or unsupported
rendering paths can make recording fail; there is no desktop fallback.

The recorder uses FFmpeg's local `gdigrab` named-window input, not a shell. Game
audio is intentionally excluded: add only separately authorized audio afterward.
Overlays or sensitive content drawn inside the selected window may appear in
the video. Review the resulting MP4 before using or sharing it. Recording does
not interact with a game API, process memory, account or network service.

## Import deterministic canvas or gameplay frames

Export PNGs using your own existing application workflow. Put them in a plain
folder below `studio/inbox`, with no other files or subdirectories:

```text
studio/inbox/example-run/frame-000001.png
studio/inbox/example-run/frame-000002.png
studio/inbox/example-run/frame-000003.png
```

```powershell
python capture.py frames --folder example-run
```

The folder name accepts ASCII letters, digits, hyphens and underscores, starting
with a letter or digit, up to 64 characters. It cannot be a path, URL, reserved
Windows device name, link or reparse point. Frames must start at 1, be contiguous,
and have matching dimensions. Animated PNGs are not accepted. Limits are 1–1800
frames, 16 MiB per PNG, 512 MiB total, 8192 pixels per side and 16 million pixels
after padding. Odd dimensions receive one padding pixel as needed for H.264.
Playback is always 30 fps, so 300 frames produce 10 seconds. This command never
executes an export script or runs application-supplied code.

Validated frame bytes are copied into a temporary local snapshot before encoding.
The snapshot is removed afterward, and original PNGs remain untouched. The input
protocol is restricted to local files. Symlinks, directory junctions, other
reparse points and hard-linked input files are rejected. These checks are a
local misuse guard, not isolation from a malicious process running as the same
OS user; do not change input or output directories while encoding.

## Output and failures

Success prints only generated, non-identifying JSON, for example:

```json
{"filename": "capture-0123456789abcdef0123456789abcdef.mp4", "fps": 30}
```

Pass that basename to `add_asset`. Encoding strips input metadata, disables audio,
and validates the resulting video with the engine's existing probe. Output names
are generated; callers cannot choose or overwrite an existing asset. A completed
file is renamed into place only after validation. On failure the command returns
a nonzero exit code, emits a generic diagnostic without the window title, local
paths or FFmpeg stderr, and removes its incomplete output. A forced process kill
or machine shutdown can leave temporary files, which are not successful captures.

This repository includes only synthetic PNG test fixtures generated in temporary
directories. No real gameplay, private application code or account information is
required. Unit tests mock named-window recording; they never record the desktop.

FFmpeg references: [gdigrab](https://ffmpeg.org/ffmpeg-devices.html#gdigrab),
[image2](https://ffmpeg.org/ffmpeg-formats.html#image2-1),
[main options](https://ffmpeg.org/ffmpeg.html#Main-options).
