"""Project creation and footage ingest (probe, normalise to an edit-friendly mezzanine, extract audio)."""
from __future__ import annotations

import os
import re
import shutil
from pathlib import Path

from .common import (PROJECT_DIRS, PROJECTS, die, ff, info, media_info, now_iso, platforms,
                     read_json, write_json)

VIDEO_EXT = {".mp4", ".mov", ".m4v", ".mkv", ".webm", ".avi", ".mts", ".mxf"}
AUDIO_EXT = {".wav", ".mp3", ".m4a", ".aac", ".flac", ".ogg"}


def slugify(s: str) -> str:
    return re.sub(r"[^a-z0-9]+", "-", s.lower()).strip("-")[:60] or "project"


def init(slug: str, footage: list[str], platform: str, duration: float | None, language: str | None,
         title: str | None, copy: bool = False, brief: str | None = None) -> Path:
    plats = platforms()
    if platform not in plats:
        die(f"unknown platform '{platform}'. Options: {', '.join(k for k in plats if not k.startswith('_'))}")
    p = PROJECTS / slugify(slug)
    if (p / "project.json").exists():
        die(f"project already exists: {p}")
    for d in PROJECT_DIRS:
        (p / d).mkdir(parents=True, exist_ok=True)
    sources = {}
    for i, f in enumerate(footage):
        src = Path(f).expanduser().resolve()
        if not src.exists():
            die(f"footage not found: {src}")
        key = chr(ord("A") + i)
        dst = p / "raw" / f"{key}{src.suffix.lower()}"
        if copy:
            shutil.copy2(src, dst)
        else:
            os.symlink(src, dst)   # raw footage is never modified; a link saves disk
        sources[key] = {"raw": f"raw/{dst.name}", "original": str(src)}
    write_json(p / "project.json", {
        "slug": p.name, "title": title or slug, "created": now_iso(), "platform": platform,
        "target_duration": duration, "language": language, "brief": brief or "",
        "sources": sources, "version": 0,
    })
    info(f"created project {p}")
    return p


def _cropdetect(raw: Path, mi: dict) -> tuple[int, int, int, int] | None:
    """Find baked-in bars (pillarbox / letterbox), including dark-grey ones, so they are removed before
    reframing. A candidate is accepted only if the removed strips are flat (uniform), which keeps genuinely
    dark picture areas from being cropped."""
    import re
    from .common import ffmpeg, run
    step = max(mi["duration"] / 12, 0.5)
    W, H = mi["width"], mi["height"]
    for limit in (24, 40, 60):
        p = run([ffmpeg(), "-hide_banner", "-nostdin", "-i", str(raw), "-vf", f"fps=1/{step:.3f},cropdetect=limit={limit}:round=2:reset=0",
                 "-an", "-f", "null", "-"], check=False)
        m = re.findall(r"crop=(\d+):(\d+):(\d+):(\d+)", p.stderr)
        if not m:
            continue
        w, h, x, y = (int(v) for v in m[-1])
        if not ((w < W * 0.97 or h < H * 0.97) and w * h > W * H * 0.3):
            continue
        strips = []
        if x > 8: strips.append(f"crop={x - 4}:{H}:0:0")
        if W - x - w > 8: strips.append(f"crop={W - x - w - 4}:{H}:{x + w + 4}:0")
        if y > 8: strips.append(f"crop={W}:{y - 4}:0:0")
        if H - y - h > 8: strips.append(f"crop={W}:{H - y - h - 4}:0:{y + h + 4}")
        flat = bool(strips)
        for st in strips:
            q = run([ffmpeg(), "-hide_banner", "-nostdin", "-i", str(raw), "-vf", f"fps=1/{step * 3:.3f},{st},signalstats,metadata=print:file=-",
                     "-an", "-f", "null", "-"], check=False)
            lo = [float(v) for v in re.findall(r"signalstats\.YLOW=([\d.]+)", q.stdout)]
            hi = [float(v) for v in re.findall(r"signalstats\.YHIGH=([\d.]+)", q.stdout)]
            if not lo or max(h_ - l_ for h_, l_ in zip(hi, lo)) > 8 or max(hi) - min(lo) > 12:
                flat = False
        if flat:
            return w, h, x, y
    return None


