
import subprocess
import time
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

import engine as e


class Workspace(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        root = Path(tmp.name) / "studio"
        change = patch.object(e, "ROOT", root)
        change.start()
        self.addCleanup(change.stop)
        self.project = e.create_project()["project"]
        self.inbox = root / "inbox"

    def wait(self, job):
        from render import get_render_status
        for _ in range(900):
            state = get_render_status(job)
            if state["state"] not in ("running", "queued"):
                return state
            time.sleep(.1)
        self.fail("Render timeout")

    def media(self, name="still.png", source="color=blue:s=360x640"):
        subprocess.run([e.FFMPEG, "-v", "error", "-f", "lavfi", "-i", source,
                        "-frames:v", "1", self.inbox / name], check=True)
        return e.add_asset(self.project, name)["asset"]


class Projects(Workspace):
    def test_timing_and_persistence(self):
        a = self.media("café 01.png")
        scene = {"asset": a, "duration": 8, "title": "¡Hola!"}
        result = e.set_timeline(self.project, e.Timeline(scenes=[scene, scene]))
        self.assertEqual(result["frames"], 465)
        self.assertEqual(e.validate_project(self.project)["frames"], 465)
        self.assertTrue((self.inbox / "café 01.png").is_file())

    def test_boundaries(self):
        for name in ["../out.png", "NUL.png", "a:b.png", "file:" + "//x", "x.m3u8",
                     "A\\b.png", "f%02d.png", "CON .foo.png"]:
            with self.subTest(name=name), self.assertRaises(ValueError):
                e.add_asset(self.project, name)
        with self.assertRaises(ValueError):
            e.validate_project("../../tmp")
        for edits in [{"duration": float("nan")}, {"title": r"{\pos(0,0)}"},
                      {"asset": "../x"}, {"filter": "movie=other"}]:
            with self.assertRaises(ValueError):
                e.Scene(**({"asset": "a1"} | edits))

    def test_invalid_edits_are_not_saved(self):
        a = self.media()
        for timeline in [dict(scenes=[dict(asset=a, duration=3)]),
                         dict(scenes=[dict(asset="a2", duration=16)]),
                         dict(scenes=[dict(asset=a, duration=16)],
                              captions=[dict(start=2, end=19, text="no")])]:
            with self.assertRaises(ValueError):
                e.set_timeline(self.project, e.Timeline(**timeline))
        with self.assertRaises(ValueError):
            e.validate_project(self.project)
