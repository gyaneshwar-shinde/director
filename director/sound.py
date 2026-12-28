"""Original, licence-free audio made in code: a sound-effects synthesiser (whooshes, risers, impacts, ...),
a generative music bed, and tempo / beat analysis for cutting to music."""
from __future__ import annotations

from pathlib import Path

import numpy as np
from scipy import signal

from .audio import SR, decode, write_wav


def _rng(seed: int):
    return np.random.default_rng(seed)


def _env(n: int, a: float, d: float, curve: float = 2.0) -> np.ndarray:
    """Attack/decay envelope; a, d are fractions of the length."""
    na = max(int(n * a), 1)
    nd = max(n - na, 1)
    return np.concatenate([np.linspace(0, 1, na) ** (1 / curve), np.linspace(1, 0, nd) ** curve])[:n]


def _sweep_filter(x: np.ndarray, f0: float, f1: float, q: float = 1.2, kind: str = "band") -> np.ndarray:
    """Time-varying state-variable filter (cutoff glides f0 -> f1)."""
    n = len(x)
    f = np.geomspace(f0, f1, n)
    g = 2 * np.sin(np.pi * np.minimum(f, SR / 6.5) / SR)
    low = band = 0.0
    out = np.empty(n)
    damp = 1.0 / q
    for i in range(n):
        low += g[i] * band
        high = x[i] - low - damp * band
        band += g[i] * high
        out[i] = band if kind == "band" else (low if kind == "low" else high)
    return out


def _reverb(x: np.ndarray, seconds: float = 1.2, mix: float = 0.3, seed: int = 7) -> np.ndarray:
    n = int(seconds * SR)
    r = _rng(seed)
    ir = r.standard_normal((n, 2)) * np.exp(-np.linspace(0, 6.5, n))[:, None]
    ir = signal.sosfilt(signal.butter(2, [180, 7000], "band", fs=SR, output="sos"), ir, axis=0)
    wet = np.stack([signal.fftconvolve(x[:, c], ir[:, c]) for c in range(2)], axis=1)
    wet /= (np.abs(wet).max() + 1e-9)
    dry = np.pad(x, ((0, n - 1), (0, 0)))
    return dry * (1 - mix) + wet * mix * np.abs(x).max()


def _stereo(mono: np.ndarray, width: float = 0.0, seed: int = 3) -> np.ndarray:
    if width <= 0:
        return np.stack([mono, mono], axis=1)
    d = int(width * 0.012 * SR)
    return np.stack([mono, np.concatenate([np.zeros(d), mono[: len(mono) - d]])], axis=1)


def _norm(x: np.ndarray, peak: float = 0.89) -> np.ndarray:
    return (x / (np.abs(x).max() + 1e-9) * peak).astype(np.float32)


def whoosh(dur=0.55, f0=250, f1=5200, seed=1, reverse=False):
    n = int(dur * SR)
    noise = _rng(seed).standard_normal(n)
    up = _sweep_filter(noise, f0, f1, q=1.6)
    body = up * _env(n, 0.55, 0.45, 2.2)
    pan = np.linspace(-0.7, 0.7, n)
    st = np.stack([body * np.sqrt((1 - pan) / 2), body * np.sqrt((1 + pan) / 2)], axis=1)
    if reverse:
        st = st[::-1]
    return _norm(_reverb(st, 0.5, 0.18, seed))


def riser(dur=2.0, seed=2):
    n = int(dur * SR)
    t = np.arange(n) / SR
    noise = _sweep_filter(_rng(seed).standard_normal(n), 300, 9000, q=2.5) * 0.7
    ph = 2 * np.pi * np.cumsum(np.geomspace(110, 880, n)) / SR
    tone = (np.sin(ph) + 0.5 * np.sin(2.01 * ph)) * 0.35
    trem = 1 + 0.25 * np.sin(2 * np.pi * np.geomspace(4, 22, n) * t)
    x = (noise + tone) * trem * (np.linspace(0, 1, n) ** 2.4)
    x[-int(0.012 * SR):] *= np.linspace(1, 0, int(0.012 * SR))
    return _norm(_stereo(x, 0.6))


def impact(dur=1.6, seed=3, pitch=58):
    n = int(dur * SR)
    t = np.arange(n) / SR
    f = pitch * (1 + 2.2 * np.exp(-t * 26))
    sub = np.sin(2 * np.pi * np.cumsum(f) / SR) * np.exp(-t * 3.6)
    click = _rng(seed).standard_normal(n) * np.exp(-t * 55)
    click = signal.sosfilt(signal.butter(2, [900, 9000], "band", fs=SR, output="sos"), click) * 0.55
    crunch = np.tanh((sub + click) * 2.2)
    return _norm(_reverb(_stereo(crunch), 1.6, 0.28, seed))


