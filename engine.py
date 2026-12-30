"""Local Reels: versioned, validated projects. Windows / Python 3.10+."""
import json
import time
import msvcrt
import os
import re
import stat
import subprocess
from contextlib import contextmanager
from pathlib import Path
from typing import Annotated, Literal
from uuid import uuid4

from pydantic import BaseModel, ConfigDict, Field, model_validator

BASE = Path(__file__).resolve().parent
ROOT = BASE / "studio"
FFMPEG = BASE / ".runtime/ffmpeg.exe"
FFPROBE = BASE / ".runtime/ffprobe.exe"
FPS = 30
FORMATS = {"png": "png_pipe", "jpg": "jpeg_pipe", "jpeg": "jpeg_pipe",
           "mp4": "mov", "mov": "mov", "m4a": "mov", "wav": "wav", "mp3": "mp3"}
Asset = Annotated[str, Field(pattern=r"^a[1-9][0-9]?$")]
Text = Annotated[str, Field(max_length=64, pattern=r"^[^{}\\\x00-\x1f]+$")]


class Model(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True, allow_inf_nan=False)


Fraction = Annotated[float, Field(ge=0, le=1)]
Zoom = Annotated[float, Field(ge=1, le=4)]


class Camera(Model):
    """Normalized framing. Omitted endpoints hold the starting value."""
    x: Fraction = .5
    y: Fraction = .5
    zoom: Zoom = 1
    to_x: Fraction | None = None
    to_y: Fraction | None = None
    to_zoom: Zoom | None = None
    shake: Fraction = 0


class Layer(Model):
    """A timed graphic on the global timeline; x and y are normalized screen positions."""
    kind: Literal["pop", "tag", "burst", "pointer", "meter", "wipe"]
    start: float = Field(ge=0, lt=60)
    end: float = Field(gt=0, le=60)
    text: Text | None = Field(None, max_length=28)
    color: Literal["gold", "ivory", "coral", "mint", "rose"] = "gold"
    x: Fraction = .5
    y: Fraction = .5
    size: float = Field(1, ge=.25, le=1.5)
    tilt: float = Field(0, ge=-30, le=30)

    @model_validator(mode="after")
    def check(self):
        if self.end - self.start < .09:
            raise ValueError("Each graphic must last at least 90 ms")
        if self.kind in ("pop", "tag"):
            if not (self.text or "").strip():
                raise ValueError("Text required")
        elif self.text is not None:
            raise ValueError("Only pop and tag take text")
        return self


class Sound(Model):
    """One synchronized effect. Duck is the fraction of background level to keep."""
    asset: Asset
    at: float = Field(ge=0, lt=60)
    trim: float = Field(0, ge=0, le=3600)
    length: float = Field(3, ge=.05, le=60)
    gain: float = Field(1, ge=0, le=2)
    pan: float = Field(0, ge=-1, le=1)
    rate: float = Field(1, ge=.5, le=2)
    reverse: bool = False
    duck: Fraction = 1


class Scene(Model):
    camera: Camera | None = None
    speed: float = Field(1, ge=.5, le=2)
    asset: Asset
    duration: float = Field(5, ge=1.5, le=60)
    trim: float = Field(0, ge=0, le=3600)
    title: Text | None = None
    label: Text | None = Field(None, max_length=30)
    animation: Literal["rise", "fade", "scale"] = "rise"
    motion: Literal["zoom", "pan", "still"] = "still"
    effect: Literal["clean", "warm", "mono", "blur"] = "clean"
    transition: Literal["fade", "slideleft", "wipeleft", "cut"] = "fade"

    @property
    def frames(self):
        return round(self.duration * FPS)


class Caption(Model):
    start: float = Field(ge=0)
    end: float = Field(le=60)
    text: Text


