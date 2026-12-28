"""Face tracking for smart reframing and face-aware zooms (OpenCV YuNet). Output: a smoothed track of the
main speaker's face centre per source, in normalised source coordinates."""
from __future__ import annotations

import subprocess
from pathlib import Path

import numpy as np

from .common import CACHE, die, ffmpeg, info, read_json, write_json


def _model() -> str:
    cands = sorted((CACHE / "models").rglob("face_detection_yunet*.onnx"))
    cands = [c for c in cands if "int8" not in c.name]
    if not cands:
        die("YuNet model missing. Run: director setup")
    return str(cands[-1])


def detect(video: Path, sample_fps: float = 5.0, width: int = 640) -> tuple[list[dict], tuple[int, int]]:
    import cv2
    from .common import media_info
    mi = media_info(video)
    h = int(round(mi["height"] * width / mi["width"] / 2) * 2)
    det = cv2.FaceDetectorYN.create(_model(), "", (width, h), 0.6, 0.3, 50)
    proc = subprocess.Popen([ffmpeg(), "-v", "error", "-nostdin", "-i", str(video), "-vf", f"fps={sample_fps},scale={width}:{h}",
                             "-f", "rawvideo", "-pix_fmt", "bgr24", "-"], stdout=subprocess.PIPE)
    samples, i, size = [], 0, width * h * 3
    while True:
        buf = proc.stdout.read(size)
        if len(buf) < size:
            break
        frame = np.frombuffer(buf, dtype=np.uint8).reshape(h, width, 3)
        _, faces = det.detect(frame)
        fl = []
        if faces is not None:
            for f in faces:
                x, y, w, hh, score = float(f[0]), float(f[1]), float(f[2]), float(f[3]), float(f[14])
                fl.append({"cx": (x + w / 2) / width, "cy": (y + hh / 2) / h, "w": w / width, "h": hh / h, "score": round(score, 3)})
        samples.append({"t": round(i / sample_fps, 3), "faces": fl})
        i += 1
    proc.wait()
    return samples, (mi["width"], mi["height"])


def _smooth(v: np.ndarray, k: int) -> np.ndarray:
    if len(v) < 3 or k < 2:
        return v
    k = min(k, len(v) // 2 * 2 + 1)
    pad = k // 2
    vp = np.pad(v, (pad, pad), mode="edge")
    win = np.hanning(k + 2)[1:-1]
    return np.convolve(vp, win / win.sum(), mode="valid")


def track(samples: list[dict], sample_fps: float, smooth_sec: float = 1.2) -> tuple[list[list[float]], dict]:
    """Follow the dominant face (largest, most persistent), fill gaps, smooth out detector jitter."""
    ts, cx, cy, hh = [], [], [], []
    prev = None
    found = 0
    for s in samples:
        best, bs = None, -1.0
        for f in s["faces"]:
            sc = f["w"] * f["h"] * f["score"]
            if prev is not None:
                d = ((f["cx"] - prev[0]) ** 2 + (f["cy"] - prev[1]) ** 2) ** 0.5
                sc *= 1.0 / (1.0 + 6.0 * d)      # prefer continuity over a new, slightly larger face
            if sc > bs:
                best, bs = f, sc
        ts.append(s["t"])
        if best:
            cx.append(best["cx"]); cy.append(best["cy"]); hh.append(best["h"])
            prev = (best["cx"], best["cy"])
            found += 1
        else:
            cx.append(np.nan); cy.append(np.nan); hh.append(np.nan)
    stats = {"samples": len(samples), "with_face": found, "coverage": round(found / max(len(samples), 1), 3)}
    if found == 0:
        return [], stats
    arr = []
    t = np.array(ts)
    for v in (cx, cy, hh):
        v = np.array(v, dtype=float)
        ok = ~np.isnan(v)
        v = np.interp(t, t[ok], v[ok])
        arr.append(_smooth(v, int(smooth_sec * sample_fps) | 1))
    tr = [[round(float(ts[i]), 3), round(float(arr[0][i]), 4), round(float(arr[1][i]), 4), round(float(arr[2][i]), 4)] for i in range(len(ts))]
    stats.update(face_height_avg=round(float(np.mean(arr[2])), 3), cx_avg=round(float(np.mean(arr[0])), 3),
                 cy_avg=round(float(np.mean(arr[1])), 3), cx_range=round(float(np.ptp(arr[0])), 3))
    return tr, stats


def run_faces(project: Path, sample_fps: float = 5.0, force: bool = False) -> dict:
    pj = read_json(project / "project.json")
    out = read_json(project / "work" / "faces.json", default={})
    for key, s in pj["sources"].items():
        if not s.get("mezz") or (key in out and not force):
            continue
        info(f"[faces] tracking {key} at {sample_fps} fps")
        samples, _ = detect(project / s["mezz"], sample_fps)
        tr, stats = track(samples, sample_fps)
        out[key] = {"sample_fps": sample_fps, "track": tr, "stats": stats}
        info(f"[faces] {key}: {stats}")
    write_json(project / "work" / "faces.json", out, indent=None)
    return out