def sub_drop(dur=1.2):
    n = int(dur * SR)
    t = np.arange(n) / SR
    f = np.geomspace(120, 32, n)
    x = np.sin(2 * np.pi * np.cumsum(f) / SR) * _env(n, 0.02, 0.98, 1.6)
    return _norm(_stereo(np.tanh(x * 1.6)))


def pop(dur=0.12, pitch=620):
    n = int(dur * SR)
    t = np.arange(n) / SR
    f = pitch * (1 + 1.4 * np.exp(-t * 60))
    return _norm(_stereo(np.sin(2 * np.pi * np.cumsum(f) / SR) * np.exp(-t * 42)), 0.7)


def click(dur=0.05, seed=4):
    n = int(dur * SR)
    t = np.arange(n) / SR
    x = _rng(seed).standard_normal(n) * np.exp(-t * 220)
    x = signal.sosfilt(signal.butter(2, [1800, 9000], "band", fs=SR, output="sos"), x)
    return _norm(_stereo(x), 0.6)


def tick(dur=0.08, pitch=1900):
    n = int(dur * SR)
    t = np.arange(n) / SR
    return _norm(_stereo((np.sin(2 * np.pi * pitch * t) + 0.4 * np.sin(2 * np.pi * pitch * 2.7 * t)) * np.exp(-t * 90)), 0.5)


def shimmer(dur=1.4, base=1320, seed=5):
    n = int(dur * SR)
    t = np.arange(n) / SR
    x = sum(np.sin(2 * np.pi * base * r * t + ph) * np.exp(-t * (2.5 + k)) / (k + 1)
            for k, (r, ph) in enumerate([(1, 0), (1.5, 1), (2, 2), (2.5, 0.5), (3.01, 1.3)]))
    return _norm(_reverb(_stereo(x, 0.5), 1.8, 0.45, seed), 0.6)


def glitch(dur=0.35, seed=6):
    n = int(dur * SR)
    r = _rng(seed)
    x = np.zeros(n)
    i = 0
    while i < n:
        ln = int(r.uniform(0.008, 0.05) * SR)
        f = r.choice([220, 440, 880, 1760, 3520])
        seg = np.sign(np.sin(2 * np.pi * f * np.arange(ln) / SR)) * r.uniform(0.2, 1) if r.random() > 0.35 else r.standard_normal(ln) * 0.6
        x[i:i + ln] = seg[: max(min(ln, n - i), 0)]
        i += ln + int(r.uniform(0, 0.02) * SR)
    return _norm(_stereo(x * _env(n, 0.02, 0.98, 1.2), 0.4), 0.55)


def swell(dur=2.5, root=110.0, seed=8):
    """Soft tonal pad swell for emotional beats."""
    n = int(dur * SR)
    t = np.arange(n) / SR
    x = sum(np.sin(2 * np.pi * root * r * t * (1 + 0.002 * k)) / (1 + k * 0.6) for k, r in enumerate([1, 1.5, 2, 2.52, 3]))
    x *= _env(n, 0.6, 0.4, 1.8)
    return _norm(_reverb(_stereo(x, 0.7), 2.0, 0.5, seed), 0.6)


def typing(dur=1.0, rate=11, seed=9):
    n = int(dur * SR)
    r = _rng(seed)
    x = np.zeros((n, 2), dtype=np.float32)
    t = 0.0
    while t < dur - 0.06:
        c = click(0.045, seed=int(r.integers(1, 1e6))) * r.uniform(0.5, 1.0)
        o = int(t * SR)
        x[o:o + len(c)] += c[: n - o]
        t += r.uniform(0.6, 1.4) / rate
    return _norm(x, 0.55)


def heartbeat(dur=1.0):
    a, b = impact(0.35, pitch=48), impact(0.35, pitch=42)
    n = int(dur * SR)
    x = np.zeros((n, 2), dtype=np.float32)
    x[: min(len(a), n)] += a[:n] * 0.9
    o = int(0.28 * SR)
    x[o:o + len(b)] += b[: n - o] * 0.7
    return _norm(x, 0.8)


SFX = {"whoosh": whoosh, "whoosh_rev": lambda **k: whoosh(reverse=True, **k), "riser": riser, "impact": impact,
       "sub_drop": sub_drop, "pop": pop, "click": click, "tick": tick, "shimmer": shimmer, "glitch": glitch,
       "swell": swell, "typing": typing, "heartbeat": heartbeat}


