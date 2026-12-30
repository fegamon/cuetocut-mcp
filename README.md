# CueToCut

**Turn a timeline into a vertical video.** Edit local media with a JSON command or let an MCP client make the same edit. Rendering happens on your Windows machine. You do not need a cloud video service, API key, desktop automation or a running editor.

**Windows x64** · **Python 3.10+** · **FFmpeg + ffprobe** · **MIT source** · **Experimental**

[Quick start](#quick-start) · [Timeline cookbook](docs/timeline.md) · [Capture](docs/capture.md) · [Contribute](CONTRIBUTING.md) · [Security](SECURITY.md)

## Last Delivery · 20-second demo

One pizza. Eight seconds. No bridge.

<p align="center">
  <a href="https://github.com/fegamon/cuetocut-mcp/releases/download/showcase/CueToCut-Last-Delivery.mp4">
    <img src="https://github.com/fegamon/cuetocut-mcp/releases/download/showcase/Last-Delivery.gif" width="216" height="384" alt="Last Delivery: a robot courier jumps a gap in a neon city to deliver a pizza to a cat. Select for the full video with sound.">
  </a>
</p>

<p align="center">
  <a href="https://github.com/fegamon/cuetocut-mcp/releases/download/showcase/CueToCut-Last-Delivery.mp4"><strong>Download the full video with sound</strong></a> · MP4 · 1080 × 1920 · 30 fps · 11 MB
</p>

The animation was made separately. CueToCut imported the numbered frames, cut eight shots, animated the camera, added a boost meter, bursts and wipes, mixed music with timed effects, and exported the video and poster. The silent preview above is compressed for the README.

## What can I make?

| Task | Tools |
|---|---|
| Cut a short story | Trim, slow down, reframe, zoom, animate a camera move, add shake and transition between scenes |
| Direct attention | Kinetic type, badges, particles, arrows, progress meters, wipes and timed captions |
| Design sound | Balance footage and music, place effects, pan, reverse, pitch-shift and duck the background |
| Prepare assets | Record a specific window with consent, encode numbered PNGs or draw a [motion card](canvas/index.html) offline |
| Review and deliver | Generate a preview, check progress, cancel, export a portrait MP4 and select a poster frame |

The engine edits supplied media. It does not generate footage from text, transcribe speech, play a game, upload assets or publish to social networks. A connected AI application may send prompts and tool results, including filenames and paths, to its provider. Use the CLI for an entirely local workflow after setup.

## Quick start

Tested on Windows x64, Python 3.10.11, FFmpeg/ffprobe 9.1 Essentials, Microsoft Georgia and Segoe UI. The local install uses an ignored virtual environment and ignored executables, not a system PATH lookup. On a new checkout:

```powershell
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install --only-binary=:all: -r requirements.txt
.\.venv\Scripts\python.exe -m pip check
```

Use a supported, patched Python installation. The two direct packages are pinned, but this is not a fully locked environment. [Dependency and licensing notes](THIRD_PARTY.md).

Place matching, verified Windows binaries in `.runtime/ffmpeg.exe` and `.runtime/ffprobe.exe`. The tested [Gyan Essentials](https://www.gyan.dev/ffmpeg/builds/) archive SHA-256 was `b9bbbb3acece000cbeec994f856649354e52c773807841e78908374b24d658fd`. The current release URL changes: verify the publisher's checksum for the actual release. Requires libass, libx264, AAC, zoompan, xfade, eq and gblur. Binaries and fonts are not distributed here. Review [FFmpeg licensing](https://ffmpeg.org/legal.html) before redistributing a build. See [the build used for tests](https://github.com/GyanD/codexffmpeg/releases/tag/9.1). Do not put executables in a source release.

```powershell
$py = (Resolve-Path .venv\Scripts\python.exe).Path
& $py -m unittest discover -v
& $py demo.py  # original illustrated sample, preview and final, silent
& $py reels.py create_project '{}'
```

The demo generates three original illustrations and a 15.5-second reel without downloaded assets. Find the files under `studio/jobs/`. A first full render may take several minutes.

## First edit

1. Use a **trusted checkout**. Put copies of your own photos, clips and optional audio directly in `studio/inbox/`. Keep the files unchanged through the render. Use simple basenames, e.g. `front.jpg`, `interior.mp4`, `close.png`. The engine never edits the originals.
2. Fully quit and restart the configured client. In a new conversation ask:

   > Use cuetocut-mcp. Make a 15.5-second editorial portrait reel. Register front.jpg, interior.mp4 and close.png from the inbox. Use 5.5 seconds each, zoom on the first photo, still on the video, pan on the last photo, with fades between. Titles: Arrival, Inside, Open daily. Keep the project ID. Render a preview, poll until done and give me the local MP4 path. Wait before the final export.

3. Check framing and timing. Ask for changes by project ID. The agent can retrieve the last valid edit via `validate_project`. Approve a final export when ready. Approval is a workflow convention, not a software gate.
4. Each render gets a separate `studio/jobs/<job>/` with snapshot, ASS text, progress, log and MP4. Only completed files are promoted to `preview.mp4` or `final.mp4`. Keep the IDs across chats. Files persist until manually removed; no automatic cleanup.

## Local MCP registration

Use the same absolute values in both hosts. No launch-time package installs. For [Codex](https://developers.openai.com/codex/mcp/):

```powershell
$server = (Resolve-Path reels.py).Path
codex mcp add cuetocut-mcp -- $py -E -s -B $server serve
```

For [Claude Desktop](https://py.sdk.modelcontextprotocol.io/get-started/real-host/), use Settings → Developer → Edit Config. On Windows the documented default is `%APPDATA%\Claude\claude_desktop_config.json`. Merge the entry below into the existing object, replacing the example root. Never overwrite unrelated settings.

```json
{"mcpServers":{"cuetocut-mcp":{
  "command":"C:/path/to/repo/.venv/Scripts/python.exe",
  "args":["-E","-s","-B","C:/path/to/repo/reels.py","serve"]
}}}
```

When upgrading, rename your existing MCP server entry to `cuetocut-mcp` instead of adding a second entry. Keep the same executable, arguments and studio folder. Restart both clients after changes. If the entry is missing, check the active config path and host logs. Moving the repository or changing branches can break startup or change executed code. To disconnect, remove only this entry in Claude and run `codex mcp remove cuetocut-mcp`. Do not trust edits from other users to this directory.

## Tool contract

CLI: `python reels.py ACTION` reads one UTF-8 JSON object on stdin, or accepts it as a positional argument. Standard output is JSON. CLI start prints the job ID and stays alive until the worker finishes; poll from another process. MCP stays responsive to other calls during a render.

- `create_project {}` → project ID and inbox. Version 1 files are kept in `studio/projects/`.
- `add_asset {project,filename}` → asset ID (a1, a2, …), kind and duration. Up to 32 registrations per project. Supports PNG, JPEG, MP4/MOV, WAV, M4A and MP3. No paths, links, playlists or URLs.
- `set_timeline {project,timeline}` replaces the complete edit after checks. Example **timeline**:

```json
{
  "template":"editorial",
  "scenes":[
    {"asset":"a1","duration":8,"motion":"zoom","label":"01 / FIELD NOTES","title":"Arrival","animation":"rise","transition":"wipeleft"},
    {"asset":"a2","duration":8,"trim":1,"effect":"warm","title":"Open daily","animation":"scale"}
  ],
  "captions":[{"start":1.2,"end":3.8,"text":"A slow morning by the lake."}],
  "volume":0.85
}
```

- `validate_project {project}` → saved timeline, timing, media properties. No media bytes.
- `start_render {project,profile}` → job ID. One shared slot, no backlog: retry when busy. `preview` (default) 360×640; `final` 1080×1920 H.264 CRF 17, AAC stereo 48 kHz. Both 30 fps, MP4 fast start. Set `poster` on the timeline to export a matching PNG.
- `get_render_status {job}` → queued/running, done with path, cancelled, interrupted or failed. Inspect local error.log on failure. A stopped host may require a fresh render.
- `cancel_render {job}` requests a stop. Check the terminal state; a concurrent finish may win.

## Editorial limits

Seconds are rounded to frames. 1–16 scenes, 1.5–60 seconds each, 15–60 seconds net. Each outgoing fade, slideleft or wipeleft overlaps by 0.5 seconds; cut has no overlap. The final transition is ignored. Source video needs enough footage after trim. Center crop fills 9:16 by default; use square-pixel SDR sources. Photo motion: still, zoom or pan. Effects: clean, warm, mono, blur. Templates: editorial (serif) or pulse (bold). Text animation: rise, fade or scale. Keep titles short and review line breaks; labels ≤30 characters, titles and captions ≤64. No ASS markup, braces, backslashes or line breaks. Up to 120 ordered global captions, minimum 0.3 seconds. No transcription. Optional soundtrack asset replaces source audio unless clip_mix is set; short audio is padded with silence. Volume 0–1.

Local only does not mean sandboxed. Only use trusted media and a private workspace. The server validates filenames, rejects links, forces demuxers, runs fixed programs without a shell and never accepts raw filter strings. It does not protect against a local user racing file changes or decoder defects. Keep runtimes patched. Limits: 2 GB per input, 16 megapixels, 8192 pixels per side, 20-minute render timeout. Heavy jobs can still use substantial RAM or disk. No automatic posting or remote generation.

## Develop locally

- **Model and storage:** `engine.py` validates declarative inputs and manages the private inbox.
- **Compilation:** `compose.py`, `motion.py` and `mix.py` emit a bounded graph and drawing track.
- **Execution:** `render.py` serializes jobs and verifies output before promotion.
- **Adapters:** `reels.py` exposes the same seven operations to CLI and MCP. `capture.py` is intentionally separate.
- **Community:** use a fork and a pull request into `main`. Read the [contribution guide](CONTRIBUTING.md), [conduct rules](CODE_OF_CONDUCT.md) and [maintainer checklist](docs/maintainers.md). Run `python public_check.py` in a Git checkout to inspect indexed files before sharing.

[MIT](LICENSE) covers the original source. Third-party programs, fonts and user media remain under their own terms.
