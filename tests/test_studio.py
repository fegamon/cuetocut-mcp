import subprocess
import unittest
from pathlib import Path

import engine as e
import render
from tests.test_project import Workspace



class Schema(unittest.TestCase):
    def test_data_only(self):
        base = {"scenes": [{"asset": "a1", "duration": 15}]}
        self.assertEqual(e.Timeline(**base).scenes[0].speed, 1)
        for field in [
            {"scenes": [dict(asset="a1", camera=dict(zoom=0))]},
            {"scenes": [dict(asset="a1", speed=30)]},
            {"sounds": [dict(asset="../../other", at=0)]},
            {"sounds": [dict(asset="a2", at=0, pan=2)]},
            {"layers": [dict(kind="pop", text=r"{\pos(0,0)}", start=0, end=1)]},
            {"layers": [dict(kind="pop", start=0, end=1)]},
            {"layers": [dict(kind="raw", start=0, end=1)]},
            {"layers": [dict(kind="burst", start=2, end=1)]},
            {"layers": [dict(kind="burst", start=0, end=1)] * 49},
            {"poster": -1},
        ]:
            with self.subTest(field=list(field)), self.assertRaises(ValueError):
                e.Timeline(**(base | field))


class Studio(Workspace):
    def test_burst_tilt_changes_pixels(self):
        photo = self.media()
        frames = []
        for tilt in (0, 20):
            edit = e.Timeline(scenes=[dict(asset=photo, duration=15)],
                              layers=[dict(start=0, end=1, kind="burst", tilt=tilt)])
            e.set_timeline(self.project, edit)
            result = self.wait(render.start_render(self.project)["job"])
            self.assertEqual(result["state"], "done", result)
            frames.append(subprocess.check_output([
                e.FFMPEG, "-v", "error", "-ss", "0.4", "-i", result["output"],
                "-frames:v", "1", "-pix_fmt", "rgb24", "-f", "rawvideo", "-"]))
        self.assertTrue(sum(abs(a-b) > 60 for a, b in zip(*frames)) > 100)

    def test_short_opener(self):
        a = self.media(source="testsrc2=size=640x360")
        info = e.set_timeline(self.project, e.Timeline(scenes=[
            dict(asset=a, duration=1.5, transition="cut", title="Start"),
            dict(asset=a, duration=14, camera=dict(zoom=1.3, to_zoom=1.0))]))
        self.assertEqual(info["frames"], 465)
        result = self.wait(render.start_render(self.project)["job"])
        self.assertEqual(result["state"], "done", result)

    def test_timed_edit(self):
        # A short landscape source moves from the red half to the blue half.
        subprocess.run([e.FFMPEG, "-v", "error", "-f", "lavfi", "-i",
                        "color=red:s=640x360:r=30,drawbox=x=320:y=0:w=320:h=360:c=blue:t=fill",
                        "-t", "8", self.inbox / "split.mp4"], check=True)
        clip = e.add_asset(self.project, "split.mp4")["asset"]
        for name, tone, duration in [("bed", 220, 16), ("cue", 440, 1)]:
            subprocess.run([e.FFMPEG, "-v", "error", "-f", "lavfi", "-i",
                            f"sine=frequency={tone}:duration={duration}",
                            self.inbox / f"{name}.wav"], check=True)
            e.add_asset(self.project, f"{name}.wav")
        scene = dict(asset=clip, duration=16, speed=.5,
                     camera=dict(x=0, to_x=1, zoom=1, to_zoom=1.2, shake=.05))
        layers = [dict(start=2+i, end=2.9+i, kind=k, text="TEST" if i < 2 else None)
                  for i, k in enumerate(["pop", "tag", "burst", "meter", "pointer", "wipe"])]
        timeline = e.Timeline(scenes=[scene], layers=layers, poster=2.5, soundtrack="a2",
                              sounds=[dict(asset="a3", at=3, pan=-1, duck=.1, gain=1.5)])
        e.set_timeline(self.project, timeline)
        state = self.wait(render.start_render(self.project)["job"])
        self.assertEqual(state["state"], "done", state)
        self.assertTrue(Path(state["poster"]).read_bytes().startswith(b"\x89PNG"))
        def samples(t, audio=False):
            args = (["-t", "0.25", "-f", "s16le"] if audio else
                    ["-frames:v", "1", "-pix_fmt", "rgb24", "-f", "rawvideo"])
            return subprocess.check_output([e.FFMPEG, "-v", "error", "-ss", str(t),
                                            "-i", state["output"], *args, "-"])
        self.assertGreater(samples(1)[0], 200)
        self.assertGreater(samples(14)[2], 200)
        for t in (2.4, 3.4, 4.25, 5.5, 6.4, 7.45):
            rgb = samples(t)
            self.assertGreater(max(rgb[1::3]), 120, t)
        def peaks(t):
            wave = memoryview(samples(t, True)).cast("h")
            return max(wave[::2]), max(wave[1::2])
        l, r = peaks(3.3)
        self.assertGreater(l, 1000)
        self.assertLess(r, peaks(2)[1] * .35)
        self.assertGreater(peaks(5)[1], r * 2)

    def test_out_of_bounds_edits(self):
        a = self.media()
        scenes = [dict(asset=a, duration=16)]
        for bad in [dict(poster=16), dict(layers=[dict(kind="burst", start=15, end=17)]),
                    dict(sounds=[dict(asset=a, at=1)])]:
            with self.assertRaises(ValueError):
                e.set_timeline(self.project, e.Timeline(scenes=scenes, **bad))
