"""Render a self-contained, silent, illustrated travel spot. No network or stock assets."""
import json
import math
import random
import struct
import time
import zlib

import engine as e
import render as r

W, H = 1350, 2400
PALETTES = [
    ("235866", "ffd297", "ffedb5", "e98654", "bf5044", "793747", "332c40", "131e30", "091626"),
    ("141f49", "a0b2cc", "f7e6be", "857dad", "645786", "363660", "1a2440", "101735", "0b1125"),
    ("8f392f", "ffb35e", "fff5b4", "de682e", "a43729", "702429", "481e2b", "281828", "170f1d"),
]


def chunk(kind, data):
    return struct.pack(">I", len(data)) + kind + data + struct.pack(">I", zlib.crc32(kind + data))


def draw(path, index):
    """Layer seeded mountain silhouettes over a gradient, then reflect in broken water."""
    rng = random.Random(index + 65)
    top, horizon, disc, *colors = map(bytes.fromhex, PALETTES[index])
    rows = []
    cx, cy = [(868, 577), (438, 512), (669, 675)][index]
    radius = [209, 125, 315][index]
    water = 1140
    for y in range(water):
        t = (y / water) ** .78
        tone = bytes(round(a + (b-a)*t) for a, b in zip(top, horizon))
        row = bytearray(tone * W)
        if abs(y - cy) < radius:
            span = round(math.sqrt(radius**2 - (y-cy)**2))
            row[(cx-span)*3:(cx+span)*3] = disc * (2*span)
        rows.append(row)

    def stroke(y, x, end, ink):
        left, right = max(0, x), min(W, end)
        if 0 <= y < len(rows) and right > left:
            rows[y][left*3:right*3] = ink * (right-left)

    if index == 1:
        for _ in range(320):
            x, y = rng.randrange(W), rng.randrange(790)
            if math.hypot(x-cx, y-cy) > radius:
                stroke(y, x, x+rng.randint(1, 3), disc)
    else:
        for i in range(7):
            x = (340 if not index else 980) + rng.randint(-170, 170)
            y, span = rng.randrange(320, 535), rng.randrange(11, 35)
            for u in range(-span, span+1):
                dy = round(.26*abs(u) + 3*math.sin(math.pi*abs(u)/span))
                stroke(y-dy, x+u, x+u+1, colors[-1])
                stroke(y-dy+1, x+u, x+u+1, colors[-1])
                if abs(u) < .65*span:
                    stroke(y-dy+2, x+u, x+u+1, colors[-1])

    for layer, ink in enumerate(colors[:-1]):
        ridge = [0.] * W
        for step in [410, 187, 91, 39, 17, 7, 3]:
            points = [rng.uniform(-1, 1) for _ in range(W//step+2)]
            for x in range(W):
                j, f = divmod(x, step)
                ridge[x] += (points[j]*(step-f)+points[j+1]*f)*.32
        for x in range(W):
            slope = (x/W-.5)*(-1)**(layer+index)
            y = int(766 + 94*layer + ridge[x] + 340*slope)
            if layer >= 3:
                y -= rng.randrange(14)
            for k in range(max(0, y), water):
                rows[k][x*3:x*3+3] = ink
    for y in range(water, H):
        d = y-water
        shift = int(rng.gauss(0, 3+d*.085))
        source = rows[max(0, water-1-d)]
        row = source[3*shift:] + source[:3*shift]
        darken = min(1, .27 + d/730)
        rows.append(row)
        for i in range(3):
            row[i::3] = row[i::3].translate(bytes(
                round(v*(1-darken)+colors[-1][i]*darken) for v in range(256)))
        if d < 515:
            for _ in range(4):
                x = rng.randrange(W)
                stroke(y, x, x+rng.randint(2, 65), colors[rng.choice([3, 4, 5])])
            if rng.random() < .26:
                x = int(cx+rng.gauss(0, 25+d*.14))
                stroke(y, x, x+rng.randint(3, 54), colors[0])

    for side in (1, -1):
        for _ in range(125):
            x = rng.randint(0, 640)
            base = int(1700+x*.88+rng.uniform(-50, 120))
            h = int(rng.uniform(.2, 1.1)*(640-x))
            x = x if side == 1 else W-1-x
            for j in range(h):
                half = int(j*.12*rng.uniform(.35, 1))
                stroke(base-h+j, x-half, x+half+1, colors[-1])
            for y in range(base, min(H, base+440)):
                stroke(y, x-38, x+39, colors[-1])
    raw = b"".join(b"\0"+row for row in rows)
    with path.open("xb") as dst:
        dst.write(b"\x89PNG\r\n\x1a\n" + chunk(b"IHDR", struct.pack(">IIBBBBB", W, H, 8, 2, 0, 0, 0))
                  + chunk(b"IDAT", zlib.compress(raw)) + chunk(b"IEND", b""))


def prepare():
    project = e.create_project()["project"]
    scenes = []
    for i, (title, label, motion, animation) in enumerate([
        ("First light", "01   /   THE RIDGE", "zoom", "rise"),
        ("Blue hour", "02   /   THE LAKE", "pan", "fade"),
        ("Stay wild", "03   /   THE TRAIL", "zoom", "scale"),
    ]):
        filename = f"alpine-{project[:8]}-{i}.png"
        draw(e.ROOT / "inbox" / filename, i)
        asset = e.add_asset(project, filename)["asset"]
        scenes.append(e.Scene(asset=asset, duration=5.5, title=title, label=label,
                              motion=motion, animation=animation))
    e.set_timeline(project, e.Timeline(scenes=scenes, poster=7.5, layers=[
        dict(kind="meter", start=.15, end=4.8, x=.5, y=.68, size=.42),
        dict(kind="burst", start=5.45, end=6.4, x=.32, y=.2, color="ivory", size=.54),
        dict(kind="tag", start=12, end=15.2, x=.5, y=.69, size=.68,
             text="SAVE THE ROUTE", color="gold", tilt=3),
    ]))
    return project


if __name__ == "__main__":
    project = prepare()
    print(json.dumps(dict(project=project)), flush=True)
    for profile in ("preview", "final"):
        start = time.monotonic()
        job = r.start_render(project, profile)["job"]
        while (status := r.get_render_status(job))["state"] in r.ACTIVE:
            time.sleep(.5)
        print(json.dumps(dict(job=job, elapsed=time.monotonic()-start, **status)), flush=True)
        if status["state"] != "done":
            raise SystemExit(1)
