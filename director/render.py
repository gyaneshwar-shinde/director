"""Rendering. Primary engine: Remotion (full compositing). Fallback engine: 'lite' (ffmpeg only: cuts,
reframe, burned-in ASS captions, mastered audio) so a finished video never depends on one renderer."""
from __future__ import annotations

import shutil
import time
from pathlib import Path

from .common import CACHE, ENGINE, die, ff, info, media_info, platforms, read_json, run, write_json


def _node() -> str:
    n = shutil.which("node")
    if not n:
        die("node not found")
    return n


def _engine(args: list[str]) -> list[str]:
    if not all((ENGINE / "node_modules" / p).exists() for p in ("remotion", "lottie-web", "lucide-static")):
        die("render engine not installed or out of date. Run: director setup")
    p = run([_node(), str(ENGINE / "render.mjs"), *args], capture=True, check=False, cwd=str(ENGINE))
    for line in p.stderr.splitlines():
        if line.startswith("[render]"):
            info(line)
    if p.returncode != 0:
        raise RuntimeError("engine render failed:\n" + (p.stderr or "")[-4000:])
    return [l for l in p.stdout.splitlines() if l.strip()]


def _next_version(project: Path) -> int:
    pj = read_json(project / "project.json")
    pj["version"] = int(pj.get("version", 0)) + 1
    write_json(project / "project.json", pj)
    return pj["version"]


def _prepare(project: Path) -> dict:
    from .plan import resolve
    r = resolve(project)
    if r["errors"]:
        die("plan has errors:\n  " + "\n  ".join(r["errors"]))
    for w in r["warnings"]:
        info(f"WARNING: {w}")
    return r


def render(project: Path, engine: str = "remotion", draft: bool = False, rng: str | None = None, name: str | None = None,
           with_audio: bool = True, concurrency: int | None = None, picture_from: str | None = None) -> Path:
    r = _prepare(project)
    meta = r["meta"]
    fps = meta["fps"]
    preset = platforms()[meta["platform"]]
    out_dir = project / "renders"
    out_dir.mkdir(exist_ok=True)
    if not name:
        name = f"v{_next_version(project)}" + ("_draft" if draft else "") + ("_lite" if engine == "lite" else "")
    silent = out_dir / f"{name}.video.mp4"
    final = out_dir / f"{name}.mp4"
    t0 = time.time()

    mix = None
    if with_audio:
        from .audio import build
        mix = build(project, r)

    f0, f1 = 0, meta["durationInFrames"] - 1
    if rng:
        a, b = [float(x) for x in rng.split("-")]
        f0, f1 = max(int(a * fps), 0), min(int(b * fps), meta["durationInFrames"] - 1)

    if picture_from:
        # sound-only revision: reuse the picture of an earlier render when nothing visible has changed
        prev = out_dir / f"{picture_from}.mp4"
        old = read_json(out_dir / f"{picture_from}.resolved.json", default=None)
        if not prev.exists() or old is None:
            die(f"no earlier render named {picture_from}")
        diff = [k for k in ("meta", "theme", "grade", "spine", "layers", "captions", "cover") if old.get(k) != r.get(k)]
        if diff:
            die(f"the picture has changed since {picture_from} ({', '.join(diff)}): render normally")
        ff(["-i", prev, "-map", "0:v:0", "-c:v", "copy", "-an", silent])
        engine = f"picture from {picture_from}"
    elif engine == "lite":
        _lite(project, r, silent, f0, f1, draft)
    else:
        args = [f"--project={project}", f"--props={project / 'plan' / 'resolved.json'}", f"--out={silent}"]
        if draft:
            args += ["--scale=0.5", "--crf=23", "--preset=veryfast"]
        if rng:
            args.append(f"--frames={f0}-{f1}")
        if concurrency:
            args.append(f"--concurrency={concurrency}")
        _engine(args)

    if mix:
        a_args = ["-ss", f"{f0 / fps:.5f}", "-t", f"{(f1 - f0 + 1) / fps:.5f}"] if rng else []
        # AAC can overshoot the master's ceiling on hard transients (drums, impacts): measure the encoded file and,
        # if it does, encode again through a limiter set lower by the overshoot
        from .audio import measure
        ceiling = preset["true_peak"]
        limit = None
        for _ in range(4):
            af = ["-af", f"aresample=192000,alimiter=limit={10 ** (limit / 20):.5f}:attack=1:release=50:level=false,aresample=48000"] if limit is not None else []
            ff(["-i", silent, *a_args, "-i", mix["final"], "-map", "0:v:0", "-map", "1:a:0", "-c:v", "copy", *af, "-c:a", "aac",
                "-b:a", preset["audio_bitrate"], "-ar", "48000", "-shortest", "-movflags", "+faststart",
                "-metadata", f"title={meta['title']}", final])
            tp = measure(final).get("true_peak")
            if tp is None or tp <= ceiling + 0.4:
                break
            limit = (ceiling if limit is None else limit) - (tp - ceiling) - 0.1
            info(f"[render] encoded audio peaks at {tp} dBTP: re-encoding with a {limit:.1f} dB limiter")
        silent.unlink(missing_ok=True)
    else:
        silent.replace(final)
    write_json(out_dir / f"{name}.json", {"name": name, "engine": engine, "draft": draft, "range": rng, "seconds": round(time.time() - t0, 1),
                                           "duration": meta["duration"], "mix": mix and mix["measured"]})
    shutil.copy2(project / "plan" / "resolved.json", out_dir / f"{name}.resolved.json")
    if (project / "plan" / "storyboard.json").exists():
        shutil.copy2(project / "plan" / "storyboard.json", out_dir / f"{name}.storyboard.json")
    info(f"[render] {final.name} in {time.time() - t0:.0f}s")
    return final


