"""Cut a person out of a clip, with clean edges and tracking points, for the Scene component.

  .venv/bin/python skill/styles/cutout.py IN.mp4 OUT.webm [--start 1.6 --dur 3 --slow 2 --crop 1215:2160:1870:0]

Writes OUT.mp4 (the 1080x1920, 30 fps plate), OUT.webm (the same frames with transparency) and OUT.json (outline
points for the `hud` element). Plate and cut-out share frames, so text can sit between them. macOS only (Apple Vision).
Look at the result on a red background: fence posts, bags and railings touching the body can come along.
"""
import argparse, json, subprocess, sys, tempfile
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
import cv2, numpy as np
from director.common import ff
from director.matte import _tool

W, H = 1080, 1920


def main():
    a = argparse.ArgumentParser(); a.add_argument("src"); a.add_argument("out"); a.add_argument("--start", type=float, default=0); a.add_argument("--dur", type=float)
    a.add_argument("--slow", type=float, default=1, help="2 = half speed; use only when the source fps allows it"); a.add_argument("--crop")
    o = a.parse_args(); out = Path(o.out).with_suffix(".webm"); plate = out.with_suffix(".mp4")
    vf = (f"crop={o.crop}," if o.crop else "") + f"setpts={o.slow}*PTS,fps=30,scale={W}:{H}:force_original_aspect_ratio=increase:flags=lanczos,crop={W}:{H}"
    ff(["-ss", str(o.start)] + (["-t", str(o.dur)] if o.dur else []) + ["-i", o.src, "-vf", vf, "-an", "-c:v", "libx264", "-preset", "veryfast", "-crf", "14", "-pix_fmt", "yuv420p", plate])
    with tempfile.TemporaryDirectory() as td:
        m = Path(td) / "matte.mp4"; subprocess.run([str(_tool()), str(plate), str(m), "accurate"], check=True, stdout=subprocess.DEVNULL)
        va, vm = cv2.VideoCapture(str(plate)), cv2.VideoCapture(str(m))
        raw = Path(td) / "cut.raw"; se = cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (9, 9)); pts, prev, n = [], None, 0
        enc = subprocess.Popen(["/opt/homebrew/opt/ffmpeg-full/bin/ffmpeg" if Path("/opt/homebrew/opt/ffmpeg-full/bin/ffmpeg").exists() else "ffmpeg", "-v", "error", "-y", "-f", "rawvideo", "-pix_fmt", "bgra", "-s", f"{W}x{H}", "-r", "30", "-i", "-",
                                "-c:v", "libvpx-vp9", "-pix_fmt", "yuva420p", "-deadline", "realtime", "-cpu-used", "6", "-row-mt", "1", "-b:v", "0", "-crf", "20", "-auto-alt-ref", "0", str(out)], stdin=subprocess.PIPE)
        while True:
            ok1, f = va.read(); ok2, g = vm.read()
            if not (ok1 and ok2): break
            al = np.clip((cv2.resize(g[:, :, 0], (W, H), interpolation=cv2.INTER_CUBIC).astype(np.float32) - 60) / 165, 0, 1)
            core = (cv2.erode(al, se) > .98).astype(np.float32); F = f.astype(np.float32)          # edge colour comes from inside the body, so no halo
            s = cv2.GaussianBlur(core, (0, 0), 7) + 1e-4; fill = cv2.GaussianBlur(F * core[..., None], (0, 0), 7) / s[..., None]
            w = cv2.GaussianBlur(core, (0, 0), 1.5)[..., None]; k = np.clip(s * 20, 0, 1)[..., None]
            rgb = F * w + (1 - w) * (fill * k + np.minimum(F, 60) * (1 - k))
            enc.stdin.write(np.dstack([np.clip(rgb, 0, 255), al * 255]).astype(np.uint8).tobytes())
            b = al > .6; ys = np.where(b.any(1))[0]
            if len(ys) > 40:
                t = ys[0]; hh = max(int((H - t) * .16), 40); hx = np.where(b[t:t + hh].any(0))[0]; mid, sh = (t + H) // 2, min(t + 2 * hh, H - 1); r, r2 = np.where(b[mid])[0], np.where(b[sh])[0]
                if len(r) and len(r2):
                    p = np.array([[np.where(b[t:t + 30].any(0))[0].mean(), t], [hx[0], t + int(b[t:t + hh, hx[0]].argmax())], [hx[-1], t + hh // 2], [r[-1], mid], [r2[0], sh]], float)
                    prev = p if prev is None else prev * .7 + p * .3
            if n % 2 == 0 and prev is not None: pts.append(prev.round().astype(int).tolist())
            n += 1
        enc.stdin.close(); enc.wait()
    out.with_suffix(".json").write_text(json.dumps(pts)); print(f"{n} frames -> {out} ({len(pts)} tracking rows)")


main()
