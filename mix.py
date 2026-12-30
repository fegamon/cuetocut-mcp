"""Compile local audio events. All user parameters are bounded numbers or asset IDs."""
from engine import inputs


def soundtrack(doc, info, cmd, graph, bed):
    tl = doc.timeline
    total = info["seconds"]
    first = len(tl.scenes) + int(tl.soundtrack is not None)
    buses = []
    gain = [f"volume={tl.volume}", "aresample=48000", "aformat=channel_layouts=stereo"]
    for index, cue in enumerate(tl.sounds):
        remaining = info["media"][cue.asset]["seconds"] - cue.trim
        length = min(remaining/cue.rate, cue.length, total-cue.at)
        if cue.trim:
            cmd.extend(["-ss", str(cue.trim)])
        cmd.extend(inputs(doc.assets[cue.asset]))
        left, right = min(1, 1-cue.pan), min(1, 1+cue.pan)
        filters = [f"atrim=duration={length*cue.rate}", "asetpts=PTS-STARTPTS",
                   "aresample=48000", "aformat=channel_layouts=stereo"]
        if cue.reverse:
            filters.append("areverse")
        if cue.rate != 1:
            filters.extend([f"asetrate={round(48000*cue.rate)}", "aresample=48000"])
        filters.extend([f"volume={cue.gain}", f"pan=stereo|c0={left}*c0|c1={right}*c1",
                        f"afade=t=out:st={max(0,length-.015)}:d=0.015",
                        f"adelay={round(cue.at*48000)}S:all=1"])
        buses.append(f"[cue{index}]")
        graph.append(f"[{first+index}:a:0]" + ",".join(filters) + buses[-1])
        if cue.duck != 1:
            gain.append(f"volume={cue.duck}:enable='between(t,{cue.at},{cue.at+length})'")
    graph.append(f"[{bed}]" + ",".join(gain) + "[program]")
    master = "[program]"
    if buses:
        master += "".join(buses) + f"amix=inputs={len(buses)+1}:duration=first:normalize=0,"
    if buses or (tl.soundtrack and tl.clip_mix):
        master += "alimiter=limit=0.80:level=0:latency=1,"
    graph.append(master + f"afade=t=in:d=0.2,afade=t=out:st={total-.55}:d=0.55[sound]")
