import json
import subprocess

from pathlib import Path

import engine as e
import render as r
from tests.test_project import Workspace


class Renders(Workspace):

    def test_preview(self):
        photo = self.media()
        subprocess.run([e.FFMPEG, "-v", "error", "-f", "lavfi", "-i",
                        "testsrc2=size=640x360:rate=24", "-f", "lavfi", "-i",
                        "sine=frequency=440", "-t", "9", self.inbox / "clip.mp4"], check=True)
        clip = e.add_asset(self.project, "clip.mp4")["asset"]
        e.set_timeline(self.project, e.Timeline(template="pulse", scenes=[
            dict(asset=photo, duration=4, motion="pan", animation="scale", title="Día 01"),
            dict(asset=clip, trim=.3, duration=8, effect="warm", transition="cut"),
            dict(asset=photo, duration=4, motion="zoom", effect="blur", title="End")],
            captions=[dict(start=1, end=2, text="50%: it's on")]))
        state = self.wait(r.start_render(self.project)["job"])
        self.assertEqual(state["state"], "done", state)
        path = Path(state["output"])
        video, audio = json.loads(subprocess.check_output([e.FFPROBE, "-v", "error",
            "-show_streams", "-of", "json", path]))["streams"]
        self.assertEqual((video["width"], video["height"], video["nb_frames"]), (360, 640, "465"))
        self.assertAlmostEqual(float(audio["duration"]), 15.5, delta=.05)
        def frame(t):
            return subprocess.check_output([e.FFMPEG, "-v", "error", "-ss", str(t), "-i", path,
                "-frames:v", "1", "-pix_fmt", "gray", "-f", "rawvideo", "-"])
        self.assertGreater(sum(x > 200 for x in frame(1.5)), 100)
        self.assertNotEqual(frame(.03), frame(1))

    def test_soundtrack_and_mixed_transitions(self):
        a = self.media()
        subprocess.run([e.FFMPEG, "-v", "error", "-f", "lavfi", "-i",
                        "sine=frequency=320:duration=6", self.inbox / "tone.wav"], check=True)
        bed = e.add_asset(self.project, "tone.wav")["asset"]
        timeline = e.Timeline(soundtrack=bed, scenes=[
            dict(asset=a, duration=4.1, transition=tr)
            for tr in ["cut", "wipeleft", "slideleft", "cut"]])
        e.set_timeline(self.project, timeline)
        saved = e.validate_project(self.project)
        self.assertEqual(saved["timeline"]["soundtrack"], bed)
        state = self.wait(r.start_render(self.project)["job"])
        self.assertEqual(state["state"], "done", state)
        def peak(t):
            data = subprocess.check_output([e.FFMPEG, "-v", "error", "-ss", str(t),
                "-i", state["output"], "-t", "0.2", "-f", "s16le", "-"])
            return max(memoryview(data).cast("h"))
        self.assertGreater(peak(2), 500)
        self.assertLess(peak(10), 8)

    def test_queue_cancel(self):
        a = self.media()
        e.set_timeline(self.project, e.Timeline(scenes=[dict(asset=a, duration=20)]))
        job = r.start_render(self.project, "final")["job"]
        with self.assertRaises(BlockingIOError):
            r.start_render(self.project)
        r.cancel_render(job)
        self.assertEqual(self.wait(job)["state"], "cancelled")
        self.assertFalse(list((e.ROOT / "jobs" / job).glob("*.mp4")))
