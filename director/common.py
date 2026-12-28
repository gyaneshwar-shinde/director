"""Shared helpers: paths, ffmpeg resolution, subprocess, JSON I/O, project layout."""
from __future__ import annotations

import json
import os
import shutil
import subprocess
import sys
import time
from pathlib import Path

HOME = Path(__file__).resolve().parent.parent          # DIRECTOR_HOME
ENGINE = HOME / "engine"
REGISTRY = HOME / "registry"
PROFILE_DIR = HOME / "profile"
CACHE = HOME / "cache"
PROJECTS = HOME / "projects"

# Keep model downloads inside the repo so they are visible and removable.
os.environ.setdefault("HF_HOME", str(CACHE / "models" / "hf"))

PROJECT_DIRS = [
    "raw", "work", "reference", "research", "assets/broll", "assets/images",
    "assets/music", "assets/sfx", "assets/generated", "plan", "custom",
    "renders", "qa", "deliverables",
]


def die(msg: str, code: int = 1):
    print(f"ERROR: {msg}", file=sys.stderr)
    sys.exit(code)


def info(msg: str):
    print(msg, file=sys.stderr, flush=True)


def _find_bin(name: str) -> str | None:
    for cand in (f"/opt/homebrew/opt/ffmpeg-full/bin/{name}", f"/usr/local/opt/ffmpeg-full/bin/{name}"):
        if os.path.exists(cand):
            return cand
    return shutil.which(name)


def ffmpeg() -> str:
    p = _find_bin("ffmpeg")
    if not p:
        die("ffmpeg not found. Install with: brew install ffmpeg-full")
    return p


def ffprobe() -> str:
    p = _find_bin("ffprobe")
    if not p:
        die("ffprobe not found. Install with: brew install ffmpeg-full")
    return p


def run(cmd: list[str], check: bool = True, capture: bool = True, quiet: bool = True, **kw) -> subprocess.CompletedProcess:
    """Run a command. Raises with stderr tail on failure."""
    cmd = [str(c) for c in cmd]
    if not quiet:
        info("$ " + " ".join(cmd))
    p = subprocess.run(cmd, capture_output=capture, text=True, **kw)
    if check and p.returncode != 0:
        tail = (p.stderr or "")[-3000:]
        raise RuntimeError(f"Command failed ({p.returncode}): {' '.join(cmd[:6])} ...\n{tail}")
    return p


def ff(args: list[str], **kw) -> subprocess.CompletedProcess:
    return run([ffmpeg(), "-hide_banner", "-y", "-nostdin", *args], **kw)


def probe(path: str | Path) -> dict:
    p = run([ffprobe(), "-v", "error", "-print_format", "json", "-show_format", "-show_streams", str(path)])
    return json.loads(p.stdout)


def media_info(path: str | Path) -> dict:
    """Compact, normalised description of a media file."""
    d = probe(path)
    out: dict = {"path": str(path), "duration": float(d["format"].get("duration", 0) or 0),
                 "size_bytes": int(d["format"].get("size", 0) or 0),
                 "bit_rate": int(d["format"].get("bit_rate", 0) or 0), "has_video": False, "has_audio": False}
    for s in d["streams"]:
        if s["codec_type"] == "video" and not out["has_video"] and s.get("disposition", {}).get("attached_pic", 0) == 0:
            num, den = (s.get("avg_frame_rate") or "0/1").split("/")
            fps = float(num) / float(den) if float(den) else 0.0
            rnum, rden = (s.get("r_frame_rate") or "0/1").split("/")
            rfps = float(rnum) / float(rden) if float(rden) else 0.0
            rot = 0
            for sd in s.get("side_data_list", []) or []:
                if "rotation" in sd:
                    rot = int(sd["rotation"])
            w, h = int(s["width"]), int(s["height"])
            if abs(rot) in (90, 270):
                w, h = h, w
            out.update(has_video=True, width=w, height=h, fps=round(fps, 4), r_fps=round(rfps, 4),
                       vcodec=s.get("codec_name"), pix_fmt=s.get("pix_fmt"), rotation=rot,
                       color_transfer=s.get("color_transfer"), color_primaries=s.get("color_primaries"),
                       color_space=s.get("color_space"), nb_frames=int(s.get("nb_frames", 0) or 0),
                       vfr=abs(fps - rfps) > 0.05,
                       hdr=s.get("color_transfer") in ("arib-std-b67", "smpte2084"))
        elif s["codec_type"] == "audio" and not out["has_audio"]:
            out.update(has_audio=True, acodec=s.get("codec_name"), sample_rate=int(s.get("sample_rate", 0) or 0),
                       channels=int(s.get("channels", 0) or 0))
    return out


def read_json(path: str | Path, default=None):
    path = Path(path)
    if not path.exists():
        if default is not None:
            return default
        die(f"missing file: {path}")
    return json.loads(path.read_text())


def write_json(path: str | Path, data, indent: int = 2):
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_suffix(path.suffix + ".tmp")
    tmp.write_text(json.dumps(data, indent=indent, ensure_ascii=False))
    tmp.replace(path)


def project_path(arg: str | None) -> Path:
    """Resolve a project argument: a path, a slug under projects/, or cwd."""
    if arg:
        p = Path(arg).expanduser()
        if not p.exists() and (PROJECTS / arg).exists():
            p = PROJECTS / arg
    else:
        p = Path.cwd()
    p = p.resolve()
    if not (p / "project.json").exists():
        die(f"not a DIRECTOR project (no project.json): {p}. Create one with: director init <slug>")
    return p


def rel(project: Path, path: str | Path) -> str:
    """Project-relative POSIX path (what plans and Remotion's staticFile use)."""
    return Path(path).resolve().relative_to(project.resolve()).as_posix()


def now_iso() -> str:
    return time.strftime("%Y-%m-%dT%H:%M:%S%z")


def load_env():
    """Load KEY=VALUE pairs from DIRECTOR_HOME/.env (API keys for optional providers)."""
    envf = HOME / ".env"
    if envf.exists():
        for line in envf.read_text().splitlines():
            line = line.strip()
            if line and not line.startswith("#") and "=" in line:
                k, v = line.split("=", 1)
                os.environ.setdefault(k.strip(), v.strip().strip('"').strip("'"))


def platforms() -> dict:
    return read_json(REGISTRY / "platforms.json")


def fmt_time(t: float) -> str:
    m, s = divmod(max(t, 0.0), 60)
    return f"{int(m):02d}:{s:05.2f}"