class Timeline(Model):
    layers: list[Layer] = Field(default_factory=list, max_length=48)
    sounds: list[Sound] = Field(default_factory=list, max_length=24)
    poster: float | None = Field(None, ge=0, lt=60)
    clip_mix: Fraction = 0
    scenes: list[Scene] = Field(min_length=1, max_length=16)
    captions: list[Caption] = Field(default_factory=list, max_length=120)
    soundtrack: Asset | None = None
    volume: float = Field(0.85, ge=0, le=1)
    template: Literal["editorial", "pulse"] = "editorial"

    def placements(self):
        cursor = 0
        for scene in self.scenes:
            yield cursor, scene
            cursor += scene.frames - (0 if scene.transition == "cut" else 15)


class Project(Model):
    version: Literal[1] = 1
    assets: dict[Asset, str] = Field(default_factory=dict, max_length=32)
    timeline: Timeline | None = None


def checked(path):
    try:
        info = path.lstat()
    except FileNotFoundError:
        return path
    if info.st_file_attributes & stat.FILE_ATTRIBUTE_REPARSE_POINT or (
            stat.S_ISREG(info.st_mode) and info.st_nlink != 1):
        raise ValueError("Links are not allowed")
    return path


def directory(path):
    checked(path).mkdir(exist_ok=True)
    return path


def setup():
    directory(ROOT)
    for part in ("inbox", "projects", "jobs"):
        directory(ROOT / part)


@contextmanager
def lock(name):
    setup()
    with checked(ROOT / name).open("a+b") as handle:
        handle.seek(0)
        try:
            msvcrt.locking(handle.fileno(), msvcrt.LK_NBLCK, 1)
        except OSError as exc:
            raise BlockingIOError("Busy: retry after the current operation") from exc
        yield  # Closing releases the byte lock, including after a process exit.


def token(value):
    if not re.fullmatch("[0-9a-f]{32}", value):
        raise ValueError("Invalid ID")
    return value


def save(path, data):
    temp = path.with_name(uuid4().hex + ".tmp")
    with temp.open("x", encoding="utf-8") as fp:
        json.dump(data, fp, ensure_ascii=False)
    # Windows refuses replacement while a polling reader briefly holds the file.
    for attempt in range(10):
        try:
            os.replace(temp, checked(path))
            return
        except PermissionError:
            if attempt == 9:
                raise
            time.sleep(.02)


def project_file(project):
    return checked(ROOT / "projects" / (token(project) + ".json"))


def load(project):
    return Project.model_validate_json(project_file(project).read_bytes())


def source(name):
    suffix = name.rsplit(".", 1)[-1].lower()
    if (not re.fullmatch(r"[\w-][\w .()-]{0,110}\.[a-zA-Z0-9]+", name)
            or suffix not in FORMATS or Path(name).is_reserved()):
        raise ValueError("Use a plain inbox filename: JPG, PNG, MP4, MOV, WAV, MP3 or M4A")
    path = checked(ROOT / "inbox" / name)
    if not path.is_file() or not 0 < path.stat().st_size <= 2_000_000_000:
        raise ValueError("Missing, empty or oversized inbox file")
    return path, FORMATS[suffix]


def inputs(name):
    path, fmt = source(name)
    return ["-protocol_whitelist", "file", "-f", fmt, "-threads", "2", "-i", str(path)]


def probe(name):
    cmd = [FFPROBE, "-v", "error", "-show_entries",
           "stream=codec_type,width,height,duration:format=duration", "-of", "json", *inputs(name)]
    result = subprocess.run(cmd, capture_output=True, timeout=15, creationflags=subprocess.CREATE_NO_WINDOW)
    if result.returncode:
        raise ValueError("Unsupported or corrupt media")
    data = json.loads(result.stdout)
    streams = data.get("streams", [])
    video = next((s for s in streams if s["codec_type"] == "video"), None)
    audio = any(s["codec_type"] == "audio" for s in streams)
    kind = "image" if source(name)[1].endswith("_pipe") else "video"
    if name.lower().endswith((".wav", ".mp3", ".m4a")):
        kind = "audio"
    if kind == "audio" and not audio:
        raise ValueError("Audio track required")
    if kind != "audio" and (not video or not 1 <= video["width"] * video["height"] <= 16_000_000
                            or max(video["width"], video["height"]) > 8192):
        raise ValueError("Unsupported picture size")
    seconds = float((video or {}).get("duration", data.get("format", {}).get("duration", 0)))
    if kind != "image" and not 0 < seconds <= 7200:
        raise ValueError("Invalid media duration")
    return dict(kind=kind, seconds=seconds, audio=audio)


