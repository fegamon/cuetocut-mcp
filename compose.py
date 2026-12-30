"""Compile a validated timeline to a fixed FFmpeg graph and a UTF-8 ASS track."""
import textwrap

from motion import graphics, camera_filter
from mix import soundtrack

from engine import FPS, FFMPEG, inputs

HEADER = """[Script Info]
ScriptType: v4.00+
PlayResX: 1080
PlayResY: 1920
ScaledBorderAndShadow: yes
WrapStyle: 2
YCbCr Matrix: TV.709
[V4+ Styles]
Format: Name,Fontname,Fontsize,PrimaryColour,SecondaryColour,OutlineColour,BackColour,Bold,Italic,Underline,StrikeOut,ScaleX,ScaleY,Spacing,Angle,BorderStyle,Outline,Shadow,Alignment,MarginL,MarginR,MarginV,Encoding
Style: Base,Segoe UI,64,&H00FAFAFA,&H00FFFFFF,&H600E0906,&H880E0906,0,0,0,0,100,100,0,0,1,0,2,5,60,60,0,1
[Events]
Format: Layer,Start,End,Style,Name,MarginL,MarginR,MarginV,Effect,Text
"""


def timestamp(t):
    minutes, cs = divmod(round(t * 100), 6000)
    return f"0:{minutes:02}:{cs//100:02}.{cs%100:02}"


def lines(text, width):
    return r"\N".join(textwrap.wrap(text, width=width))


def subtitles(timeline):
    events = [HEADER]

    def event(t, end, style, text):
        events.append(f"Dialogue: 0,{timestamp(t)},{timestamp(end)},Base,,0,0,0,,"
                      + "{" + style + "}" + text + "\n")

    serif = timeline.template == "editorial"
    font = r"\fnGeorgia" if serif else r"\fnSegoe UI\b1"
    accent = r"\1c&H95D7FF&" if serif else r"\1c&H62FFCA&"
    for i, (start, scene) in enumerate(timeline.placements()):
        t = start / FPS + (0.42 if i else 0.08)
        end = (start + scene.frames) / FPS - (0.38 if i < len(timeline.scenes)-1 else .06)
        if scene.label:
            event(t, end, r"\pos(540,944)\fad(280,220)\fs38\b1\fsp5" + accent,
                  scene.label.upper())
        if scene.title:
            size = 124 if len(scene.title) <= 12 else 87 if len(scene.title) <= 32 else 62
            body = lines(scene.title, {124: 12, 87: 16, 62: 21}[size])
            move = {"rise": r"\move(540,1028,540,992,0,460)",
                    "fade": r"\pos(540,992)",
                    "scale": r"\pos(540,992)\fscx86\fscy86\t(0,440,0.6,\fscx100\fscy100)"}
            event(t + .09, end, font + rf"\an8\fs{size}\fad(350,240)" + move[scene.animation], body)
    for c in timeline.captions:
        event(c.start, c.end, r"\pos(540,1430)\fs54\b1\bord4\shad0\fad(80,90)",
              lines(c.text, 26))
    for layer in timeline.layers:
        graphics(layer, event)
    return "".join(events)


EFFECTS = {"clean": "null", "warm": "eq=contrast=1.04:saturation=1.09:gamma_b=0.91",
           "mono": "hue=s=0", "blur": "gblur=sigma=12"}