def _mezz_filter(mi: dict, max_short: int, crop=None) -> str:
    chain = []
    if crop:
        chain.append("crop=%d:%d:%d:%d" % crop)
        mi = {**mi, "width": crop[0], "height": crop[1]}
    if mi.get("hdr"):
        # HLG / PQ phone footage -> SDR BT.709 so grades, graphics and exports behave predictably
        chain += ["zscale=t=linear:npl=100", "format=gbrpf32le", "zscale=p=bt709",
                  "tonemap=tonemap=hable:desat=0", "zscale=t=bt709:m=bt709:r=tv"]
    short = min(mi["width"], mi["height"])
    if short > max_short:
        if mi["width"] < mi["height"]:
            chain.append(f"scale={max_short}:-2:flags=lanczos")
        else:
            chain.append(f"scale=-2:{max_short}:flags=lanczos")
    chain.append("format=yuv420p")
    return ",".join(chain)


def ingest(project: Path, max_short: int = 2160, force: bool = False) -> dict:
    pj = read_json(project / "project.json")
    for key, src in pj["sources"].items():
        raw = project / src["raw"]
        mi = media_info(raw)
        src["info"] = {k: v for k, v in mi.items() if k != "path"}
        if not mi.get("has_audio"):
            info(f"WARNING: source {key} has no audio track")
        mezz = project / "work" / f"{key}.mp4"
        wav = project / "work" / f"{key}.wav"
        wav16 = project / "work" / f"{key}.16k.wav"
        if mi.get("has_video") and (force or not mezz.exists()):
            fps = mi["fps"] or 30
            # snap near-standard rates; force constant frame rate (phones record VFR)
            for std in (23.976, 24, 25, 29.97, 30, 50, 59.94, 60):
                if abs(fps - std) < 0.02:
                    fps = std
            crop = _cropdetect(raw, mi)
            if crop:
                src["crop"] = list(crop)
            info(f"[ingest] {key}: {mi['width']}x{mi['height']} {mi['fps']}fps {mi.get('vcodec')} "
                 f"{'HDR ' if mi.get('hdr') else ''}{'VFR ' if mi.get('vfr') else ''}"
                 f"{'black bars -> crop %dx%d ' % crop[:2] if crop else ''}-> mezzanine")
            ff(["-i", raw, "-map", "0:v:0", "-vf", _mezz_filter(mi, max_short, crop), "-r", f"{fps}",
                "-fps_mode", "cfr", "-c:v", "libx264", "-preset", "veryfast", "-crf", "15", "-g", "12",
                "-bf", "0", "-colorspace", "bt709", "-color_primaries", "bt709", "-color_trc", "bt709",
                "-an", "-movflags", "+faststart", mezz])
        if mi.get("has_audio") and (force or not wav.exists()):
            ff(["-i", raw, "-map", "0:a:0", "-vn", "-ac", "2", "-ar", "48000", "-c:a", "pcm_s16le", wav])
            ff(["-i", raw, "-map", "0:a:0", "-vn", "-ac", "1", "-ar", "16000", "-c:a", "pcm_s16le", wav16])
        if mezz.exists():
            m2 = media_info(mezz)
            src["mezz"] = f"work/{key}.mp4"
            src["width"], src["height"], src["fps"], src["duration"] = m2["width"], m2["height"], m2["fps"], m2["duration"]
        elif mi.get("has_audio"):
            src["duration"] = mi["duration"]
        if wav.exists():
            src["wav"] = f"work/{key}.wav"
            src["wav16"] = f"work/{key}.16k.wav"
    write_json(project / "project.json", pj)
    return pj