def make_sfx(kind: str, out: Path, **params) -> Path:
    if kind not in SFX:
        raise SystemExit(f"unknown sfx '{kind}'. Options: {', '.join(SFX)}")
    write_wav(out, SFX[kind](**params))
    return out


# ---- generative music bed ------------------------------------------------------------------------------

SCALES = {"minor": [0, 2, 3, 5, 7, 8, 10], "major": [0, 2, 4, 5, 7, 9, 11], "dorian": [0, 2, 3, 5, 7, 9, 10],
          "lydian": [0, 2, 4, 6, 7, 9, 11], "phrygian": [0, 1, 3, 5, 7, 8, 10]}
MOODS = {
    "documentary": {"scale": "minor", "prog": [0, 5, 3, 4], "bpm": 84, "pulse": 0.5, "drums": 0.0, "bright": 0.35, "arp": 0.25},
    "tension":     {"scale": "phrygian", "prog": [0, 1, 0, 6], "bpm": 96, "pulse": 0.9, "drums": 0.35, "bright": 0.3, "arp": 0.0},
    "uplifting":   {"scale": "major", "prog": [0, 4, 5, 3], "bpm": 108, "pulse": 0.6, "drums": 0.5, "bright": 0.6, "arp": 0.6},
    "tech":        {"scale": "dorian", "prog": [0, 3, 6, 4], "bpm": 118, "pulse": 0.8, "drums": 0.6, "bright": 0.5, "arp": 0.8},
    "ambient":     {"scale": "lydian", "prog": [0, 4, 1, 5], "bpm": 70, "pulse": 0.0, "drums": 0.0, "bright": 0.4, "arp": 0.15},
    "corporate":   {"scale": "major", "prog": [0, 5, 3, 4], "bpm": 100, "pulse": 0.5, "drums": 0.3, "bright": 0.5, "arp": 0.5},
    "mystery":     {"scale": "minor", "prog": [0, 6, 5, 4], "bpm": 78, "pulse": 0.35, "drums": 0.0, "bright": 0.25, "arp": 0.35},
}


def _hz(midi: float) -> float:
    return 440.0 * 2 ** ((midi - 69) / 12)


def _saw(f: float, n: int, detune: float, r) -> np.ndarray:
    t = np.arange(n) / SR
    out = np.zeros(n)
    for d in (-detune, 0, detune):
        ph = (f * (1 + d) * t + r.random()) % 1.0
        out += 2 * ph - 1
    return out / 3