def build(doc, info, profile):
    timeline = doc.timeline
    w, h = (360, 640) if profile == "preview" else (1080, 1920)
    cmd = [FFMPEG, "-nostdin", "-n", "-v", "error", "-filter_complex_threads", "4",
           "-progress", "progress.txt", "-nostats"]
    graph = []
    total = info["seconds"]
    music = timeline.soundtrack
    transition = None
    for i, (start, scene) in enumerate(timeline.placements()):
        name = doc.assets[scene.asset]
        meta = info["media"][scene.asset]
        if scene.trim:
            cmd.extend(["-ss", str(scene.trim)])
        cmd.extend(inputs(name))
        length = scene.frames / FPS
        # Crop before resizing so unusual aspect ratios cannot create giant intermediates.
        crop = "crop=w='min(iw,ih*9/16)':h='min(ih,iw*16/9)'"
        still = meta["kind"] == "image"
        retime = "" if still or scene.speed == 1 else f"setpts=(PTS-STARTPTS)/{scene.speed},"
        if scene.camera:
            picture = ("" if still else retime + "fps=30,") + camera_filter(scene, w, h, still)
            picture += ",tpad=stop_mode=clone:stop_duration=0.1"
        elif still:
            u = f"on/{scene.frames-1}"
            z, x = {"still": ("1", "0"), "zoom": (f"1+0.12*{u}", "(iw-iw/zoom)/2"),
                    "pan": ("1.16", f"(iw-iw/zoom)*{u}")}[scene.motion]
            k = 1 if scene.motion == "still" else 3
            picture = (f"{crop},scale={w*k}:{h*k}:flags=lanczos,format=yuv444p,"
                       f"zoompan=z='{z}':x='{x}':y='(ih-ih/zoom)/2':"
                       f"d={scene.frames}:fps=30:s={w}x{h}")
        else:
            picture = (f"{retime}fps=30,{crop},scale={w}:{h}:flags=lanczos,"
                       f"tpad=stop_mode=clone:stop_duration=0.1")
        graph.append(f"[{i}:v:0]{picture},trim=end_frame={scene.frames},setsar=1,"
                     f"format=yuv444p,{EFFECTS[scene.effect]},settb=1/30,setpts=N[v{i}]")
        if not music or timeline.clip_mix:
            tempo = f"atempo={scene.speed}," if scene.speed != 1 else ""
            audio = (f"[{i}:a:0]aresample=48000:async=1:first_pts=0,{tempo}apad"
                     if meta["audio"] else "anullsrc=r=48000:cl=stereo")
            graph.append(f"{audio},atrim=duration={length},asetpts=PTS-STARTPTS,"
                         f"aformat=sample_fmts=fltp:channel_layouts=stereo[a{i}]")
        if i:
            cut = transition == "cut"
            join = ("concat=n=2:v=1:a=0,fps=30,settb=1/30,setpts=N" if cut else
                    f"xfade=transition={transition}:duration=0.5:offset={start/FPS}")
            graph.append(f"[{v}][v{i}]{join}[join{i}]")
            if not music or timeline.clip_mix:
                mix = "concat=n=2:v=0:a=1" if cut else "acrossfade=d=0.5"
                graph.append(f"[{a}][a{i}]{mix}[mix{i}]")
        v, a = (f"join{i}", f"mix{i}") if i else ("v0", "a0")
        transition = scene.transition
    if music:
        cmd.extend(inputs(doc.assets[music]))
        graph.append(f"[{i+1}:a:0]aresample=48000,apad,atrim=duration={total},asetpts=PTS-STARTPTS[bed]")
        if timeline.clip_mix:
            graph.append(f"[{a}]volume={timeline.clip_mix}[voice]")
            graph.append("[bed][voice]amix=inputs=2:duration=first:normalize=0[blend]")
            a = "blend"
        else:
            a = "bed"
    soundtrack(doc, info, cmd, graph, a)
    graph.append(f"[{v}]ass=type.ass,format=yuv420p[out]")
    cmd.extend(["-/filter_complex", "graph.txt", "-map", "[out]", "-map", "[sound]",
                "-t", str(total), "-c:v", "libx264", "-threads", "4", "-preset",
                "veryfast" if w == 360 else "medium", "-crf", "23" if w == 360 else "17",
                "-r", "30", "-c:a", "aac", "-ar", "48000", "-ac", "2", "-b:a", "192k",
                "-movflags", "+faststart", "partial.mp4"])
    return cmd, ";".join(graph)
