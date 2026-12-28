"""Reference analysis: measure how a reference video is edited (cut rhythm, hook pacing, colour, motion,
loudness, tempo, cut-to-beat alignment, speech rate) and produce labelled contact sheets so the agent can
read typography, caption styling, graphics, transitions and framing with its own eyes. The output is a
style brief to translate into plan parameters: techniques are borrowed, footage and designs are not."""
from __future__ import annotations

import re
import shutil
import subprocess
from pathlib import Path

import sys

import numpy as np

from .common import CACHE, die, ff, ffmpeg, fmt_time, info, media_info, run, write_json


def _fetch(source: str, dst: Path, max_seconds: float) -> Path:
    out = dst / "reference.mp4"
    if re.match(r"https?://", source):
        local = Path(sys.executable).parent / "yt-dlp"
        ytd = (str(local) if local.exists() else shutil.which("yt-dlp")) or die("yt-dlp not installed (run: director setup)")
        p = run([ytd, "-f", "bv*[height<=720]+ba/b[height<=720]/b", "--merge-output-format", "mp4", "--download-sections", f"*0-{int(max_seconds)}",
                 "--no-playlist", "--ffmpeg-location", str(Path(ffmpeg()).parent), "-o", str(dst / "dl.%(ext)s"), source], check=False)
        got = next(iter(sorted(dst.glob("dl.*"))), None)
        if p.returncode != 0 or not got:
            die("could not download the reference (private, login-gated or blocked link?). Ask the creator for the video file instead.\n" + (p.stderr or "")[-600:])
        ff(["-i", got, "-t", str(max_seconds), "-vf", "scale='min(720,iw)':-2", "-c:v", "libx264", "-preset", "veryfast", "-crf", "22", "-c:a", "aac", out])
        got.unlink()
    else:
        src = Path(source).expanduser()
        if not src.exists():
            die(f"reference not found: {src}")
        ff(["-i", src, "-t", str(max_seconds), "-vf", "scale='min(720,iw)':-2", "-c:v", "libx264", "-preset", "veryfast", "-crf", "22", "-c:a", "aac", out])
    return out


def _kmeans(px: np.ndarray, k: int = 6, it: int = 12) -> list[tuple[str, float]]:
    rng = np.random.default_rng(1)
    c = px[rng.choice(len(px), k, replace=False)].astype(float)
    for _ in range(it):
        lab = np.argmin(((px[:, None, :] - c[None]) ** 2).sum(-1), axis=1)
        for j in range(k):
            if (lab == j).any():
                c[j] = px[lab == j].mean(0)
    share = np.bincount(lab, minlength=k) / len(lab)
    order = np.argsort(-share)
    return [("#%02X%02X%02X" % tuple(int(v) for v in c[j]), round(float(share[j]), 3)) for j in order]


