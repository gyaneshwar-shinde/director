"""Recorded music and sound effects: a local library, analysis, automatic selection, beat-aligned editing.

library/audio/
  music/<source>/...        tracks, as downloaded
  sfx/<source>/...          sound effects, as downloaded
  inbox/<source>/...        drop files here (e.g. inbox/youtube-audio-library/); `director library scan` files them
  index.json                one record per file: where it came from, its licence, tags, measured features, where it was used

Nothing here generates audio. Every file is a real recording from a source whose licence is on record, and the
project ledger receives that licence when a file is used.
"""
from __future__ import annotations

import hashlib
import re
import shutil
import time
from pathlib import Path

import numpy as np
from scipy import signal

from .audio import SR, decode, measure, write_wav
from .common import HOME, die, info, read_json, write_json

LIB = HOME / "library" / "audio"
INDEX = LIB / "index.json"
AUDIO_EXT = {".mp3", ".wav", ".m4a", ".aac", ".ogg", ".flac", ".aif", ".aiff"}

# What each source's own licence is called, and what it asks for. Filled in from the sources' licence pages.
SOURCES = {
    "mixkit": {"name": "Mixkit", "music": ("MIXKIT", "Mixkit Stock Music Free License", "https://mixkit.co/license/#musicFree"),
               "sfx": ("MIXKIT", "Mixkit Sound Effects Free License", "https://mixkit.co/license/#sfxFree"), "attribution": False},
    "pixabay": {"name": "Pixabay", "music": ("PIXABAY", "Pixabay Content License", "https://pixabay.com/service/license-summary/"),
                "sfx": ("PIXABAY", "Pixabay Content License", "https://pixabay.com/service/license-summary/"), "attribution": False},
    "youtube-audio-library": {"name": "YouTube Audio Library", "music": ("YTAL", "YouTube Audio Library License", "https://support.google.com/youtube/answer/3376882"),
                              "sfx": ("YTAL", "YouTube Audio Library License", "https://support.google.com/youtube/answer/3376882"), "attribution": False},
    "youtube-audio-library-cc-by": {"name": "YouTube Audio Library (attribution required)", "music": ("CC-BY", "Creative Commons Attribution 4.0", "https://creativecommons.org/licenses/by/4.0/"),
                                    "sfx": ("CC-BY", "Creative Commons Attribution 4.0", "https://creativecommons.org/licenses/by/4.0/"), "attribution": True},
    "owned": {"name": "Owned / separately licensed", "music": ("OWNED", "Owned or licensed by the creator", ""), "sfx": ("OWNED", "Owned or licensed by the creator", ""), "attribution": False},
}

# Brief words -> words that libraries actually tag tracks with.
SYNONYMS = {
    "documentary": ["cinematic", "ambient", "atmospheric", "inspiring", "drama", "emotional", "piano", "orchestral"],
    "cinematic": ["epic", "orchestral", "trailer", "drama", "dramatic", "film"],
    "emotional": ["piano", "sad", "hopeful", "sentimental", "touching", "drama", "calm"],
    "inspiring": ["uplifting", "motivational", "hopeful", "positive", "corporate"],
    "upbeat": ["happy", "energetic", "fun", "positive", "pop", "funk", "dance"],
    "energetic": ["upbeat", "sport", "rock", "electronic", "dance", "powerful", "action"],
    "tension": ["suspense", "dark", "thriller", "mystery", "tense", "drone"],
    "tech": ["technology", "electronic", "corporate", "futuristic", "synth", "digital"],
    "corporate": ["business", "motivational", "background", "technology", "presentation"],
    "chill": ["lofi", "lo-fi", "calm", "relaxing", "hip-hop", "chillhop", "mellow"],
    "lofi": ["lo-fi", "chill", "hip-hop", "chillhop", "mellow"],
    "funny": ["comedy", "quirky", "playful", "fun"],
    "trendy": ["hip-hop", "trap", "phonk", "pop", "electronic", "dance", "viral"],
    "viral": ["hip-hop", "trap", "phonk", "pop", "electronic", "dance", "trendy", "energetic"],
    "motivational": ["inspiring", "uplifting", "epic", "powerful", "sport"],
    "calm": ["ambient", "relaxing", "peaceful", "meditation", "soft", "piano"],
    "space": ["ambient", "atmospheric", "cinematic", "sci-fi", "electronic"],
}
SFX_KINDS = {
    "whoosh": ["whoosh", "swoosh", "swish", "transition", "fast", "sweep", "air"],
    "impact": ["impact", "hit", "boom", "thud", "punch", "slam", "cinematic"],
    "pop": ["pop", "bubble", "plop", "bloop", "notification"],
    "click": ["click", "tap", "button", "select", "interface", "mouse"],
    "riser": ["riser", "rise", "build", "tension", "uplifter", "suspense"],
    "swell": ["swell", "reverse", "atmosphere", "pad"],
    "shimmer": ["shimmer", "magic", "sparkle", "chime", "glitter", "bell"],
    "ding": ["ding", "bell", "correct", "success", "notification", "chime"],
    "glitch": ["glitch", "digital", "static", "error", "distortion"],
    "typing": ["typing", "keyboard", "typewriter", "keys"],
    "camera": ["camera", "shutter", "photo"],
    "sub_drop": ["sub", "bass", "drop", "low", "boom"],
    "cash": ["cash", "coin", "money", "register"],
    "tick": ["tick", "clock", "timer", "countdown"],
    "downlifter": ["downlifter", "down", "drop", "fall", "descend", "power down"],
    "ambience": ["ambience", "ambient", "atmosphere", "room", "city", "street", "nature", "wind", "crowd"],
    "paper": ["paper", "page", "tear", "rip", "rustle", "book"],
    "projector": ["projector", "film", "reel", "old", "vintage"],
    "ui": ["interface", "notification", "message", "button", "select", "swipe"],
}


# ---- index ----------------------------------------------------------------------------------------------

def load() -> dict:
    return read_json(INDEX, default={"items": []})


