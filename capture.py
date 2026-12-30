"""Explicit, silent, local gameplay capture. Never exposed through MCP."""
import argparse
import json
import os
from pathlib import Path
import re
import struct
import subprocess
import sys
import tempfile
from uuid import uuid4
import zlib

import engine as e

FPS = 30
MAX_SECONDS = 60
MAX_FRAME_BYTES = 16 * 1024 * 1024
MAX_SEQUENCE_BYTES = 512 * 1024 * 1024


def _local_path(path):
    """Check every existing component, not just the final file."""
    path = Path(path)
    if not path.is_absolute() or str(path).startswith(("\\\\", "//")):
        raise ValueError("A local absolute storage path is required")
    for parent in reversed(path.parents):
        e.checked(parent)
    return e.checked(path)


def _storage():
    _local_path(e.ROOT / "inbox")
    e.setup()
    return _local_path(e.ROOT / "inbox")


def _png_size(data):
    """Reject malformed containers before handing a bounded raster to FFmpeg."""
    if not data.startswith(b"\x89PNG\r\n\x1a\n"):
        raise ValueError("Invalid PNG frame")
    offset, size, image_data = 8, None, False
    while offset + 12 <= len(data):
        length = struct.unpack_from(">I", data, offset)[0]
        end = offset + length + 12
        if end > len(data):
            break
        kind = data[offset + 4:offset + 8]
        payload = data[offset + 8:end - 4]
        checksum = struct.unpack_from(">I", data, end - 4)[0]
        if checksum != zlib.crc32(kind + payload) & 0xffffffff:
            raise ValueError("Invalid PNG checksum")
        if size is None:
            if kind != b"IHDR" or length != 13:
                raise ValueError("PNG header required")
            size = struct.unpack_from(">II", payload)
            width, height = size
            if (not width or not height or max(size) > 8192
                    or ((width + 1) // 2 * 2) * ((height + 1) // 2 * 2) > 16_000_000):
                raise ValueError("Unsupported PNG picture size")
        elif kind in (b"IHDR", b"acTL", b"fcTL", b"fdAT"):
            raise ValueError("Each frame must be one still PNG")
        if kind == b"IDAT":
            image_data = True
        if kind == b"IEND":
            if length or end != len(data) or not image_data:
                break
            return size
        offset = end
    raise ValueError("Incomplete PNG frame")


def _snapshot(folder, destination):
    if (not re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9_-]{0,63}", folder)
            or Path(folder).is_reserved()):
        raise ValueError("Use a plain inbox folder name")
    source = _local_path(e.ROOT / "inbox" / folder)
    if not source.is_dir():
        raise ValueError("Missing PNG frame folder")
    files = []
    # Bound enumeration as well as decoding and encoding work.
    for path in source.iterdir():
        if len(files) == FPS * MAX_SECONDS:
            raise ValueError("Expected 1 to 1800 PNG frames")
        files.append(path)
    files.sort()
    if not files:
        raise ValueError("Expected 1 to 1800 PNG frames")
    dimensions, total = None, 0
    for index, path in enumerate(files, 1):
        if path.name != f"frame-{index:06d}.png":
            raise ValueError("Use contiguous frame-000001.png names with no other entries")
        _local_path(path)
        if not path.is_file() or not 0 < path.stat().st_size <= MAX_FRAME_BYTES:
            raise ValueError("Missing, empty or oversized PNG frame")
        # Snapshot validated bytes: the encoder never reopens the original input.
        with path.open("rb") as handle:
            data = handle.read(MAX_FRAME_BYTES + 1)
        total += len(data)
        if len(data) > MAX_FRAME_BYTES or total > MAX_SEQUENCE_BYTES:
            raise ValueError("PNG sequence exceeds the input size limit")
        size = _png_size(data)
        if dimensions is not None and size != dimensions:
            raise ValueError("All PNG frames must have the same dimensions")
        dimensions = size
        with (destination / path.name).open("xb") as handle:
            handle.write(data)
    return len(files)


def _encode(inbox, inputs, limits, seconds):
    for tool in (e.FFMPEG, e.FFPROBE):
        if not _local_path(tool).is_file():
            raise ValueError("Install the configured local FFmpeg tools first")
    identity = uuid4().hex
    pending = inbox / f"capture-{identity}-pending.mp4"
    output = inbox / f"capture-{identity}.mp4"
    command = [e.FFMPEG, "-hide_banner", "-loglevel", "error", "-nostdin", "-n",
               "-xerror", "-filter_threads", "1", *inputs, "-map", "0:v:0",
               "-an", "-sn", "-dn", *limits,
               "-vf", "pad=ceil(iw/2)*2:ceil(ih/2)*2,setsar=1",
               "-c:v", "libx264", "-preset", "fast", "-crf", "20",
               "-pix_fmt", "yuv420p", "-r", str(FPS), "-threads", "2",
               "-map_metadata", "-1", "-map_chapters", "-1",
               "-fflags", "+bitexact", "-flags:v", "+bitexact",
               "-movflags", "+faststart", "-f", "mp4", str(pending)]
    try:
        _local_path(pending)
        result = subprocess.run(command, capture_output=True, timeout=seconds + 30,
                                shell=False, creationflags=subprocess.CREATE_NO_WINDOW)
        if result.returncode:
            raise ValueError("Capture encoding failed")
        _local_path(pending)
        media = e.probe(pending.name)
        if (media["kind"] != "video" or media["audio"]
                or not 0 < media["seconds"] <= MAX_SECONDS + 1 / FPS):
            raise ValueError("Capture output validation failed")
        _local_path(inbox)
        _local_path(output)
        if output.exists():
            raise ValueError("Capture output already exists")
        # Windows rename refuses an existing destination: never replace an asset.
        pending.rename(output)
        return {"filename": output.name, "fps": FPS}
    finally:
        if pending.exists():
            e.checked(pending).unlink()


def window(title, seconds, confirmed):
    """Record only one explicitly named window, without audio or mouse cursor."""
    if not confirmed:
        raise ValueError("Explicit window capture confirmation is required")
    if (not title.strip() or title.strip().lower() == "desktop" or len(title) > 128
            or any(ord(char) < 32 or ord(char) == 127 for char in title)):
        raise ValueError("Use one explicit game window title")
    if type(seconds) is not int or not 1 <= seconds <= MAX_SECONDS:
        raise ValueError("Capture duration must be 1 to 60 whole seconds")
    if os.name != "nt":
        raise ValueError("Named window capture requires Windows")
    inbox = _storage()
    return _encode(inbox, ["-f", "gdigrab", "-framerate", str(FPS), "-draw_mouse", "0",
                           "-i", "title=" + title], ["-t", str(seconds)], seconds)


def frames(folder):
    """Encode an explicit, validated, numbered PNG sequence at exactly 30 fps."""
    inbox = _storage()
    with tempfile.TemporaryDirectory(prefix=".capture-", dir=inbox) as temporary:
        snapshot = Path(temporary)
        count = _snapshot(folder, snapshot)
        return _encode(inbox, ["-protocol_whitelist", "file", "-f", "image2",
                               "-framerate", str(FPS), "-start_number", "1",
                               "-err_detect", "explode", "-i",
                               str(snapshot / "frame-%06d.png")],
                       ["-frames:v", str(count)], MAX_SECONDS)


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(dest="command", required=True)
    record = commands.add_parser("window", help="Explicit opt-in recording of one named game window")
    record.add_argument("--title", required=True, help="Exact visible game window title; never desktop")
    record.add_argument("--seconds", required=True, type=int, help="Whole seconds, 1 through 60")
    record.add_argument("--confirm-window-capture", action="store_true",
                        help="Confirm permission and that this window contains only intended gameplay")
    sequence = commands.add_parser("frames", help="Import numbered PNGs from one plain inbox folder")
    sequence.add_argument("--folder", required=True,
                          help="Inbox folder containing only frame-000001.png onward, at 30 fps")
    try:
        args = parser.parse_args(argv)
    except SystemExit as exc:
        return int(exc.code)
    try:
        result = (window(args.title, args.seconds, args.confirm_window_capture)
                  if args.command == "window" else frames(args.folder))
    except (OSError, ValueError, subprocess.SubprocessError):
        # Do not echo window titles, local paths, FFmpeg output or media metadata.
        message = ("Explicit window capture confirmation is required"
                   if args.command == "window" and not args.confirm_window_capture
                   else "Capture failed; check local tools, input limits and capture permissions")
        print(message, file=sys.stderr)
        return 1
    print(json.dumps(result))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