def music_bed(out: Path, mood: str = "documentary", dur: float = 60.0, bpm: float | None = None, key: int = 57,
              seed: int = 11, intensity: float = 1.0) -> dict:
    """Render an original instrumental bed: pad chords + bass + optional pulse, arpeggio and soft drums.
    Deterministic for a given seed. Returns tempo metadata (beat grid) for cutting on the beat."""
    cfg = {**MOODS.get(mood, MOODS["documentary"])}
    bpm = bpm or cfg["bpm"]
    r = _rng(seed)
    beat = 60.0 / bpm
    bar = beat * 4
    n = int(dur * SR)
    scale = SCALES[cfg["scale"]]
    deg = lambda d, octv=0: key + scale[d % 7] + 12 * (d // 7 + octv)
    pad, bass, arp, drums = (np.zeros(n) for _ in range(4))
    nbars = int(np.ceil(dur / bar))
    for b in range(nbars):
        root = cfg["prog"][b % len(cfg["prog"])]
        o = int(b * bar * SR)
        ln = min(int(bar * SR * 1.12), n - o)
        if ln <= 0:
            break
        env = _env(ln, 0.22, 0.78, 1.4)
        chord = sum(_saw(_hz(deg(root + iv)), ln, 0.0035, r) for iv in (0, 2, 4, 7 if b % 2 else 4))
        pad[o:o + ln] += chord * env * 0.2
        bn = np.sin(2 * np.pi * _hz(deg(root, -2)) * np.arange(ln) / SR)
        if cfg["pulse"] > 0:
            gate = (np.sin(2 * np.pi * (2 / beat) * np.arange(ln) / SR - np.pi / 2) * 0.5 + 0.5) ** 3
            bn *= (1 - cfg["pulse"]) + cfg["pulse"] * gate
        bass[o:o + ln] += bn * env * 0.5
        if cfg["arp"] > 0:
            steps = 8
            for s in range(steps):
                if r.random() > 0.55 + 0.4 * cfg["arp"] and s % 2:
                    continue
                note = deg(root + [0, 2, 4, 7, 4, 2, 9, 4][s], 1)
                so = o + int(s * bar / steps * SR)
                sl = min(int(0.42 * SR), n - so)
                if sl <= 0:
                    continue
                tt = np.arange(sl) / SR
                arp[so:so + sl] += (np.sin(2 * np.pi * _hz(note) * tt) + 0.3 * np.sin(4 * np.pi * _hz(note) * tt)) * np.exp(-tt * 7) * 0.16 * cfg["arp"]
        if cfg["drums"] > 0:
            for q in range(4):
                ko = o + int(q * beat * SR)
                kl = min(int(0.3 * SR), n - ko)
                if kl > 0 and (q % 2 == 0 or cfg["drums"] > 0.45):
                    tt = np.arange(kl) / SR
                    drums[ko:ko + kl] += np.sin(2 * np.pi * np.cumsum(48 * (1 + 2.5 * np.exp(-tt * 38))) / SR) * np.exp(-tt * 13) * 0.75 * cfg["drums"]
                ho = ko + int(beat / 2 * SR)
                hl = min(int(0.06 * SR), n - ho)
                if hl > 0:
                    drums[ho:ho + hl] += r.standard_normal(hl) * np.exp(-np.arange(hl) / SR * 85) * 0.1 * cfg["drums"]
    cutoff = 500 + 3800 * cfg["bright"]
    pad = signal.sosfilt(signal.butter(2, cutoff, "low", fs=SR, output="sos"), pad)
    lfo = 1 + 0.12 * np.sin(2 * np.pi * 0.07 * np.arange(n) / SR)
    pad_st = _stereo(pad * lfo, 0.9)
    hat = signal.sosfilt(signal.butter(2, 6000, "high", fs=SR, output="sos"), drums)
    mix = pad_st + _stereo(bass)[:n] * 0.9 + _stereo(arp, 0.5)[:n] + _stereo(drums - hat * 0.5)[:n]
    mix = _reverb(mix, 2.2, 0.3, seed)[:n]
    # slow build so the bed has an arc rather than a loop feel
    arc = 0.72 + 0.28 * np.clip(np.arange(n) / max(n * 0.7, 1), 0, 1) * intensity
    mix *= arc[:, None]
    f = int(min(2.5, dur / 5) * SR)
    mix[:f] *= np.linspace(0, 1, f)[:, None]
    mix[-f:] *= np.linspace(1, 0, f)[:, None]
    write_wav(out, _norm(np.tanh(mix * 1.4), 0.8))
    beats = [round(i * beat, 4) for i in range(int(dur / beat) + 1)]
    return {"path": str(out), "mood": mood, "bpm": bpm, "beat": beat, "bar": bar, "beats": beats, "key_midi": key,
            "seed": seed, "licence": "Original work generated by DIRECTOR (no third-party rights)"}


# ---- tempo / beat analysis -----------------------------------------------------------------------------

def beats(path: Path) -> dict:
    """Estimate tempo and beat times of a music file (spectral-flux onsets + autocorrelation)."""
    x = decode(path, 22050).mean(axis=1)
    sr, hop, win = 22050, 512, 2048
    f, t, S = signal.stft(x, sr, nperseg=win, noverlap=win - hop, padded=False)
    mag = np.log1p(40 * np.abs(S))
    flux = np.maximum(np.diff(mag, axis=1), 0).sum(axis=0)
    flux = flux - signal.medfilt(flux, 31)
    flux = np.maximum(flux, 0)
    flux /= flux.max() + 1e-9
    fr = sr / hop
    ac = signal.correlate(flux, flux, mode="full")[len(flux) - 1:]
    lo, hi = int(fr * 60 / 180), int(fr * 60 / 60)
    lags = np.arange(lo, min(hi, len(ac) - 1))
    if len(lags) == 0:
        return {"bpm": None, "beats": [], "onsets": []}
    prior = np.exp(-0.5 * (np.log2((60 * fr / lags) / 110) / 0.9) ** 2)     # mild preference near 110 bpm
    lag = int(lags[np.argmax(ac[lags] * prior)])
    bpm = 60 * fr / lag
    # phase: comb that best matches the onset envelope
    best_o, best_v = 0, -1.0
    for o in range(lag):
        v = flux[o::lag].sum()
        if v > best_v:
            best_o, best_v = o, v
    bt = [round(float(i / fr), 3) for i in range(best_o, len(flux), lag)]
    peaks, _ = signal.find_peaks(flux, height=0.25, distance=int(fr * 0.12))
    return {"bpm": round(float(bpm), 1), "beat": round(60 / bpm, 4), "beats": bt,
            "onsets": [round(float(p / fr), 3) for p in peaks], "duration": round(len(x) / sr, 2)}