def inspect(doc):
    timeline = doc.timeline
    if not timeline:
        raise ValueError("Set a timeline first")
    media = {}

    def lookup(asset):
        if asset not in doc.assets:
            raise ValueError("Unknown asset: " + asset)
        if asset not in media:
            media[asset] = probe(doc.assets[asset])
        return media[asset]

    for start, scene in timeline.placements():
        item = lookup(scene.asset)
        if scene.camera and scene.motion != "still":
            raise ValueError("Choose either camera or photo motion")
        if item["kind"] == "image":
            if scene.trim or scene.speed != 1:
                raise ValueError("Trim and speed require video")
        elif (item["kind"] != "video" or scene.motion != "still"
              or scene.trim + scene.frames / FPS * scene.speed > item["seconds"] + .001):
            raise ValueError("Check video length, trim and motion (photos only)")
        frames = start + scene.frames
    if not 450 <= frames <= 1800:
        raise ValueError(f"Expected 15–60s after overlaps; got {frames / FPS:.2f}s")
    last = 0
    for c in timeline.captions:
        if not last <= c.start < c.end <= frames / FPS or c.end - c.start < 0.3:
            raise ValueError("Captions must be ordered, non-overlapping and within the reel")
        last = c.end
    if any(layer.end > frames / FPS for layer in timeline.layers):
        raise ValueError("Graphics must fit the reel")
    if timeline.poster is not None and timeline.poster >= frames / FPS:
        raise ValueError("Poster time outside the reel")
    for sound in timeline.sounds:
        source = lookup(sound.asset)
        if (not source["audio"] or sound.at >= frames / FPS
                or sound.trim >= source["seconds"]):
            raise ValueError("Check sound asset, start and trim")
    if timeline.soundtrack and not lookup(timeline.soundtrack)["audio"]:
        raise ValueError("Soundtrack requires an audio stream")
    return dict(frames=frames, seconds=frames / FPS, media=media)


def create_project() -> dict:
    """Create a blank vertical reel. Put local files in the returned inbox."""
    with lock("projects.lock"):
        project = uuid4().hex
        save(project_file(project), Project().model_dump())
        return dict(project=project, inbox=str(ROOT / "inbox"))


def add_asset(project: str, filename: str) -> dict:
    """Register an existing inbox basename. No paths, URLs, copying or uploads."""
    with lock("projects.lock"):
        doc = load(project)
        info = probe(filename)
        by_name = {name: key for key, name in doc.assets.items()}
        if filename not in by_name and len(by_name) >= 32:
            raise ValueError("Too many assets")
        asset = by_name.get(filename, f"a{len(doc.assets)+1}")
        doc.assets[asset] = filename
        save(project_file(project), doc.model_dump())
        return dict(asset=asset, **info)


def set_timeline(project: str, timeline: Timeline) -> dict:
    """Replace the edit. Seconds, 15–60 total; outgoing transitions overlap 0.5s except cut.
    Use camera for video or photo reframing. Layers, sounds, poster and captions use global
    seconds. A soundtrack replaces clip sound unless clip_mix is positive."""
    with lock("projects.lock"):
        doc = load(project)
        doc.timeline = timeline
        result = inspect(doc)
        save(project_file(project), doc.model_dump())
        return result


def validate_project(project: str) -> dict:
    """Recheck media and return the saved edit for revisions. Never returns media bytes."""
    with lock("projects.lock"):
        doc = load(project)
        return dict(**inspect(doc), timeline=doc.timeline.model_dump(exclude_none=True))