def stills(project: Path, at: list[float], scale: float = 0.5) -> list[str]:
    r = _prepare(project)
    fps = r["meta"]["fps"]
    out = project / "qa" / "stills"
    out.mkdir(parents=True, exist_ok=True)
    frames = ",".join(str(int(round(t * fps))) for t in at)
    return _engine([f"--project={project}", f"--props={project / 'plan' / 'resolved.json'}", f"--out={out}", f"--stills={frames}", f"--scale={scale}"])


def cover(project: Path, name: str = "cover") -> Path:
    r = _prepare(project)
    preset = platforms()[r["meta"]["platform"]]
    c = {**preset.get("cover", {}), **r.get("cover", {})}
    pj = read_json(project / "project.json")
    if not c.get("image") and not c.get("src"):
        first = next((s for s in r["spine"] if s["kind"] == "aroll"), None)
        if first:
            c["src"] = first["path"]
            c.setdefault("time", first["srcIn"] + 0.5)
    if c.get("src") and not c.get("image"):
        # grab the exact frame with ffmpeg: a one-frame still composition cannot seek a video reliably
        fr = project / "work" / "cover_frame.png"
        ff(["-ss", f"{float(c.get('time', 0)):.3f}", "-i", project / c["src"], "-frames:v", "1", "-update", "1", fr])
        c["image"] = "work/cover_frame.png"
    r["cover"] = c
    props = project / "plan" / "cover.resolved.json"
    write_json(props, r)
    out = project / "deliverables" / f"{name}.jpg"
    out.parent.mkdir(exist_ok=True)
    _engine([f"--project={project}", f"--props={props}", f"--out={out}", "--composition=Cover"])
    return out


def _lite(project: Path, r: dict, out: Path, f0: int, f1: int, draft: bool):
    """ffmpeg-only render: trims, static face-centred reframe, concat, burned-in captions."""
    from .captions import ass
    meta = r["meta"]
    W, H, fps = meta["width"], meta["height"], meta["fps"]
    if draft:
        W, H = W // 2 // 2 * 2, H // 2 // 2 * 2
    tmp = project / "work" / "lite"
    tmp.mkdir(parents=True, exist_ok=True)
    parts = []
    for i, s in enumerate(r["spine"]):
        seg = tmp / f"seg_{i:04d}.mp4"
        dur = s["frames"] / fps
        if s["kind"] == "gap":
            ff(["-f", "lavfi", "-i", f"color=c=black:s={W}x{H}:r={fps}:d={dur}", "-c:v", "libx264", "-preset", "veryfast", "-crf", "18", "-pix_fmt", "yuv420p", seg])
        else:
            fx = 0.5
            if s.get("focus"):
                fx = sum(p[1] for p in s["focus"]) / len(s["focus"])
            zoom = s["framing"].get("zoom", 1.0)
            sc = max(W / s["srcW"], H / s["srcH"]) * zoom
            rw, rh = int(round(s["srcW"] * sc / 2) * 2), int(round(s["srcH"] * sc / 2) * 2)
            x = int(min(max(fx * rw - W / 2, 0), rw - W))
            y = int(min(max(0.42 * rh - H * 0.4, 0), rh - H))
            vf = f"setpts=PTS/{s['speed']},scale={rw}:{rh}:flags=bicubic,crop={W}:{H}:{x}:{y},fps={fps},format=yuv420p"
            ff(["-ss", f"{s['srcIn']:.5f}", "-i", project / s["path"], "-t", f"{dur * s['speed']:.5f}", "-vf", vf, "-frames:v", str(s["frames"]),
                "-an", "-c:v", "libx264", "-preset", "veryfast", "-crf", "17", seg])
        parts.append(seg)
    lst = tmp / "concat.txt"
    lst.write_text("".join(f"file '{p}'\n" for p in parts))
    joined = tmp / "joined.mp4"
    ff(["-f", "concat", "-safe", "0", "-i", lst, "-c", "copy", joined])
    assf = tmp / "captions.ass"
    assf.write_text(ass(r if not draft else {**r, "meta": {**meta, "width": W, "height": H}}))
    fonts = ENGINE / "node_modules" / "@fontsource"
    esc = str(assf).replace(":", "\\:").replace("'", "\\'")
    vf = f"ass='{esc}'"
    trim = ["-ss", f"{f0 / fps:.5f}", "-t", f"{(f1 - f0 + 1) / fps:.5f}"] if (f0 or f1 < meta["durationInFrames"] - 1) else []
    ff([*trim, "-i", joined, "-vf", vf, "-c:v", "libx264", "-preset", "medium", "-crf", "17", "-pix_fmt", "yuv420p", "-an", out])
