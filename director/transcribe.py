"""Speech-to-text with word-level timestamps. Providers: mlx-whisper (default), whisper.cpp (GGML models,
e.g. a Hinglish fine-tune). Word boundaries are then tightened against measured silence."""
from __future__ import annotations

import json
import re
import shutil
import tempfile
from pathlib import Path

from .common import CACHE, die, ff, ffmpeg, info, read_json, run, write_json

DEFAULT_MLX_MODEL = "mlx-community/whisper-large-v3-turbo"


def detect_silences(wav: Path, noise_db: float | None = None, min_dur: float = 0.18) -> tuple[list[list[float]], float]:
    """Silence intervals [[start,end],...] via ffmpeg silencedetect. Threshold adapts to the clip's level."""
    if noise_db is None:
        p = run([ffmpeg(), "-hide_banner", "-nostdin", "-i", str(wav), "-af", "volumedetect", "-f", "null", "-"], check=False)
        m = re.search(r"mean_volume:\s*(-?[\d.]+) dB", p.stderr)
        mean = float(m.group(1)) if m else -25.0
        noise_db = max(min(mean - 14.0, -30.0), -55.0)
    p = run([ffmpeg(), "-hide_banner", "-nostdin", "-i", str(wav), "-af",
             f"silencedetect=noise={noise_db}dB:d={min_dur}", "-f", "null", "-"], check=False)
    starts = [float(x) for x in re.findall(r"silence_start: (-?[\d.]+)", p.stderr)]
    ends = [float(x) for x in re.findall(r"silence_end: (-?[\d.]+)", p.stderr)]
    out = [[max(s, 0.0), e] for s, e in zip(starts, ends)]
    if len(starts) > len(ends):
        out.append([starts[-1], 1e9])
    return out, noise_db


def _tighten(words: list[dict], silences: list[list[float]], pad: float = 0.04):
    """Whisper tends to stretch a word's end across the pause that follows it (and sometimes its start
    across the pause before). Clamp each word to the voiced region it actually sits in."""
    si = 0
    for w in words:
        w["s_raw"], w["e_raw"] = w["s"], w["e"]
        while si < len(silences) and silences[si][1] < w["s"]:
            si += 1
        for j in range(max(si - 1, 0), len(silences)):
            s0, s1 = silences[j]
            if s0 > w["e"]:
                break
            # silence covering the tail of the word
            if s0 > w["s"] + 0.08 and s1 >= w["e"] - 0.02 and s0 < w["e"]:
                w["e"] = round(max(s0 + pad, w["s"] + 0.08), 3)
            # silence covering the head of the word
            if s0 <= w["s"] + 0.02 and s1 < w["e"] - 0.08 and s1 > w["s"]:
                w["s"] = round(min(s1 - pad, w["e"] - 0.08), 3)
    # keep monotonic, non-overlapping
    for a, b in zip(words, words[1:]):
        if b["s"] < a["e"]:
            mid = (a["e"] + b["s"]) / 2
            a["e"] = b["s"] = round(mid, 3)


def _mlx(wav16: Path, model: str, language: str | None, prompt: str | None) -> dict:
    import mlx_whisper
    info(f"[transcribe] mlx-whisper {model} lang={language or 'auto'}")
    r = mlx_whisper.transcribe(str(wav16), path_or_hf_repo=model, word_timestamps=True, language=language,
                               initial_prompt=prompt, condition_on_previous_text=False, verbose=None,
                               temperature=(0.0, 0.2, 0.4))
    words = []
    for seg in r["segments"]:
        for w in seg.get("words", []):
            t = w["word"].strip()
            if t:
                words.append({"w": t, "s": round(float(w["start"]), 3), "e": round(float(w["end"]), 3),
                              "p": round(float(w.get("probability", 1.0)), 3)})
    return {"language": r.get("language"), "words": words, "provider": "mlx-whisper", "model": model}


def _whispercpp(wav16: Path, model: str, language: str | None, prompt: str | None) -> dict:
    exe = shutil.which("whisper-cli")
    if not exe:
        die("whisper-cli not found (brew install whisper.cpp)")
    mp = Path(model).expanduser()
    if not mp.exists():
        mp = CACHE / "models" / "ggml" / model
    if not mp.exists():
        die(f"GGML model not found: {model}")
    info(f"[transcribe] whisper.cpp {mp.name} lang={language or 'auto'}")
    with tempfile.TemporaryDirectory() as td:
        of = Path(td) / "out"
        cmd = [exe, "-m", str(mp), "-f", str(wav16), "-ojf", "-of", str(of), "-l", language or "auto",
               "-sow", "-ml", "1", "-np"]
        if prompt:
            cmd += ["--prompt", prompt]
        run(cmd)
        d = json.loads(of.with_suffix(".json").read_text(errors="replace"))
    words = []
    for seg in d["transcription"]:
        t = seg["text"]
        if not t.strip() or t.strip().startswith("["):
            continue
        s, e = seg["offsets"]["from"] / 1000.0, seg["offsets"]["to"] / 1000.0
        toks = [k for k in seg.get("tokens", []) if not k["text"].startswith("[_")]
        p = min((k.get("p", 1.0) for k in toks), default=1.0)
        if t.startswith(" ") or not words:
            words.append({"w": t.strip(), "s": round(s, 3), "e": round(e, 3), "p": round(p, 3)})
        else:   # continuation of previous word (sub-word piece or punctuation)
            words[-1]["w"] += t.strip()
            words[-1]["e"] = round(e, 3)
            words[-1]["p"] = round(min(words[-1]["p"], p), 3)
    return {"language": d.get("result", {}).get("language"), "words": words, "provider": "whisper.cpp", "model": mp.name}


def transcribe(project: Path, src: str | None = None, provider: str = "mlx", model: str | None = None,
               language: str | None = None, prompt: str | None = None, force: bool = False) -> dict:
    pj = read_json(project / "project.json")
    language = language or pj.get("language")
    out = {}
    for key, s in pj["sources"].items():
        if src and key != src:
            continue
        if "wav16" not in s:
            info(f"[transcribe] {key}: no audio, skipped")
            continue
        dst = project / "work" / f"{key}.words.json"
        if dst.exists() and not force:
            out[key] = read_json(dst)
            continue
        wav16 = project / s["wav16"]
        r = _whispercpp(wav16, model or "", language, prompt) if provider in ("whispercpp", "whisper.cpp") \
            else _mlx(wav16, model or DEFAULT_MLX_MODEL, language, prompt)
        silences, thr = detect_silences(project / s["wav"])
        _tighten(r["words"], silences)
        for i, w in enumerate(r["words"]):
            w["i"] = i
        r["silences"] = [[round(a, 3), round(min(b, s["duration"]), 3)] for a, b in silences]
        r["silence_threshold_db"] = thr
        r["duration"] = s["duration"]
        write_json(dst, r)
        info(f"[transcribe] {key}: {len(r['words'])} words, language={r['language']} -> {dst.name}")
        out[key] = r
    return out


def retext(project: Path, src: str, mapping: dict):
    """Apply corrected / romanised / translated display text to words, keeping timings.
    mapping: {"<word index>": "new text"}; "" drops the word from captions (still spoken)."""
    path = project / "work" / f"{src}.words.json"
    d = read_json(path)
    n = 0
    for k, v in mapping.items():
        i = int(k)
        if 0 <= i < len(d["words"]):
            w = d["words"][i]
            w.setdefault("w_asr", w["w"])
            w["w"] = v
            n += 1
    write_json(path, d)
    info(f"[retext] updated {n} words in {path.name}")