def save(ix: dict):
    INDEX.parent.mkdir(parents=True, exist_ok=True)
    write_json(INDEX, ix)


def _words(s: str) -> list[str]:
    return [w for w in re.split(r"[^a-z0-9]+", str(s).lower()) if len(w) > 1]


# ---- analysis -------------------------------------------------------------------------------------------

def beat_track(x: np.ndarray, sr: int = 22050) -> dict:
    """Tempo and beat times. Onset strength from spectral flux, period from interpolated autocorrelation,
    then dynamic-programming beat tracking so the grid follows the performance instead of drifting."""
    hop, win = 256, 1024
    if len(x) < sr * 3:
        return {"bpm": None, "beat": None, "beats": [], "onsets": [], "confidence": 0.0}
    _, _, S = signal.stft(x, sr, nperseg=win, noverlap=win - hop, padded=False)
    mag = np.log1p(30 * np.abs(S))
    flux = np.maximum(np.diff(mag, axis=1), 0).sum(axis=0)
    fr = sr / hop
    flux = np.maximum(flux - signal.medfilt(flux, 2 * int(fr * 0.4) + 1), 0)
    flux /= flux.std() + 1e-9
    ac = signal.correlate(flux, flux, mode="full", method="fft")[len(flux) - 1:]
    # one octave only (68-142 bpm): a track at 150 reads as 75 and one at 64 as 128. The grid is the same
    # either way; what matters downstream is that splices are made a whole number of bars apart.
    lo, hi = int(fr * 60 / 142), int(fr * 60 / 68)
    lags = np.arange(lo, min(hi, len(ac) - 2))
    if len(lags) < 3:
        return {"bpm": None, "beat": None, "beats": [], "onsets": [], "confidence": 0.0}
    prior = np.exp(-0.5 * (np.log2((60 * fr / lags) / 100) / 1.2) ** 2)
    # score each period with its multiples too: a true beat period repeats at 2x, 3x, 4x; a 3:2 or 2:3 alias does not
    comb = np.zeros(len(lags))
    for m, wgt in ((1, 1.0), (2, 0.8), (3, 0.4), (4, 0.6)):
        idx = lags * m
        ok = idx < len(ac)
        comb[ok] += wgt * ac[idx[ok]]
    k = int(lags[np.argmax(comb * prior)])
    conf = float(ac[k] / (ac[0] + 1e-9))
    # refine the period on a long multiple of itself (much finer than one hop), then interpolate
    period = float(k)
    for mult in (4, 8, 16):
        c = int(round(period * mult))
        if c + 3 >= len(ac):
            break
        w = np.arange(c - 3, c + 4)
        j = int(w[np.argmax(ac[w])])
        a, b, cc = ac[j - 1], ac[j], ac[j + 1]
        d = 0.5 * (a - cc) / (a - 2 * b + cc) if (a - 2 * b + cc) != 0 else 0.0
        period = (j + float(np.clip(d, -1, 1))) / mult
    # Ellis-style DP
    n, P = len(flux), period
    score = flux.copy()
    back = np.full(n, -1, dtype=int)
    lo_i, hi_i = int(round(P * 0.5)), int(round(P * 2.0))
    offs = np.arange(lo_i, hi_i + 1)
    pen = -80.0 * (np.log(offs / P) ** 2)
    for t in range(hi_i, n):
        cand = score[t - offs] + pen
        m = int(np.argmax(cand))
        score[t] = flux[t] + cand[m]
        back[t] = t - offs[m]
    t = int(np.argmax(score[-int(round(P)) - 1:]) + n - int(round(P)) - 1)
    bt = []
    while t >= 0:
        bt.append(t)
        t = back[t]
    bt = np.array(bt[::-1], dtype=float)
    # drop the DP's lead-in before the music really starts
    if len(bt) > 8:
        iv = np.diff(bt)
        ok = np.abs(iv - np.median(iv)) < 0.2 * np.median(iv)
        first = int(np.argmax(ok)) if ok.any() else 0
        bt = bt[first:]
    period_s = float(np.median(np.diff(bt)) / fr) if len(bt) > 2 else P / fr
    peaks, _ = signal.find_peaks(flux, height=1.5, distance=int(fr * 0.1))
    off = win / 2 / sr - 0.007          # measured on click tracks: the flux peak trails the true onset by 7 ms
    return {"bpm": round(60 / period_s, 2), "beat": round(period_s, 5), "beats": [round(float(b / fr + off), 4) for b in bt],
            "onsets": [round(float(p / fr + off), 3) for p in peaks], "confidence": round(conf, 3)}


