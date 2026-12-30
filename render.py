"""Single local render slot shared across CLI, Claude Desktop and Codex."""
import json
import subprocess
import threading
import time
from contextlib import ExitStack
from typing import Literal
from uuid import uuid4

import compose
import engine as e

Profile = Literal["preview", "final"]
ACTIVE = ("queued", "running")


def verify(path, frames, profile):
    result = subprocess.check_output([e.FFPROBE, "-v", "error", "-show_streams",
                                      "-of", "json", path], timeout=15,
                                     creationflags=subprocess.CREATE_NO_WINDOW)
    v, a = json.loads(result)["streams"]
    size = (360, 640) if profile == "preview" else (1080, 1920)
    if ((v["width"], v["height"]) != size or v["avg_frame_rate"] != "30/1"
            or int(v["nb_frames"]) != frames or abs(float(a["duration"]) - frames/30) > .05):
        raise ValueError("Output failed duration or format checks")


def work(slot, folder, cmd, frames, profile, poster):
    partial = folder / "partial.mp4"
    output = folder / (profile + ".mp4")
    cancel = folder / "cancel"
    state = folder / "state.json"
    with slot:
        try:
            e.save(state, dict(state="running", frames=frames))
            deadline = time.monotonic() + 1200
            with (folder / "error.log").open("xb") as log, subprocess.Popen(
                    cmd, cwd=folder, stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL,
                    stderr=log, creationflags=subprocess.CREATE_NO_WINDOW) as proc:
                while proc.poll() is None:
                    if cancel.exists() or time.monotonic() > deadline:
                        proc.kill()
                        proc.wait()
                        break
                    time.sleep(.1)
            if cancel.exists():
                e.save(state, dict(state="cancelled"))
                return
            if proc.returncode:
                raise ValueError("FFmpeg failed or timed out")
            verify(partial, frames, profile)
            if cancel.exists():
                e.save(state, dict(state="cancelled"))
                return
            details = {}
            if poster is not None:
                target = folder / "poster.png"
                frame = min(frames-1, round(poster*e.FPS))
                subprocess.run([e.FFMPEG, "-nostdin", "-n", "-v", "error", "-ss",
                                str(frame/e.FPS), "-i", partial, "-frames:v", "1", target],
                               timeout=30, creationflags=subprocess.CREATE_NO_WINDOW, check=True)
                if not target.is_file():
                    raise ValueError("Poster frame missing")
                if cancel.exists():
                    target.unlink()
                    e.save(state, dict(state="cancelled"))
                    return
                details["poster"] = str(target)
            partial.rename(output)
            e.save(state, dict(state="done", output=str(output), percent=100, **details))
        except Exception as exc:
            import traceback
            with (folder / "error.log").open("a", encoding="utf-8") as log:
                traceback.print_exc(file=log)
            error = str(exc) if isinstance(exc, ValueError) else type(exc).__name__
            e.save(state, dict(state="failed", error=error, log=str(folder / "error.log")))
        finally:
            partial.unlink(missing_ok=True)


def start_render(project: str, profile: Profile = "preview") -> dict:
    """Start a preview (360x640) or final MP4 (1080x1920). Poll with the job ID."""
    if profile not in ("preview", "final"):
        raise ValueError("Bad profile")
    with ExitStack() as stack:
        stack.enter_context(e.lock("render.lock"))
        with e.lock("projects.lock"):
            doc = e.load(project)
        info = e.inspect(doc)
        cmd, graph = compose.build(doc, info, profile)
        job = uuid4().hex
        folder = e.ROOT / "jobs" / job
        folder.mkdir()
        (folder / "graph.txt").write_text(graph, encoding="ascii")
        (folder / "type.ass").write_text(compose.subtitles(doc.timeline), encoding="utf-8")
        e.save(folder / "snapshot.json", doc.model_dump())
        e.save(folder / "state.json", dict(state="queued", frames=info["frames"]))
        slot = stack.pop_all()
        try:
            args = slot, folder, cmd, info["frames"], profile, doc.timeline.poster
            threading.Thread(target=work, args=args, daemon=False).start()
        except Exception:
            slot.close()
            raise
        return dict(job=job)


def job_folder(job):
    e.setup()
    return e.checked(e.ROOT / "jobs" / e.token(job))


def get_render_status(job: str) -> dict:
    """Get progress, error or the absolute local MP4 path. Does not send file contents."""
    folder = job_folder(job)
    path = e.checked(folder / "state.json")
    result = json.loads(path.read_bytes())
    if result["state"] in ACTIVE:
        try:
            with e.lock("render.lock"):
                result = json.loads(path.read_bytes())
                if result["state"] in ACTIVE:
                    return dict(state="interrupted")
        except BlockingIOError:
            progress = e.checked(folder / "progress.txt")
            if progress.exists():
                lines = progress.read_text(encoding="ascii").splitlines()
                frames = [int(line[6:]) for line in lines if line.startswith("frame=")
                          and line[6:].isdigit()]
                result["percent"] = min(99, 100 * (frames or [0])[-1] // result["frames"])
    return result


def cancel_render(job: str) -> dict:
    """Request cancellation. Poll for terminal status; already completed files are preserved."""
    status = get_render_status(job)
    if status["state"] in ACTIVE:
        e.checked(job_folder(job) / "cancel").touch(exist_ok=True)
        return dict(state="cancelling")
    return status
