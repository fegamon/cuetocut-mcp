"""Synthetic-only tests for the explicit local capture CLI."""
import contextlib
import io
import json
from pathlib import Path
import struct
import subprocess
import tempfile
import unittest
from unittest.mock import patch
import zlib

import capture


def png(width=32, height=24, color=(20, 100, 180)):
    def chunk(kind, data):
        return (struct.pack(">I", len(data)) + kind + data
                + struct.pack(">I", zlib.crc32(kind + data) & 0xffffffff))
    pixels = (b"\0" + bytes(color) * width) * height
    return (b"\x89PNG\r\n\x1a\n"
            + chunk(b"IHDR", struct.pack(">IIBBBBB", width, height, 8, 2, 0, 0, 0))
            + chunk(b"IDAT", zlib.compress(pixels)) + chunk(b"IEND", b""))


class CaptureTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name) / "studio"
        self.root_patch = patch.object(capture.e, "ROOT", self.root)
        self.root_patch.start()
        self.addCleanup(self.root_patch.stop)

    def invoke(self, *args):
        out, err = io.StringIO(), io.StringIO()
        with contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
            status = capture.main(list(args))
        return status, out.getvalue(), err.getvalue()

    def sequence(self, count=3, **options):
        folder = self.root / "inbox" / "example-run"
        folder.mkdir(parents=True, exist_ok=True)
        for index in range(1, count + 1):
            (folder / f"frame-{index:06d}.png").write_bytes(png(**options))
        return folder

    def fake_encoder(self, cmd, **kwargs):
        self.command, self.run_options = cmd, kwargs
        Path(cmd[-1]).write_bytes(b"synthetic mock output")
        return subprocess.CompletedProcess(cmd, 0, b"", b"")

    def successful_mock(self, *args):
        with patch.object(capture.subprocess, "run", side_effect=self.fake_encoder), \
                patch.object(capture.e, "probe", return_value={
                    "kind": "video", "seconds": 1, "audio": False}):
            return self.invoke(*args)

    def test_window_requires_explicit_opt_in_before_process_or_output(self):
        with patch.object(capture.subprocess, "run") as run:
            status, out, err = self.invoke("window", "--title", "Example Game", "--seconds", "2")
        self.assertNotEqual(status, 0)
        self.assertEqual(out, "")
        self.assertIn("confirmation", err.lower())
        run.assert_not_called()
        self.assertFalse(self.root.exists())

    def test_window_invocation_is_one_named_window_no_audio_and_bounded(self):
        status, out, err = self.successful_mock(
            "window", "--title", "Example Game & echo NOT_A_COMMAND", "--seconds", "2",
            "--confirm-window-capture")
        self.assertEqual((status, err), (0, ""))
        result = json.loads(out)
        self.assertRegex(result["filename"], r"^capture-[0-9a-f]{32}\.mp4$")
        self.assertEqual(result["fps"], 30)
        self.assertTrue((self.root / "inbox" / result["filename"]).is_file())
        cmd = self.command
        self.assertEqual(cmd[cmd.index("-i") + 1], "title=Example Game & echo NOT_A_COMMAND")
        self.assertIn("gdigrab", cmd)
        self.assertIn("-an", cmd)
        self.assertIn("-nostdin", cmd)
        self.assertIn("libx264", cmd)
        self.assertEqual(cmd[cmd.index("-framerate") + 1], "30")
        self.assertEqual(cmd[cmd.index("-draw_mouse") + 1], "0")
        self.assertEqual(cmd[cmd.index("-t") + 1], "2")
        self.assertFalse(self.run_options.get("shell", False))
        self.assertLessEqual(self.run_options["timeout"], 32)
        self.assertNotIn("Example Game", out)
        self.assertEqual(len(list((self.root / "inbox").glob("*.mp4"))), 1)

    def test_invalid_window_inputs_never_run(self):
        for title, seconds in [("", "2"), ("desktop", "2"), ("Example\nGame", "2"),
                               ("Example Game", "0"), ("Example Game", "61"),
                               ("Example Game", "1.5")]:
            with self.subTest(title=title, seconds=seconds), \
                    patch.object(capture.subprocess, "run") as run:
                status, out, _ = self.invoke("window", "--title", title, "--seconds", seconds,
                                             "--confirm-window-capture")
                self.assertNotEqual(status, 0)
                self.assertEqual(out, "")
                run.assert_not_called()

    def test_frames_use_only_validated_local_numbered_input(self):
        self.sequence()
        status, out, err = self.successful_mock("frames", "--folder", "example-run")
        self.assertEqual((status, err), (0, ""))
        self.assertTrue((self.root / "inbox" / json.loads(out)["filename"]).is_file())
        self.assertIn("image2", self.command)
        self.assertEqual(self.command[self.command.index("-framerate") + 1], "30")
        self.assertEqual(self.command[self.command.index("-frames:v") + 1], "3")
        self.assertEqual(self.command[self.command.index("-protocol_whitelist") + 1], "file")
        self.assertFalse(any(p.name.startswith(".capture-") for p in (self.root / "inbox").iterdir()))

    def test_frame_folder_rejects_paths_urls_and_reserved_names(self):
        for name in ("../escape", "C:\\frames", "\\\\host\\share", "https://example.test", "CON", ".", ""):
            with self.subTest(name=name), patch.object(capture.subprocess, "run") as run:
                status, out, _ = self.invoke("frames", "--folder", name)
                self.assertNotEqual(status, 0)
                self.assertEqual(out, "")
                run.assert_not_called()

    def test_rejects_missing_gapped_extra_corrupt_and_mismatched_frames(self):
        folder = self.sequence()
        cases = [lambda: (folder / "frame-000002.png").unlink(),
                 lambda: (folder / "notes.txt").write_text("not a frame"),
                 lambda: (folder / "frame-000002.png").write_bytes(b"not PNG"),
                 lambda: (folder / "frame-000002.png").write_bytes(png(width=30))]
        for corrupt in cases:
            for file in folder.iterdir():
                file.unlink()
            self.sequence()
            corrupt()
            with self.subTest(corrupt=corrupt), patch.object(capture.subprocess, "run") as run:
                status, out, _ = self.invoke("frames", "--folder", "example-run")
                self.assertNotEqual(status, 0)
                self.assertEqual(out, "")
                run.assert_not_called()

    def test_rejects_empty_and_overlong_sequences_before_encoding(self):
        folder = self.sequence(0)
        for count in (0, 1801):
            if count:
                for index in range(1, count + 1):
                    (folder / f"frame-{index:06d}.png").write_bytes(b"x")
            with self.subTest(count=count), patch.object(capture.subprocess, "run") as run:
                self.assertNotEqual(self.invoke("frames", "--folder", "example-run")[0], 0)
                run.assert_not_called()

    def test_rejects_linked_source_without_encoding(self):
        folder = self.sequence()
        target = folder / "frame-000002.png"
        target.unlink()
        target.hardlink_to(folder / "frame-000001.png")
        with patch.object(capture.subprocess, "run") as run:
            self.assertNotEqual(self.invoke("frames", "--folder", "example-run")[0], 0)
            run.assert_not_called()

    def test_reparse_directory_is_rejected(self):
        self.sequence()
        original = capture.e.checked
        def reject(path):
            if Path(path).name == "example-run":
                raise ValueError("Links are not allowed")
            return original(path)
        with patch.object(capture.e, "checked", side_effect=reject), \
                patch.object(capture.subprocess, "run") as run:
            self.assertNotEqual(self.invoke("frames", "--folder", "example-run")[0], 0)
            run.assert_not_called()

    def test_encoder_failure_and_probe_failure_leave_no_output(self):
        self.sequence()
        for failure in ("encoder", "timeout", "probe"):
            def encode(cmd, **kwargs):
                Path(cmd[-1]).write_bytes(b"partial")
                if failure == "timeout":
                    raise subprocess.TimeoutExpired(cmd, kwargs["timeout"])
                return subprocess.CompletedProcess(cmd, 1 if failure == "encoder" else 0,
                                                   b"", b"private diagnostic")
            with self.subTest(failure=failure), \
                    patch.object(capture.subprocess, "run", side_effect=encode), \
                    patch.object(capture.e, "probe", side_effect=ValueError("private diagnostic")):
                status, out, err = self.invoke("frames", "--folder", "example-run")
                self.assertNotEqual(status, 0)
                self.assertEqual(out, "")
                self.assertNotIn("private diagnostic", err)
                self.assertEqual(list((self.root / "inbox").glob("*.mp4")), [])
                self.assertFalse(any(p.name.startswith(".capture-") for p in (self.root / "inbox").iterdir()))

    def test_synthetic_frames_create_real_h264_video_without_audio(self):
        self.sequence(6, width=33, height=25)
        status, out, err = self.invoke("frames", "--folder", "example-run")
        self.assertEqual((status, err), (0, ""))
        path = self.root / "inbox" / json.loads(out)["filename"]
        result = subprocess.run([capture.e.FFPROBE, "-v", "error", "-count_frames",
                                 "-show_streams", "-of", "json", str(path)],
                                capture_output=True, check=True, timeout=15,
                                creationflags=subprocess.CREATE_NO_WINDOW)
        streams = json.loads(result.stdout)["streams"]
        self.assertEqual(len(streams), 1)
        self.assertEqual(streams[0]["codec_name"], "h264")
        self.assertEqual(streams[0]["avg_frame_rate"], "30/1")
        self.assertEqual(streams[0]["nb_read_frames"], "6")
        self.assertEqual((streams[0]["width"], streams[0]["height"]), (34, 26))


if __name__ == "__main__":
    unittest.main()