def analyse(source: str, project: Path | None, name: str | None, max_seconds: float = 180, transcribe: bool = True) -> dict:
    name = name or re.sub(r"[^a-z0-9]+", "-", Path(source.split("?")[0]).stem.lower()).strip("-")[:40] or "ref"
    dst = (project / "reference" / name) if project else (CACHE / "reference" / name)
    dst.mkdir(parents=True, exist_ok=True)
    video = _fetch(source, dst, max_seconds)
    mi = media_info(video)
    dur, fps = mi["duration"], mi["fps"]

    # cuts
    p = run([ffmpeg(), "-hide_banner", "-nostdin", "-i", str(video), "-vf", "select='gt(scene,0.30)',showinfo", "-an", "-f", "null", "-"], check=False)
    cuts = [float(t) for t in re.findall(r"pts_time:([\d.]+)", p.stderr)]
    cuts = [c for i, c in enumerate(cuts) if i == 0 or c - cuts[i - 1] > 0.12]
    # gradual transitions (dissolves, wipes) do not trip the hard-cut detector: compare frames 0.6s apart
    hard = list(cuts)
    rawf = subprocess.run([ffmpeg(), "-v", "error", "-nostdin", "-i", str(video), "-vf", "fps=5,scale=32:32", "-f", "rawvideo", "-pix_fmt", "rgb24", "-"], capture_output=True).stdout
    fr = np.frombuffer(rawf, dtype=np.uint8).reshape(-1, 32 * 32 * 3).astype(np.float32)
    soft = []
    if len(fr) > 8:
        d = np.abs(fr[3:] - fr[:-3]).mean(1) / 255.0
        from scipy.signal import find_peaks
        pk, _ = find_peaks(d, height=max(0.11, float(np.median(d)) * 4), distance=6)
        soft = [round(float((i + 1.5) / 5), 2) for i in pk if all(abs((i + 1.5) / 5 - c) > 0.7 for c in hard)]
    cuts = sorted(hard + soft)
    bounds = [0.0] + cuts + [dur]
    shots = [(a, b) for a, b in zip(bounds, bounds[1:]) if b - a > 0.05]
    lens = np.array([b - a for a, b in shots])
    window = 5.0
    curve = [int(sum(1 for c in cuts if t <= c < t + window)) for t in np.arange(0, dur, window)]

    # colour / tone
    raw = subprocess.run([ffmpeg(), "-v", "error", "-nostdin", "-i", str(video), "-vf", "fps=1,scale=48:48", "-f", "rawvideo", "-pix_fmt", "rgb24", "-"], capture_output=True).stdout
    px = np.frombuffer(raw, dtype=np.uint8).reshape(-1, 3).astype(float)
    luma = px @ np.array([0.2126, 0.7152, 0.0722])
    mx, mn = px.max(1), px.min(1)
    sat = np.where(mx > 0, (mx - mn) / np.maximum(mx, 1), 0)
    sub = px[np.random.default_rng(0).choice(len(px), min(len(px), 6000), replace=False)]
    colour = {"luma_mean": round(float(luma.mean()), 1), "contrast_std": round(float(luma.std()), 1), "saturation_mean": round(float(sat.mean()), 3),
              "blacks_p5": round(float(np.percentile(luma, 5)), 1), "whites_p95": round(float(np.percentile(luma, 95)), 1),
              "warmth_r_minus_b": round(float((px[:, 0] - px[:, 2]).mean()), 1), "palette": _kmeans(sub)}
    look = []
    if colour["blacks_p5"] > 22: look.append("lifted/faded blacks")
    if colour["contrast_std"] > 68: look.append("high contrast")
    if colour["contrast_std"] < 45: look.append("soft/low contrast")
    if colour["saturation_mean"] > 0.42: look.append("saturated")
    if colour["saturation_mean"] < 0.22: look.append("desaturated")
    if colour["warmth_r_minus_b"] > 14: look.append("warm")
    if colour["warmth_r_minus_b"] < -8: look.append("cool")
    colour["look"] = look

    # audio
    audio = {}
    if mi.get("has_audio"):
        from .audio import measure
        from .sound import beats
        audio = measure(video)
        b = beats(video)
        audio.update(bpm=b.get("bpm"))
        if b.get("beats") and cuts:
            bt = np.array(b["beats"])
            near = [float(np.min(np.abs(bt - c))) for c in cuts]
            audio["cuts_on_beat_ratio"] = round(float(np.mean([n < 0.09 for n in near])), 2)
            half = b["beat"] / 2
            audio["cuts_on_half_beat_ratio"] = round(float(np.mean([min(n, abs(half - n)) < 0.09 for n in near])), 2)

    speech = {}
    if transcribe and mi.get("has_audio"):
        try:
            import mlx_whisper
            from .transcribe import DEFAULT_MLX_MODEL
            wav = dst / "a16k.wav"
            ff(["-i", video, "-vn", "-ac", "1", "-ar", "16000", wav])
            tr = mlx_whisper.transcribe(str(wav), path_or_hf_repo=DEFAULT_MLX_MODEL, word_timestamps=True, condition_on_previous_text=False, verbose=None)
            wav.unlink()
            ws = [w for s in tr["segments"] for w in s.get("words", [])]
            if ws:
                talk = sum(w["end"] - w["start"] for w in ws)
                speech = {"language": tr.get("language"), "words": len(ws), "words_per_sec_overall": round(len(ws) / dur, 2),
                          "speech_share": round(talk / dur, 2), "first_word_at": round(ws[0]["start"], 2),
                          "opening_line": " ".join(w["word"].strip() for w in ws[:22]), "transcript": tr["text"].strip()[:3000]}
        except Exception as e:
            speech = {"error": str(e)[:200]}

    # sheets for the agent's eyes
    from .qa import _sheet
    sheets = []
    hook = [round(t, 2) for t in np.arange(0.1, min(3.1, dur), 0.25)]
    s = _sheet(video, dst / "sheet_hook_first3s.jpg", hook, cols=6, tile_w=300)
    if s: sheets.append(str(s))
    mids = [round((a + b) / 2, 2) for a, b in shots][:96]
    for k in range(0, len(mids), 24):
        s = _sheet(video, dst / f"sheet_shots_{k // 24 + 1:02d}.jpg", mids[k:k + 24], cols=6, tile_w=300)
        if s: sheets.append(str(s))
    around = [t for c in cuts[:10] for t in (max(c - 0.07, 0), c + 0.03, c + 0.1)]
    s = _sheet(video, dst / "sheet_transitions.jpg", around, cols=6, tile_w=300)
    if s: sheets.append(str(s))

    rep = {"source": source, "name": name, "duration": round(dur, 2), "width": mi["width"], "height": mi["height"], "fps": fps,
           "aspect": "vertical" if mi["height"] > mi["width"] * 1.1 else ("square" if abs(mi["height"] - mi["width"]) < mi["width"] * 0.1 else "horizontal"),
           "editing": {"cuts": len(cuts), "shots": len(shots), "avg_shot_len": round(float(lens.mean()), 2), "median_shot_len": round(float(np.median(lens)), 2),
                       "shortest": round(float(lens.min()), 2), "longest": round(float(lens.max()), 2), "cuts_per_min": round(len(cuts) / dur * 60, 1),
                       "hard_cuts": len(hard), "soft_transitions": len(soft), "cuts_in_first_3s": sum(1 for c in cuts if c <= 3), "cuts_per_5s_curve": curve, "cut_times": [round(c, 2) for c in cuts[:200]]},
           "colour": colour, "audio": audio, "speech": speech, "sheets": sheets}
    write_json(dst / "report.json", rep)
    e = rep["editing"]
    brief = [f"# Reference style brief: {name}", "", "## Measured",
             f"- Format: {rep['aspect']} {mi['width']}x{mi['height']} @ {fps:g} fps, {fmt_time(dur)} analysed",
             f"- Rhythm: {e['cuts']} shot changes ({e['hard_cuts']} hard cuts, {e['soft_transitions']} dissolves/gradual), average shot {e['avg_shot_len']}s (median {e['median_shot_len']}s, range {e['shortest']}-{e['longest']}s), {e['cuts_per_min']} cuts/min, {e['cuts_in_first_3s']} cuts in the first 3s",
             f"- Pacing curve (cuts per 5s): {e['cuts_per_5s_curve']}",
             f"- Colour: luma {colour['luma_mean']}, contrast {colour['contrast_std']}, saturation {colour['saturation_mean']}, blacks {colour['blacks_p5']}, whites {colour['whites_p95']}, look: {', '.join(look) or 'neutral'}",
             f"- Palette: {', '.join(f'{h} {int(s_ * 100)}%' for h, s_ in colour['palette'])}",
             f"- Audio: {audio.get('lufs')} LUFS, LRA {audio.get('lra')}, tempo ~{audio.get('bpm')} bpm, cuts on beat {audio.get('cuts_on_beat_ratio')}, on half-beat {audio.get('cuts_on_half_beat_ratio')}" if audio else "- Audio: none",
             f"- Speech: {speech.get('words_per_sec_overall')} words/s, talking {int(speech.get('speech_share', 0) * 100)}% of the time, first word at {speech.get('first_word_at')}s. Opens: \"{speech.get('opening_line', '')}\"" if speech.get("words") else "- Speech: none detected",
             "", "## To judge by viewing the sheets (fill in before planning)",
             "- Hook: what is on screen in the first second? text? motion? face?",
             "- Captions: font character, weight, case, size relative to frame, colours, stroke/box, position, words per page, highlight behaviour, animation",
             "- Typography of titles/graphics; colour accents; layout grid",
             "- B-roll: how often it covers the speaker, how long each insert lasts, full-frame vs cards/split",
             "- Framing: shot size, headroom, punch-ins (how much, how often), camera movement",
             "- Transitions between shots (hard cut / whip / zoom / flash / dissolve / mask / paper) from sheet_transitions: which, how often, at what kind of moment",
             "- Composition: where the subject sits, empty space, where text lives, how layers overlap",
             "- Motion curves: snap and settle, ease in and out, overshoot or constant drift; how long an entrance takes",
             "- Motion graphics: types used (charts, maps, callouts, icons), density, animation character (snappy / smooth)",
             "- Sound: music genre and energy, sfx on cuts/graphics (listen if needed)",
             "- Sound placement: what gets a sound and what does not, where the music drops out, whether sound leads or follows the picture",
             "", "## Translate into the plan",
             "- edit.max_pause / jumpcut_zoom from rhythm; entry lengths ~ average shot length",
             "- captions.style from the caption observations; theme colours/fonts from typography + palette",
             "- grade from the colour look; music mood/bpm + sfx plan from audio",
             "- effects: map each observed category to this skill's own (`director effects list`), with its frequency; set meta.profile",
             "- Reuse techniques only: never copy the reference's footage, music, text, logo or a distinctive sequence shot-for-shot.",
             "", "Sheets:"] + [f"- {s}" for s in sheets]
    (dst / "style_brief.md").write_text("\n".join(brief))
    print("\n".join(brief))
    return rep