def analyse_music(path: Path) -> dict:
    sr = 22050
    x = decode(path, sr).mean(axis=1)
    dur = len(x) / sr
    b = beat_track(x, sr)
    hop = int(0.25 * sr)
    n = max(len(x) // hop, 1)
    db = 20 * np.log10(np.sqrt((x[:n * hop].reshape(n, hop) ** 2).mean(axis=1) + 1e-12) + 1e-9)
    active = db[db > db.max() - 40]
    p50 = float(np.percentile(active, 50)) if len(active) else -60.0
    sm = np.convolve(db, np.ones(8) / 8, mode="same")
    above = np.where(sm >= p50 - 3)[0]
    intro_end = float(above[0] * 0.25) if len(above) else 0.0
    loud = np.where(db >= p50 - 10)[0]
    last_loud = float((loud[-1] + 1) * 0.25) if len(loud) else dur
    natural_end = bool(db[-2:].mean() < p50 - 22)
    quiet = np.where(sm[int(last_loud / 0.25):] < p50 - 26)[0]
    decay_end = float(min(last_loud + (quiet[0] + 1) * 0.25, dur)) if len(quiet) else dur
    # energy lifts ("drops"): where the next 4 s are clearly louder than the previous 4 s
    drops = []
    if n > 40:
        rise = np.array([db[i:i + 16].mean() - db[i - 16:i].mean() for i in range(16, n - 16)])
        pk, pr = signal.find_peaks(rise, height=2.5, distance=24)
        beats = np.array(b["beats"]) if b["beats"] else None
        for i in np.argsort(pr["peak_heights"])[::-1][:4]:
            t = (pk[i] + 16) * 0.25
            if beats is not None and len(beats):
                t = float(beats[np.argmin(np.abs(beats - t))])
            drops.append({"t": round(float(t), 3), "lift_db": round(float(pr["peak_heights"][i]), 1)})
        drops.sort(key=lambda d: d["t"])
    seg = x[: sr * 150]
    f, _, S = signal.stft(seg, sr, nperseg=2048, noverlap=1024, padded=False)
    m = np.abs(S).mean(axis=1)
    centroid = float((f * m).sum() / (m.sum() + 1e-9))
    low = float(m[f < 150].sum() / (m.sum() + 1e-9))
    onset_rate = len(b["onsets"]) / max(dur, 1)
    energy = float(np.clip(0.45 * min(onset_rate / 5.0, 1) + 0.25 * np.clip((centroid - 700) / 2300, 0, 1)
                           + 0.30 * np.clip(((b["bpm"] or 90) - 70) / 80, 0, 1), 0, 1))
    curve = np.clip((sm - (p50 - 12)) / 18, 0, 1)
    step = max(len(curve) // 48, 1)
    loud_m = measure(path)
    return {"duration": round(dur, 2), "bpm": b["bpm"], "beat": b["beat"], "beat_confidence": b["confidence"], "beats": b["beats"],
            "energy": round(energy, 3), "onset_rate": round(onset_rate, 2), "centroid_hz": round(centroid), "bass_share": round(low, 3),
            "intro_end": round(intro_end, 2), "last_loud": round(last_loud, 2), "decay_end": round(decay_end, 2), "natural_end": natural_end, "drops": drops,
            "energy_curve": [round(float(v), 2) for v in curve[::step][:48]], "lufs": loud_m.get("lufs"), "lra": loud_m.get("lra")}


def analyse_sfx(path: Path) -> dict:
    x = decode(path, SR)
    mono = np.abs(x.mean(axis=1))
    dur = len(mono) / SR
    if not len(mono) or mono.max() < 1e-5:
        return {"duration": round(dur, 3), "silent": True}
    win = int(0.01 * SR)
    env = np.convolve(mono, np.ones(win) / win, mode="same")
    peak = int(np.argmax(env))
    on = np.where(env > env.max() * 0.03)[0]                 # where the sound starts
    tail = np.where(env > env.max() * 0.012)[0]              # where its decay has gone (-38 dB)
    start, end = on[0] / SR, tail[-1] / SR
    f, _, S = signal.stft(x.mean(axis=1)[: SR * 20], SR, nperseg=2048, noverlap=1024, padded=False)
    m = np.abs(S).mean(axis=1)
    return {"duration": round(dur, 3), "lead_silence": round(float(start), 3), "sound_end": round(float(end), 3), "peak_at": round(peak / SR, 3),
            "peak_position": round(float((peak / SR - start) / max(end - start, 1e-3)), 2), "centroid_hz": round(float((f * m).sum() / (m.sum() + 1e-9))),
            "peak_db": round(float(20 * np.log10(mono.max() + 1e-9)), 1)}


def has_vocals(path: Path, at: float | None = None) -> dict:
    """Is someone singing or speaking in this track? Runs the speech recogniser over 30 s from the middle:
    sung or spoken words under a talking head fight the speaker, so vocal tracks are excluded by default."""
    import soundfile as sf
    import tempfile
    try:
        import mlx_whisper
        from .transcribe import DEFAULT_MLX_MODEL
    except Exception:
        return {"vocals": None, "reason": "speech model not available"}
    x = decode(path, 16000).mean(axis=1)
    dur = len(x) / 16000
    a = int(max(min((at if at is not None else dur * 0.45), dur - 30), 0) * 16000)
    clip = x[a:a + 30 * 16000]
    with tempfile.NamedTemporaryFile(suffix=".wav", delete=False) as tf:
        sf.write(tf.name, clip, 16000)
        tmp = Path(tf.name)
    try:
        r = mlx_whisper.transcribe(str(tmp), path_or_hf_repo=DEFAULT_MLX_MODEL, word_timestamps=True, condition_on_previous_text=False, verbose=None)
    finally:
        tmp.unlink(missing_ok=True)
    words = [w for s in r.get("segments", []) if s.get("no_speech_prob", 0) < 0.6 for w in s.get("words", [])
             if w.get("probability", 0) >= 0.45 and re.search(r"[^\W\d_]{2,}", w.get("word", ""))]
    span = (words[-1]["end"] - words[0]["start"]) if len(words) > 1 else 0
    vocals = len(words) >= 10 and span >= 8
    return {"vocals": bool(vocals), "words": len(words), "sample": " ".join(w["word"].strip() for w in words[:12])}


# ---- adding files ---------------------------------------------------------------------------------------

def add(file: Path, kind: str, source: str, title: str = "", author: str = "", tags: list[str] | None = None, source_url: str = "",
        licence: tuple | None = None, attribution: str | bool | None = None, rank: int | None = None, move: bool = False,
        check_vocals: bool = True, extra: dict | None = None) -> dict:
    file = Path(file)
    if file.suffix.lower() not in AUDIO_EXT:
        die(f"not an audio file: {file}")
    src = SOURCES.get(source) or die(f"unknown source '{source}'. Known: {', '.join(SOURCES)}")
    code, lname, lurl = licence or src[kind]
    sha = hashlib.sha256(file.read_bytes()).hexdigest()
    ix = load()
    for it in ix["items"]:
        if it.get("sha256") == sha:
            return it
    slug = re.sub(r"[^a-z0-9]+", "-", (title or file.stem).lower()).strip("-")[:60] or sha[:10]
    dst = LIB / kind / source / f"{slug}{file.suffix.lower()}"
    k = 2
    while dst.exists():
        dst = LIB / kind / source / f"{slug}-{k}{file.suffix.lower()}"
        k += 1
    dst.parent.mkdir(parents=True, exist_ok=True)
    (shutil.move if move else shutil.copy2)(str(file), str(dst))
    feats = analyse_music(dst) if kind == "music" else analyse_sfx(dst)
    if kind == "music" and check_vocals:
        feats["vocals"] = has_vocals(dst)
    needs = src["attribution"] if attribution is None else bool(attribution)
    item = {"id": f"{source}:{dst.stem}", "kind": kind, "path": str(dst.relative_to(LIB)), "source": source, "source_name": src["name"],
            "title": title or file.stem, "author": author, "tags": sorted(set(t.lower() for t in (tags or []) if t)), "source_url": source_url,
            "licence": {"code": code, "name": lname, "url": lurl}, "attribution_required": needs,
            "attribution_text": (attribution if isinstance(attribution, str) else (f'"{title or file.stem}" by {author}' if author else "")),
            "rank": rank, "sha256": sha, "added": time.strftime("%Y-%m-%d"), "used_in": [], "features": feats, **(extra or {})}
    ix["items"].append(item)
    save(ix)
    return item


def reanalyse(kind: str | None = None, vocals: bool = False) -> int:
    """Recompute measured features for everything in the library (after the analysis code changes)."""
    ix = load()
    n = 0
    for it in ix["items"]:
        if kind and it["kind"] != kind:
            continue
        old = it["features"]
        it["features"] = analyse_music(LIB / it["path"]) if it["kind"] == "music" else analyse_sfx(LIB / it["path"])
        if it["kind"] == "music":
            it["features"]["vocals"] = has_vocals(LIB / it["path"]) if vocals or "vocals" not in old else old["vocals"]
        n += 1
    save(ix)
    return n


def scan() -> list[dict]:
    """File everything waiting in library/audio/inbox/<source>/[music|sfx]/. Title and artist come from the file's
    tags when present, otherwise from a 'Title - Artist' file name (how the YouTube Audio Library names downloads)."""
    from .common import probe
    inbox = LIB / "inbox"
    for s in SOURCES:
        (inbox / s).mkdir(parents=True, exist_ok=True)
    out = []
    for f in sorted(inbox.rglob("*")):
        if not f.is_file() or f.suffix.lower() not in AUDIO_EXT:
            continue
        rel = f.relative_to(inbox).parts
        source = rel[0]
        if source not in SOURCES:
            info(f"[library] skipped {f.name}: put it in inbox/<source>/ where source is one of {', '.join(SOURCES)}")
            continue
        tags_meta = {}
        try:
            tags_meta = {k.lower(): v for k, v in (probe(f).get("format", {}).get("tags", {}) or {}).items()}
        except Exception:
            pass
        title, author = tags_meta.get("title", ""), tags_meta.get("artist", "")
        if not title:
            parts = [p.strip() for p in f.stem.split(" - ")]
            title, author = parts[0], (parts[1] if len(parts) > 1 else author)
        dur = float(probe(f).get("format", {}).get("duration", 0) or 0)
        kind = "sfx" if ("sfx" in rel or "sound-effects" in rel or (dur and dur < 12 and "music" not in rel)) else "music"
        tg = _words(tags_meta.get("genre", "")) + _words(tags_meta.get("mood", "")) + [p for p in rel[1:-1] if p not in ("music", "sfx")]
        it = add(f, kind, source, title, author, tg, move=True)
        out.append(it)
        info(f"[library] filed {it['id']} ({kind}, {it['features'].get('duration')}s)")
    return out


# ---- choosing -------------------------------------------------------------------------------------------

def _expand(q: str) -> dict[str, float]:
    w = {}
    for t in _words(q):
        w[t] = 1.0
        for s in SYNONYMS.get(t, []):
            for u in _words(s):
                w.setdefault(u, 0.5)
    return w


def pick_music(query: str = "", energy: float | None = None, bpm: tuple[float, float] | None = None, duration: float | None = None,
               vocals: bool = False, n: int = 5, exclude: set[str] | None = None, sources: list[str] | None = None) -> list[dict]:
    """Rank the library against a brief. Returns records with a score and the reasons behind it."""
    want = _expand(query)
    out = []
    for it in load()["items"]:
        if it["kind"] != "music" or it["id"] in (exclude or set()) or (sources and it["source"] not in sources):
            continue
        f = it["features"]
        why, score = [], 0.0
        v = (f.get("vocals") or {}).get("vocals")
        if v and not vocals:
            continue
        hay = set(it["tags"]) | set(_words(it["title"]))
        hit = {t: wgt for t, wgt in want.items() if t in hay}
        if want:
            direct = [t for t, wgt in hit.items() if wgt == 1.0]
            ts = min(sum(hit.values()) / max(sum(1 for wgt in want.values() if wgt == 1.0), 1), 1.5)
            score += 3.0 * ts
            if hit:
                why.append("tags: " + ", ".join(sorted(hit, key=lambda t: -hit[t])[:5]) + ("" if direct else " (related)"))
        if energy is not None and f.get("energy") is not None:
            score += 2.0 * (1 - abs(f["energy"] - energy))
            why.append(f"energy {f['energy']:.2f} vs {energy:.2f} wanted")
        if bpm and f.get("bpm"):
            ok = any(bpm[0] <= b <= bpm[1] for b in (f["bpm"], f["bpm"] * 2, f["bpm"] / 2))
            score += 1.0 if ok else -0.5
            why.append(f"{f['bpm']:.0f} bpm" + ("" if ok else " (outside range)"))
        if duration:
            if f["duration"] >= duration:
                score += 0.6
            else:
                score -= 0.4
                why.append(f"only {f['duration']:.0f}s: will be looped")
        if f.get("natural_end"):
            score += 0.5
            why.append("has a real ending")
        if (f.get("beat_confidence") or 0) > 0.15:
            score += 0.3
        if it.get("rank") is not None:
            score += 0.6 * max(0, 1 - it["rank"] / 40)
        if it["used_in"]:
            score -= 0.5 * len(set(it["used_in"]))
            why.append(f"already used in {len(set(it['used_in']))} project(s)")
        if v is None:
            why.append("vocals not checked")
        out.append({**{k: it[k] for k in ("id", "title", "author", "source", "tags", "attribution_required")}, "score": round(score, 2),
                    "duration": f["duration"], "bpm": f.get("bpm"), "energy": f.get("energy"), "why": why})
    out.sort(key=lambda r: -r["score"])
    return out[:n]


def pick_sfx(kind: str = "", query: str = "", n: int = 3, max_dur: float | None = None, exclude: set[str] | None = None) -> list[dict]:
    want = {t: 1.0 for t in _words(query)}
    for i, t in enumerate(SFX_KINDS.get(kind, [kind] if kind else [])):
        want.setdefault(t, 1.0 if i == 0 else 0.6)
    out = []
    for it in load()["items"]:
        if it["kind"] != "sfx" or it["id"] in (exclude or set()) or it["features"].get("silent"):
            continue
        f = it["features"]
        if max_dur and f["duration"] > max_dur:
            continue
        hay = set(it["tags"]) | set(_words(it["title"]))
        s = sum(w for t, w in want.items() if t in hay)
        if want and s == 0:
            continue
        s += 0.4 * max(0, 1 - (it.get("rank") or 20) / 40) - 0.3 * len(set(it["used_in"]))
        out.append({**{k: it[k] for k in ("id", "title", "source", "tags")}, "score": round(s, 2), "duration": f["duration"],
                    "peak_at": f.get("peak_at"), "peak_position": f.get("peak_position")})
    out.sort(key=lambda r: -r["score"])
    return out[:n]


def remove(item_id: str) -> bool:
    ix = load()
    keep = [i for i in ix["items"] if i["id"] != item_id]
    gone = [i for i in ix["items"] if i["id"] == item_id]
    for i in gone:
        (LIB / i["path"]).unlink(missing_ok=True)
    ix["items"] = keep
    save(ix)
    return bool(gone)


def get(item_id: str) -> dict:
    for it in load()["items"]:
        if it["id"] == item_id:
            return it
    die(f"not in the audio library: {item_id}")


# ---- editing music to picture ---------------------------------------------------------------------------

def _xfade(a: np.ndarray, b: np.ndarray) -> np.ndarray:
    n = min(len(a), len(b))
    t = np.linspace(0, np.pi / 2, n)[:, None]
    return a[:n] * np.cos(t) + b[:n] * np.sin(t)


def _join(parts: list[np.ndarray], xf: int) -> np.ndarray:
    """Butt-join pieces that each carry `xf` extra samples at their head (taken from just before the cut point),
    crossfading in that pre-roll so every splice finishes exactly on the beat and the transient stays intact."""
    out = parts[0]
    for p in parts[1:]:
        out = np.concatenate([out[:-xf], _xfade(out[-xf:], p[:xf]), p[xf:]])
    return out


def _beat_feats(x: np.ndarray, beats: np.ndarray, sr: int = 22050) -> tuple[np.ndarray, np.ndarray]:
    """Per beat: a 12-bin pitch-class profile (which notes are sounding) and the level in dB."""
    f, t, Z = signal.stft(x, sr, nperseg=4096, noverlap=4096 - 1024, padded=False)
    mag = np.abs(Z)
    keep = (f >= 55) & (f <= 4200)
    pc = (np.round(12 * np.log2(f[keep] / 440.0)).astype(int) + 9) % 12
    fold = np.zeros((12, keep.sum()))
    fold[pc, np.arange(keep.sum())] = 1
    chroma_t = fold @ (mag[keep] ** 2)
    e_t = (mag ** 2).sum(axis=0)
    edges = np.searchsorted(t, np.append(beats, beats[-1] + (beats[-1] - beats[-2])))
    C = np.zeros((len(beats), 12))
    lv = np.full(len(beats), -90.0)
    for i in range(len(beats)):
        a, b = edges[i], max(edges[i + 1], edges[i] + 1)
        if a < chroma_t.shape[1]:
            C[i] = chroma_t[:, a:b].mean(axis=1)
            lv[i] = 10 * np.log10(e_t[a:b].mean() + 1e-12)
    C /= np.linalg.norm(C, axis=1, keepdims=True) + 1e-9
    return C, lv


def fit(src: Path, out: Path, duration: float, hit: float | None = None, features: dict | None = None, fade_in: float = 0.35,
        fade_out: float = 1.8, bars: int = 8) -> dict:
    """Cut a track to an exact length on its own beat grid, the way an editor would.

    With `hit` (video seconds): the track is laid so one of its energy lifts lands exactly on that moment, then
    one splice on a bar line brings in the track's real ending so the last note rings out as the video ends.
    Without `hit`: the end of the track is used, spliced to the opening only if that is needed.
    Tracks with no composed ending get a fade; short tracks are looped on bar lines first.
    Returns a report (strategy, splices, beat times in video time), also written beside the file as <out>.json."""
    f = dict(features or analyse_music(src))
    x = decode(src, SR)
    n_out = int(round(duration * SR))
    xf = int(0.03 * SR)
    beats = np.array(f.get("beats") or [])
    report = {"source": str(src), "duration": duration, "bpm": f.get("bpm"), "splices": [], "strategy": "", "drop_at": None}
    S = lambda t: int(round(t * SR))

    def finish(y: np.ndarray, start_fade: float, end_fade: float, beat_times):
        y = y[:n_out].copy()
        if len(y) < n_out:
            y = np.pad(y, ((0, n_out - len(y)), (0, 0)))
        k = min(int(max(start_fade, 0.01) * SR), len(y))
        y[:k] *= np.linspace(0, 1, k)[:, None] ** 2
        k = min(int(max(end_fade, 0.02) * SR), len(y))
        y[-k:] *= np.cos(np.linspace(0, np.pi / 2, k))[:, None]
        write_wav(out, y.astype(np.float32))
        report["beats"] = [round(float(b), 4) for b in beat_times if 0 <= b <= duration]
        write_json(out.with_suffix(".json"), report)
        return report

    T = f["duration"]
    usable = len(beats) >= 24 and (f.get("beat_confidence") or 0) > 0.05
    if not usable:
        report["strategy"] = "no reliable beat grid: one continuous section with fades"
        a_t = min(f.get("intro_end", 0), max(T - duration, 0))
        y = x[S(a_t):S(a_t) + n_out]
        return finish(y, fade_in, fade_out, [])

    # a short track is first made longer by repeating its middle on bar lines
    need = duration + 2.0
    if T < need:
        i0 = int(np.searchsorted(beats, f.get("intro_end", 0)))
        i1 = int(np.searchsorted(beats, f.get("last_loud", T) - 4 * f["beat"])) - 1
        span = ((i1 - i0) // bars) * bars
        if span >= bars:
            i1 = i0 + span
            L = float(beats[i1] - beats[i0])
            reps = int(np.ceil((need - T) / L))
            loop = x[S(beats[i0]) - xf:S(beats[i1])]
            x = _join([x[:S(beats[i1])]] + [loop] * reps + [x[S(beats[i1]) - xf:]], xf)
            beats = np.concatenate([beats[:i1]] + [beats[i0:i1] + L * (r + 1) for r in range(reps)] + [beats[i1:] + L * reps])
            dr = [d["t"] for d in f.get("drops", [])]
            dr = dr + [d + L * (r + 1) for d in dr if beats[i0] <= d < beats[i0] + L for r in range(reps)]
            for key in ("last_loud", "decay_end"):
                f[key] = f.get(key, T) + L * reps
            f["drops"] = [{"t": d, "lift_db": 0} for d in sorted(dr)]
            T = T + L * reps
            report["splices"].append({"loop": [round(float(beats[i0]), 2), round(float(beats[i0] + L), 2)], "times": reps})

    drops = sorted(f.get("drops", []), key=lambda d: -d.get("lift_db", 0))
    end_t = min(f.get("decay_end", T), T)
    has_end = bool(f.get("natural_end"))
    # Splice candidates. The ending may begin anywhere from 1 to 12 bars before the last full-level moment; a splice
    # is good when what the ending plays next matches what the body would have played next (same notes, same level),
    # so the ear hears the track simply continuing.
    i_last = min(max(int(np.searchsorted(beats, f["last_loud"] - 0.5 * f["beat"])) - 1, bars), len(beats) - 1)
    ring = max(min(end_t - f["last_loud"], 2.5), 0.4)          # how much of the final decay may be faded away
    C, lv = _beat_feats(signal.resample_poly(x.mean(axis=1), 147, 320), beats)

    def match(j: int, ie: int) -> tuple[float, float]:
        """(note similarity 0..1, level step in dB) between what follows beat j and what follows beat ie."""
        k = min(4, len(beats) - max(j, ie) - 1)
        if k < 2:
            return 0.0, 99.0
        a, b = C[j:j + k].mean(axis=0), C[ie:ie + k].mean(axis=0)
        sim = float(a @ b / (np.linalg.norm(a) * np.linalg.norm(b) + 1e-9))
        return sim, float(lv[ie:ie + k].mean() - lv[j:j + k].mean())

    def assemble(start: float, j: int | None, ie: int | None):
        """Body from `start`; if j is given, cut at beat j into the ending phrase that begins at beat ie."""
        if j is None:
            y = x[S(start):S(start) + n_out + SR]
            return y, list(beats - start), None
        y = _join([x[S(start):S(beats[j])], x[S(beats[ie]) - xf:S(end_t) + SR // 2]], xf)
        at = float(beats[j] - start)
        return y, list(beats[beats < beats[j]] - start) + list(beats[beats >= beats[ie]] - beats[ie] + at), at

    def best_splice(start: float, after: float):
        best = None
        for ie in range(max(i_last - 48, bars), i_last - 3):
            L_end = end_t - beats[ie]
            for j in range(ie - 4, 3, -4):                         # same place in the bar as ie
                if beats[j] < after or beats[j] - start < 2.0:
                    break
                over = (beats[j] - start) + L_end - duration        # music left over after the video ends
                if not (-0.35 <= over <= ring):
                    continue
                sim, step = match(j, ie)
                d = ie - j
                cost = (2.5 * (1 - sim) + abs(step) / 6.0 + (0.0 if d % 16 == 0 else 0.25 if d % 8 == 0 else 0.6)
                        + 0.5 * abs(over - 0.3 * ring) / max(ring, 0.5) + 0.1 * max(L_end - 8.0, 0))     # a long ending is a long fade-down
                if best is None or cost < best[0]:
                    best = (cost, j, ie, over, sim, step)
        return best

    def judge(y: np.ndarray, ending: str, splice_q: float) -> dict:
        """How well an edit serves the video: is the music there throughout, does it lift on the hit, does it end."""
        m = y[:n_out].mean(axis=1)
        k = len(m) // SR
        lvl = 10 * np.log10((m[: k * SR].reshape(k, SR) ** 2).mean(axis=1) + 1e-12)
        h0 = int(np.ceil(hit)) if hit is not None else 1
        mid = lvl[h0:max(k - 2, h0 + 1)]
        body = float(np.median(mid))
        presence = float((mid >= body - 9).mean())
        lift = float(np.clip((lvl[h0:h0 + 3].mean() - lvl[max(h0 - 3, 0):h0].mean()) / 12, 0, 1)) if hit is not None and h0 >= 1 else 0.5
        end_s = (1.0 if lvl[-4:-1].max() >= body - 8 else 0.35) if ending == "real" else 0.6
        return {"score": round(0.35 * presence + 0.25 * lift + 0.25 * end_s + 0.15 * splice_q, 3), "presence": round(presence, 2), "lift": round(lift, 2),
                "ending": end_s, "profile_db": [round(float(v - body)) for v in lvl]}

    if hit is not None and drops:
        options = []
        for d in drops:
            start = d["t"] - hit
            if start < 0 or start + 2.0 > T:
                continue
            base = {"drop_at": round(hit, 3), "start_in_track": round(float(start), 3), "lift_db": d.get("lift_db")}
            if has_end:
                through = (end_t - start) - duration
                if -0.35 <= through <= ring:
                    y, bt, _ = assemble(start, None, None)
                    options.append((judge(y, "real", 1.0), y, bt, max(min(through + 0.25, 1.2), 0.3) if through > 0.05 else 0.05, start,
                                    {**base, "strategy": "lift placed on the hit; plays through to its own ending, uncut", "ending": "final note rings out"}))
                else:
                    sp = best_splice(start, d["t"] + 2 * f["beat"])
                    if sp:
                        _, j, ie, over, sim, step = sp
                        y, bt, at = assemble(start, j, ie)
                        q = "seamless" if sim >= 0.85 and abs(step) <= 3 else ("good" if sim >= 0.7 and abs(step) <= 6 else "audible")
                        options.append((judge(y, "real", {"seamless": 1.0, "good": 0.7, "audible": 0.3}[q]), y, bt, max(min(over + 0.25, 1.2), 0.3) if over > 0.05 else 0.05, start,
                                        {**base, "strategy": "lift placed on the hit; one bar-line splice into the real ending",
                                         "ending": "final note rings out" + (f", last {over:.1f}s of the decay faded" if over > 0.05 else ""),
                                         "splices": report["splices"] + [{"from": round(float(beats[j]), 3), "to": round(float(beats[ie]), 3), "at_video": round(at, 3),
                                                                           "note_match": round(sim, 2), "level_step_db": round(step, 1), "quality": q}]}))
            if start + duration <= T:
                # no splice: the track simply keeps playing, and leaves on a fade that starts on a beat
                y = x[S(start):S(start) + n_out]
                options.append((judge(y, "fade", 1.0), y, list(beats - start), fade_out, start,
                                {**base, "strategy": "lift placed on the hit; continuous, uncut, fades out under the last shot", "ending": f"{fade_out:.1f}s fade"}))
        if options:
            options.sort(key=lambda o: -o[0]["score"])
            jd, y, bt, fo, start, extra = options[0]
            report.update(extra)
            report["fit"] = jd
            report["considered"] = [{"strategy": o[5]["strategy"], "start_in_track": o[5]["start_in_track"], **{k: o[0][k] for k in ("score", "presence", "lift", "ending")}} for o in options[:6]]
            return finish(y, fade_in if start > 0.05 else 0.01, fo, bt)
        report["note"] = "no edit puts a lift on the hit; fitted to the ending instead"

    if not has_end:
        a_t = min(max(f.get("intro_end", 0) - 2 * f["beat"], 0), max(T - duration, 0))
        report.update(strategy="track has no composed ending: one continuous section with a fade out", start_in_track=round(float(a_t), 3))
        return finish(x[S(a_t):S(a_t) + n_out], fade_in if a_t > 0.05 else 0.01, fade_out, list(beats - a_t))

    # end-aligned: the last `duration` seconds if the opening of that stretch is musical, else opening + ending
    start = end_t - duration
    if start >= 0:
        k = int(np.argmin(np.abs(beats - start)))                 # begin on a beat, absorb the difference in the final decay
        if abs(beats[k] - start) <= ring * 0.5 and beats[k] <= start + 0.3:
            start = float(beats[k])
        report.update(strategy="end of the track, uncut: it finishes on its own last note", start_in_track=round(float(start), 3))
        y, bt, _ = assemble(start, None, None)
        return finish(y, fade_in if start > 0.05 else 0.01, 0.05 if end_t - start <= duration + 0.05 else 0.4, bt)
    report["strategy"] = "track shorter than the video even after looping: padded with silence"
    return finish(x, 0.01, 0.05, list(beats))


def use_music(project: Path, item_id: str, duration: float, hit: float | None = None, name: str | None = None) -> dict:
    from .assets import ledger_add
    it = get(item_id)
    out = project / "assets" / "music" / f"{name or Path(it['path']).stem}.wav"
    rep = fit(LIB / it["path"], out, duration, hit, features=it["features"])
    rel = str(out.relative_to(project))
    ledger_add(project, _ledger_entry(it, rel, f"edited to {duration:.1f}s: {rep['strategy']}"))
    _mark_used(item_id, project.name)
    return {"path": rel, **{k: rep[k] for k in ("strategy", "bpm", "splices", "drop_at", "lift_db", "ending", "note", "fit", "considered") if k in rep}, "beats_file": str(out.with_suffix('.json').relative_to(project)),
            "credit_required": it["attribution_required"], "title": it["title"], "author": it["author"]}


def arrange(project: Path, item_id: str, parts: list[dict], duration: float, name: str = "arranged") -> dict:
    """Lay chosen sections of one track at chosen moments, with silence between them: trailer stops, drops and a
    final hit. parts: [{"from": track_s, "to": track_s, "at": video_s, "fade_in": s, "fade_out": s, "gain_db": 0}].
    A section's `from` is normally a beat with a hit on it; everything it plays stays on the track's own grid."""
    from .assets import ledger_add
    it = get(item_id)
    x = decode(LIB / it["path"], SR)
    beats = np.array(it["features"].get("beats") or [])
    y = np.zeros((int(round(duration * SR)), 2), dtype=np.float32)
    out_beats, sections = [], []
    for p in parts:
        a, b, at = float(p["from"]), min(float(p.get("to", len(x) / SR)), len(x) / SR), float(p["at"])
        pre = min(0.012, a, at)                                  # keep the attack of the hit whole
        c = x[int((a - pre) * SR):int(b * SR)] * 10 ** (float(p.get("gain_db", 0)) / 20)
        fi, fo = max(float(p.get("fade_in", 0)), pre, 0.004), max(float(p.get("fade_out", 0.03)), 0.004)
        k = min(int(fi * SR), len(c)); c[:k] *= np.sin(np.linspace(0, np.pi / 2, k))[:, None]
        k = min(int(fo * SR), len(c)); c[-k:] *= np.cos(np.linspace(0, np.pi / 2, k))[:, None]
        i = int(round((at - pre) * SR))
        c = c[:max(len(y) - i, 0)]
        y[i:i + len(c)] += c
        out_beats += [round(float(t - a + at), 4) for t in beats if a - 0.03 <= t < b]
        sections.append({"track": [round(a, 3), round(b, 3)], "video": [round(at, 3), round(at + b - a, 3)]})
    pk = float(np.abs(y).max())
    if pk > 0.99:
        y *= 0.99 / pk
    out = project / "assets" / "music" / f"{name}.wav"
    write_wav(out, y)
    write_json(out.with_suffix(".json"), {"source": str(it["path"]), "duration": duration, "bpm": it["features"].get("bpm"), "strategy": "arranged sections",
                                          "sections": sections, "beats": sorted(t for t in out_beats if 0 <= t <= duration)})
    rel = str(out.relative_to(project))
    ledger_add(project, _ledger_entry(it, rel, "sections of the recording arranged to picture"))
    _mark_used(item_id, project.name)
    return {"path": rel, "sections": sections, "title": it["title"], "author": it["author"]}


def auto(project: Path, query: str, duration: float, hit: float | None = None, energy: float | None = None, n: int = 5,
         name: str = "bed", fetch: bool = True, vocals: bool = False) -> dict:
    """Choose the music for a video without being told which track: shortlist by brief, fetch more candidates if the
    library is thin, cut every shortlisted track to the video, and keep the edit that serves it best."""
    import tempfile
    short = pick_music(query, energy, None, duration, vocals, n)
    if fetch and len([r for r in short if r["score"] >= 3.0]) < n:
        from .audiosources import find
        try:
            find("music", query, n=min(n, 5), min_dur=max(duration * 0.8, 40))
        except Exception as e:                                   # offline or the site changed: carry on with what is held
            info(f"[library] could not fetch new candidates ({type(e).__name__}); using the library as it is")
        short = pick_music(query, energy, None, duration, vocals, n)
    if not short:
        die("no music available: the library is empty and nothing could be fetched")
    top = max(r["score"] for r in short) or 1.0
    rows = []
    with tempfile.TemporaryDirectory() as td:
        for r in short:
            it = get(r["id"])
            rep = fit(LIB / it["path"], Path(td) / "t.wav", duration, hit, features=it["features"])
            fitq = rep.get("fit", {}).get("score", 0.6 if "uncut" in rep["strategy"] else 0.5)
            rows.append({"id": r["id"], "title": r["title"], "author": r["author"], "brief_match": round(r["score"] / top, 2), "edit": round(fitq, 2),
                         "total": round(0.45 * r["score"] / top + 0.55 * fitq, 3), "strategy": rep["strategy"], "why": r["why"],
                         "fit": {k: v for k, v in rep.get("fit", {}).items() if k != "profile_db"}})
    rows.sort(key=lambda r: -r["total"])
    used = use_music(project, rows[0]["id"], duration, hit, name)
    return {"chosen": rows[0]["id"], "because": f"best combination of brief match ({rows[0]['brief_match']}) and how well it cuts to this video ({rows[0]['edit']})",
            "file": used["path"], "strategy": used["strategy"], "ending": used.get("ending"), "credit_required": used["credit_required"], "ranking": rows}


def use_sfx(project: Path, item_id: str, name: str | None = None, trim: bool = True) -> dict:
    from .assets import ledger_add
    it = get(item_id)
    x = decode(LIB / it["path"], SR)
    f = it["features"]
    if trim and not f.get("silent"):
        a = max(int((f.get("lead_silence", 0) - 0.005) * SR), 0)
        b = min(int((f.get("sound_end", f["duration"]) + 0.08) * SR), len(x))
        x = x[a:b]
        k = min(int(0.004 * SR), len(x))
        x[:k] *= np.linspace(0, 1, k)[:, None]
        k = min(int(0.06 * SR), len(x))
        x[-k:] *= np.linspace(1, 0, k)[:, None]
    # recordings arrive at every level: bring the loudest 50 ms of each to the same reference, so gain_db in the
    # storyboard means the same thing for every effect
    w = int(0.05 * SR)
    m = x.mean(axis=1)
    if len(m) > w:
        loud = float(np.sqrt(np.convolve(m ** 2, np.ones(w) / w, mode="valid").max()))
        g = min(10 ** (-14 / 20) / max(loud, 1e-6), 10 ** (-1 / 20) / max(float(np.abs(x).max()), 1e-6))
        x = x * g
    out = project / "assets" / "sfx" / f"{name or Path(it['path']).stem}.wav"
    write_wav(out, x)
    rel = str(out.relative_to(project))
    ledger_add(project, _ledger_entry(it, rel, "trimmed to the sound" if trim else ""))
    _mark_used(item_id, project.name)
    peak = float(np.argmax(np.convolve(np.abs(x.mean(axis=1)), np.ones(480) / 480, mode="same"))) / SR
    return {"path": rel, "duration": round(len(x) / SR, 3), "loudest_at": round(peak, 3), "title": it["title"]}


def _ledger_entry(it: dict, rel: str, note: str) -> dict:
    return {"file": rel, "id": it["id"], "provider": it["source"], "kind": "audio", "title": it["title"], "author": it["author"],
            "source_url": it["source_url"], "licence": it["licence"], "attribution_required": it["attribution_required"],
            "attribution": it.get("attribution_text") or (f'"{it["title"]}"' + (f' by {it["author"]}' if it["author"] else "") + f' ({it["source_name"]})'),
            "notes": [n for n in [note, "Recorded audio from the local library; licence as stated by the source"] if n],
            "commercial_ok": True, "sha256": it["sha256"], "retrieved": time.strftime("%Y-%m-%dT%H:%M:%S%z")}


def _mark_used(item_id: str, slug: str):
    ix = load()
    for it in ix["items"]:
        if it["id"] == item_id and slug not in it["used_in"]:
            it["used_in"].append(slug)
    save(ix)
