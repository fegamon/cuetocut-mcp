"""Deterministic typography and motion graphics in 1080 x 1920 design space."""
import math

COLORS = {"gold": "45CBFF", "ivory": "DCF5FF", "coral": "6662FF",
          "mint": "CBF37C", "rose": "C58EFA"}


def graphics(layer, emit):
    """Emit only closed drawing primitives; no user ASS overrides."""
    x, y = round(layer.x*1080), round(layer.y*1920)
    ms = round((layer.end-layer.start)*1000)
    intro = min(ms//2, 200)
    tint = COLORS[layer.color]
    base = rf"\an5\1c&H{tint}&\3c&H241228&\frz{layer.tilt}\shad0"
    pos = rf"\pos({x},{y})"
    scale = rf"\fscx45\fscy45\t(0,{intro},\fscx108\fscy108)\t({intro},{intro*2},\fscx100\fscy100)"
    fade = rf"\fad({min(65, ms//4)},{min(100, ms//4)})"

    def shape(points, tags, color=tint):
        path = "m " + " l ".join(f"{a} {b}" for a, b in points)
        emit(layer.start, layer.end, base + rf"\1c&H{color}&\p1" + tags, path)

    def box(w, h, tags, color=tint):
        shape([(0, 0), (w, 0), (w, h), (0, h)], tags, color)

    if layer.kind in ("tag", "pop"):
        caption = layer.text
        badge = layer.kind == "tag"
        size = min(round(layer.size*(74 if badge else 164)), int(1180/len(caption)))
        face = rf"\fnSegoe UI\b1\fs{size}"
        style = (r"\bord10\3c&H211532&\shad6" if not badge else
                 rf"\bord0\1c&H211532&\3c&H{tint}&\4c&H{tint}&")
        if badge:
            width = min(1000, round(size*(.83*len(caption)+1)))
            box(width, round(size*1.32), pos + scale + fade + r"\bord5")
        emit(layer.start, layer.end, base + pos + face + style + scale + fade, caption)
    elif layer.kind == "pointer":
        s = round(46*layer.size)
        shape([(0, 0), (2*s, 0), (s, s)], pos + scale + fade + r"\bord6")
    elif layer.kind == "meter":
        w, h = round(540*layer.size), round(42*layer.size)
        box(w+20, h+20, pos + r"\bord3", "291732")
        box(w, h, rf"\an4\pos({x-w//2},{y})\fscx1\t(0,{ms},\fscx100)")
    elif layer.kind == "wipe":
        box(620, 3000, rf"\move(-950,960,2030,960,0,{ms})\bord28\frz12")
    else:
        for i in range(18):
            # Screen Y points down; positive ASS rotation is counterclockwise.
            rotation = layer.tilt - 20*i
            angle = math.radians(-rotation)
            r = (280+54*(i % 4))*layer.size
            tx, ty = x+round(r*math.cos(angle)), y+round(r*math.sin(angle))
            s = round((12+i%4)*layer.size)
            tags = (rf"\move({x},{y},{tx},{ty},0,{ms})\frz{rotation}"
                    rf"\t(0,{ms},\fscx10\fscy10)\fad(0,{ms//2})\bord2")
            shape([(0, s), (4*s, 0), (6*s, s), (4*s, 2*s)], tags,
                  tint if i%3 else COLORS["ivory"])


def camera_filter(scene, w, h, still):
    """Anchor the crop in the uncropped input, then animate zoom in portrait space."""
    cam = scene.camera
    count = scene.frames


    def tween(first, last, variable):
        if last is None or last == first:
            return str(first)
        return f"({first}+({last-first})*(1-cos(PI*{variable}/{count-1}))/2)"

    z = tween(cam.zoom, cam.to_zoom, "on")
    x = tween(cam.x, cam.to_x, "on")
    y = tween(cam.y, cam.to_y, "on")
    # Use the input frame counter in crop, output counter in zoompan.
    left, top = tween(cam.x, cam.to_x, "n"), tween(cam.y, cam.to_y, "n")
    loop = f"loop=loop={count-1}:size=1:start=0," if still else ""
    fit = (f"scale={w*3}:{h*2}:force_original_aspect_ratio=decrease,"
           f"format=yuv444p,{loop}")
    return (fit + f"crop=w='min(iw,ih*9/16)':h='min(ih,iw*16/9)':"
            f"x='(iw-ow)*{left}':y='(ih-oh)*{top}',"
            f"zoompan=z='{z}*(1+{cam.shake}*0.07)':"
            f"x='(iw-iw/zoom)*{x}+iw*{cam.shake}*0.02*sin(on*2.1)':"
            f"y='(ih-ih/zoom)*{y}+ih*{cam.shake}*0.02*cos(on*1.7)':"
            f"d=1:fps=30:s={w}x{h}")
