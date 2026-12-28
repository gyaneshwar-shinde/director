"""Subject isolation and stabilisation.

matte():      Apple Vision person segmentation -> work/<K>.matte.mp4 (white = person) and a cut-out of the
              speaker with real transparency, work/<K>.fg.webm. Any layer marked "behindSubject": true is then
              composited between the original picture and that cut-out: text behind the speaker, a new
              background, a colour wash on the room only.
stabilize():  two-pass vid.stab on a source; the stabilised file replaces the mezzanine (original is kept).
"""
from __future__ import annotations

import platform
import shutil
from pathlib import Path

from .common import CACHE, HOME, die, ff, info, media_info, read_json, run, write_json

TOOL_SRC = HOME / "tools" / "personmatte.swift"
TOOL_BIN = CACHE / "bin" / "personmatte"


def _tool() -> Path:
    if platform.system() != "Darwin":
        die("person matte uses Apple's Vision framework and needs macOS. On other systems install a matting model "
            "(e.g. Robust Video Matting) and write work/<K>.matte.mp4 yourself; the rest of the pipeline is the same.")
    if TOOL_BIN.exists() and TOOL_BIN.stat().st_mtime >= TOOL_SRC.stat().st_mtime:
        return TOOL_BIN
    swiftc = shutil.which("swiftc") or die("swiftc not found: install the Xcode command line tools (xcode-select --install)")
    TOOL_BIN.parent.mkdir(parents=True, exist_ok=True)
    info("[matte] compiling the Vision matte tool (first run only)")
    p = run([swiftc, "-O", str(TOOL_SRC), "-o", str(TOOL_BIN)], check=False)
    if p.returncode != 0 or not TOOL_BIN.exists():
        die("could not compile tools/personmatte.swift\n" + (p.stderr or "")[-1500:])
    return TOOL_BIN


def matte(project: Path, src: str = "A", rng: str | None = None, quality: str = "balanced") -> Path:
    pj = read_json(project / "project.json")
    s = pj["sources"].get(src) or die(f"unknown source {src}")
    mezz = project / s["mezz"]
    start, end = 0.0, float(s["duration"])
    if rng:
        a, b = rng.split("-")
        start, end = max(float(a), 0.0), min(float(b), end)
    mpath = project / "work" / f"{src}.matte.mp4"
    fg = project / "work" / f"{src}.fg.webm"
    tool = _tool()
    p = run([str(tool), str(mezz), str(mpath), quality] + ([f"{start:.3f}", f"{end:.3f}"] if rng else []), check=False)
    if p.returncode != 0 or not mpath.exists():
        die("matte failed\n" + (p.stderr or "")[-1200:])
    frames = int((p.stdout or "0").strip().splitlines()[-1] or 0)
    info(f"[matte] {frames} frames segmented ({quality})")
    # Speaker cut-out with alpha. The matte is limited-range video, so stretch it to full range first,
    # then tighten the edge slightly so no halo of the old background survives.
    w, h = s["width"], s["height"]
    ff((["-ss", f"{start:.3f}", "-t", f"{end - start:.3f}"] if rng else []) + ["-i", mezz, "-i", mpath, "-filter_complex",
        f"[1:v]scale={w}:{h},format=gray,lut=y='clip((val-16)*255/219\\,0\\,255)',lut=y='clip((val-40)*255/175\\,0\\,255)',gblur=sigma=0.8[m];"
        f"[0:v]format=yuv420p[v];[v][m]alphamerge,format=yuva420p[o]",
        "-map", "[o]", "-an", "-c:v", "libvpx-vp9", "-pix_fmt", "yuva420p", "-deadline", "realtime", "-cpu-used", "6", "-row-mt", "1",
        "-b:v", "0", "-crf", "24", "-auto-alt-ref", "0", "-r", str(s["fps"]), fg])
    s["matte"] = f"work/{src}.matte.mp4"
    s["fg"] = {"path": f"work/{src}.fg.webm", "start": round(start, 3), "end": round(end, 3)}
    write_json(project / "project.json", pj)
    info(f"[matte] wrote {fg.name} ({fg.stat().st_size / 1e6:.0f} MB). Mark layers with \"behindSubject\": true to place them behind the speaker.")
    return fg


def stabilize(project: Path, src: str = "A", smoothing: int = 12) -> Path:
    pj = read_json(project / "project.json")
    s = pj["sources"].get(src) or die(f"unknown source {src}")
    mezz = project / s["mezz"]
    orig = project / "work" / f"{src}.unstabilized.mp4"
    trf = project / "work" / f"{src}.trf"
    out = project / "work" / f"{src}.stab.mp4"
    base = orig if orig.exists() else mezz
    ff(["-i", base, "-vf", f"vidstabdetect=shakiness=6:accuracy=12:result='{trf}'", "-an", "-f", "null", "-"])
    ff(["-i", base, "-vf", f"vidstabtransform=input='{trf}':smoothing={int(smoothing)}:zoom=0:optzoom=1:interpol=bicubic,unsharp=5:5:0.6:3:3:0.3",
        "-c:v", "libx264", "-preset", "medium", "-crf", "15", "-pix_fmt", "yuv420p", "-r", str(s["fps"]), "-an", out])
    if not orig.exists():
        mezz.rename(orig)
    out.rename(mezz)
    trf.unlink(missing_ok=True)
    mi = media_info(mezz)
    s["stabilized"] = {"smoothing": int(smoothing), "original": f"work/{src}.unstabilized.mp4"}
    write_json(project / "project.json", pj)
    info(f"[stabilize] {src}: stabilised mezzanine written ({mi['duration']:.1f}s); original kept as {orig.name}. Re-run `director faces` so reframing follows the new picture.")
    return mezz
