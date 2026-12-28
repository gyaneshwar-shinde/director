"""Audio post: sample-accurate dialogue assembly from the resolved cut list, dialogue clean-up chain,
music ducking, SFX placement, final loudness-normalised master. Stems are kept for re-mixing."""
from __future__ import annotations

import json
import re
import subprocess
from pathlib import Path

import numpy as np
import soundfile as sf
from scipy import signal

from .common import ff, ffmpeg, info, read_json, run, write_json

SR = 48000


def db(x: float) -> float:
    return float(10 ** (x / 20))


def decode(path: Path, sr: int = SR) -> np.ndarray:
    """Any audio/video file -> float32 stereo array at sr."""
    p = subprocess.run([ffmpeg(), "-v", "error", "-nostdin", "-i", str(path), "-vn", "-f", "f32le", "-ac", "2", "-ar", str(sr), "-"],
                       capture_output=True)
    if p.returncode != 0:
        raise RuntimeError(f"decode failed: {path}\n{p.stderr.decode()[-500:]}")
    return np.frombuffer(p.stdout, dtype=np.float32).reshape(-1, 2).copy()


def write_wav(path: Path, data: np.ndarray, sr: int = SR):
    path.parent.mkdir(parents=True, exist_ok=True)
    sf.write(str(path), np.clip(data, -1.0, 1.0), sr, subtype="PCM_24")


def measure(path: Path) -> dict:
    """EBU R128 integrated loudness, loudness range, true peak."""
    p = run([ffmpeg(), "-hide_banner", "-nostdin", "-i", str(path), "-vn", "-af", "ebur128=peak=true", "-f", "null", "-"], check=False)
    tail = p.stderr[p.stderr.rfind("Summary:"):]
    g = lambda pat: (float(m.group(1)) if (m := re.search(pat, tail)) else None)
    return {"lufs": g(r"I:\s*(-?[\d.]+) LUFS"), "lra": g(r"LRA:\s*(-?[\d.]+) LU"), "true_peak": g(r"Peak:\s*(-?[\d.]+) dBFS")}


def loudnorm(src: Path, dst: Path, lufs: float, tp: float, lra: float = 11.0, extra: str = ""):
    """Two-pass loudnorm (measure, then linear gain where possible)."""
    pre = f"{extra}," if extra else ""
    p = run([ffmpeg(), "-hide_banner", "-nostdin", "-i", str(src), "-af",
             f"{pre}loudnorm=I={lufs}:TP={tp}:LRA={lra}:print_format=json", "-f", "null", "-"], check=False)
    m = re.search(r"\{[^{}]*\"input_i\"[^{}]*\}", p.stderr, re.S)
    if not m:
        raise RuntimeError("loudnorm measurement failed\n" + p.stderr[-800:])
    j = json.loads(m.group(0))
    if float(j["input_i"]) < -60:      # effectively silent; nothing to normalise
        ff(["-i", src, "-c:a", "pcm_s24le", "-ar", str(SR), dst])
        return
    af = (f"{pre}loudnorm=I={lufs}:TP={tp}:LRA={lra}:measured_I={j['input_i']}:measured_TP={j['input_tp']}:"
          f"measured_LRA={j['input_lra']}:measured_thresh={j['input_thresh']}:offset={j['target_offset']}:linear=true")
    ff(["-i", src, "-af", af, "-ar", str(SR), "-c:a", "pcm_s24le", dst])


def assemble_dialogue(project: Path, resolved: dict) -> np.ndarray:
    fps = resolved["meta"]["fps"]
    n = int(round(resolved["meta"]["durationInFrames"] / fps * SR))
    out = np.zeros((n, 2), dtype=np.float32)
    pj = read_json(project / "project.json")
    fade = int(resolved["audio"].get("fade", 0.012) * SR)
    for s in resolved["spine"]:
        if s["kind"] != "aroll":
            continue
        wav = pj["sources"][s["src"]].get("wav")
        if not wav:
            continue
        o0 = int(round(s["from"] / fps * SR))
        olen = int(round(s["frames"] / fps * SR))
        s0 = int(round(s["srcIn"] * SR))
        slen = int(round(olen * s["speed"]))
        with sf.SoundFile(str(project / wav)) as f:
            s0c = min(max(s0, 0), f.frames)
            f.seek(s0c)
            chunk = f.read(min(slen, f.frames - s0c), dtype="float32", always_2d=True)
        if chunk.shape[1] == 1:
            chunk = np.repeat(chunk, 2, axis=1)
        if abs(s["speed"] - 1.0) > 1e-3:
            chunk = _retime(chunk, s["speed"])
        chunk = chunk[:olen]
        k = min(fade, len(chunk) // 2)
        if k > 0:
            ramp = np.linspace(0, 1, k, dtype=np.float32)[:, None]
            chunk[:k] *= ramp
            chunk[-k:] *= ramp[::-1]
        end = min(o0 + len(chunk), n)
        out[o0:end] += chunk[: end - o0]
    return out


def _retime(chunk: np.ndarray, speed: float) -> np.ndarray:
    """Pitch-preserving speed change via ffmpeg atempo."""
    p = subprocess.run([ffmpeg(), "-v", "error", "-nostdin", "-f", "f32le", "-ac", "2", "-ar", str(SR), "-i", "-",
                        "-af", f"atempo={speed:.5f}", "-f", "f32le", "-ac", "2", "-ar", str(SR), "-"],
                       input=chunk.astype(np.float32).tobytes(), capture_output=True)
    return np.frombuffer(p.stdout, dtype=np.float32).reshape(-1, 2).copy()


def dialogue_chain(opts: dict, noise_floor_db: float | None) -> str:
    """ffmpeg filter chain for spoken voice. Each stage can be switched off in plan.audio.dialogue."""
    f = [f"highpass=f={opts.get('highpass', 75)}"]
    dn = opts.get("denoise", "auto")
    if dn == "auto":
        dn = "off" if (noise_floor_db is not None and noise_floor_db < -62) else ("strong" if (noise_floor_db or -50) > -45 else "light")
    if dn == "light":
        f.append("afftdn=nr=8:nf=-50:tn=1")
    elif dn == "strong":
        f.append("afftdn=nr=14:nf=-42:tn=1")
    if opts.get("eq", True):
        f += ["equalizer=f=220:t=q:w=1.2:g=-2", "equalizer=f=3800:t=q:w=1.4:g=2.5", "equalizer=f=10000:t=h:w=0.7:g=1.5"]
    if opts.get("compress", True):
        f.append("acompressor=threshold=-21dB:ratio=3:attack=8:release=140:makeup=2.5dB")
    if opts.get("deess", True):
        f.append("deesser=i=0.35:m=0.5:f=0.5")
    f.append("alimiter=limit=0.89:attack=4:release=60")
    return ",".join(f)


def envelope(x: np.ndarray, win: float = 0.03) -> np.ndarray:
    mono = np.abs(x).max(axis=1)
    w = max(int(win * SR), 1)
    pad = (-len(mono)) % w
    blocks = np.pad(mono, (0, pad)).reshape(-1, w)
    rms = np.sqrt((blocks ** 2).mean(axis=1))
    return rms   # one value per `win`


def chain_latency(dry: np.ndarray, wet: np.ndarray, max_ms: float = 120.0) -> int:
    """Samples by which the processed dialogue lags the unprocessed one. ffmpeg's denoiser and limiter
    delay the signal by a few tens of ms without compensating; left alone that is a lip-sync error."""
    a, b = dry.mean(axis=1), wet.mean(axis=1)
    n = min(len(a), len(b))
    if n < SR // 2:
        return 0
    # use the loudest 20 s so silence and tails do not dilute the correlation
    hop = SR
    k = int(np.argmax([np.abs(a[i:i + 20 * SR]).sum() for i in range(0, max(n - 20 * SR, 1), hop)])) * hop
    a, b = a[k:k + 20 * SR], b[k:k + 20 * SR]
    m = min(len(a), len(b))
    size = 1 << int(np.ceil(np.log2(2 * m)))
    xc = np.fft.irfft(np.fft.rfft(b[:m], size) * np.conj(np.fft.rfft(a[:m], size)), size)
    mx = int(max_ms / 1000 * SR)
    lags = np.concatenate([np.arange(0, mx + 1), np.arange(-mx, 0)])
    vals = np.concatenate([xc[:mx + 1], xc[-mx:]])
    return int(lags[int(np.argmax(vals))])


# How present the music is. `under` = QA's accepted range for speech over music while someone is talking, in dB.
#   subtle    music is felt more than heard (interviews, tutorials)
#   balanced  the default: clearly audible under the voice, comes forward in every gap
#   trailer   music leads; it matches the voice in the gaps and only just makes room for words
BALANCE = {
    "subtle": {"mix": {"music_bed_db": -9.0, "duck_db": -7.0, "carve_db": -5.0, "ride_db": 9.0}, "under": (14, 30)},
    "balanced": {"mix": {"music_bed_db": -4.5, "duck_db": -6.0, "carve_db": -5.0, "ride_db": 7.0}, "under": (9, 18)},
    "trailer": {"mix": {"music_bed_db": 1.0, "duck_db": -9.0, "carve_db": -5.0, "ride_db": 0.0}, "under": (6, 14)},
}
DEFAULT_BALANCE = "balanced"


def _lufs(x: np.ndarray) -> float | None:
    """Integrated loudness of an array (EBU R128 via ffmpeg)."""
    import tempfile
    with tempfile.NamedTemporaryFile(suffix=".wav", delete=False) as tf:
        tmp = Path(tf.name)
    try:
        write_wav(tmp, x)
        return measure(tmp).get("lufs")
    finally:
        tmp.unlink(missing_ok=True)


def duck_gain(dialogue: np.ndarray, n: int, depth_db: float = -11.0, thresh_db: float = -38.0, attack: float = 0.12,
              release: float = 0.55, lookahead: float = 0.10, win: float = 0.03) -> np.ndarray:
    """Per-sample music gain that drops while speech is present and recovers in the gaps."""
    env = envelope(dialogue, win)
    speech = (env > db(thresh_db)).astype(np.float32)
    hold = max(int(0.25 / win), 1)       # bridge short gaps between words
    k = np.ones(hold, dtype=np.float32)
    speech = (np.convolve(speech, k, mode="same") > 0).astype(np.float32)
    la = int(lookahead / win)
    if la:
        speech = np.concatenate([speech[la:], np.repeat(speech[-1:], la)])
    g = np.zeros_like(speech)
    a_coef, r_coef = np.exp(-win / attack), np.exp(-win / release)
    cur = 0.0
    for i, s in enumerate(speech):
        coef = a_coef if s > cur else r_coef
        cur = coef * cur + (1 - coef) * s
        g[i] = cur
    gain_db = g * depth_db
    lin = 10 ** (gain_db / 20)
    full = np.interp(np.arange(n), np.arange(len(lin)) * int(win * SR), lin).astype(np.float32)
    return full[:, None]


def _place(dst: np.ndarray, clip: np.ndarray, at: float):
    o0 = int(round(at * SR))
    if o0 < 0:
        clip, o0 = clip[-o0:], 0
    end = min(o0 + len(clip), len(dst))
    if end > o0:
        dst[o0:end] += clip[: end - o0]


def _fades(clip: np.ndarray, fin: float, fout: float) -> np.ndarray:
    a, b = min(int(fin * SR), len(clip) // 2), min(int(fout * SR), len(clip) // 2)
    if a > 0:
        clip[:a] *= np.linspace(0, 1, a, dtype=np.float32)[:, None] ** 1.5
    if b > 0:
        clip[-b:] *= np.linspace(1, 0, b, dtype=np.float32)[:, None] ** 1.5
    return clip


def build(project: Path, resolved: dict) -> dict:
    """Render the full soundtrack for a resolved plan. Returns stem paths and measurements."""
    mixdir = project / "work" / "mix"
    mixdir.mkdir(parents=True, exist_ok=True)
    meta = resolved["meta"]
    n = int(round(meta["durationInFrames"] / meta["fps"] * SR))
    aud = resolved["audio"]
    fitted_any = any((project / m["path"]).with_suffix(".json").exists() for m in aud.get("music", []))
    bal = BALANCE[aud.get("mix", {}).get("balance", DEFAULT_BALANCE)]
    mixo = {"dialogue_lufs": -16.0, "music_gain_db": -19.0, "sfx_gain_db": -8.0, **bal["mix"],
            **({} if fitted_any else {"duck_db": -10.0}), **aud.get("mix", {})}
    from .common import platforms
    preset = platforms()[meta["platform"]]
    target, tp = float(mixo.get("lufs", preset["lufs"])), float(mixo.get("true_peak", preset["true_peak"]))

    # 1. dialogue
    raw = assemble_dialogue(project, resolved)
    has_dialogue = bool(np.abs(raw).max() > 1e-4)
    write_wav(mixdir / "dialogue_raw.wav", raw)
    dpath = mixdir / "dialogue.wav"
    if has_dialogue:
        env = envelope(raw)
        nz = env[env > 1e-6]
        floor = 20 * np.log10(np.percentile(nz, 8) + 1e-9) if len(nz) else -90.0
        chain = dialogue_chain(aud.get("dialogue", {}), float(floor))
        loudnorm(mixdir / "dialogue_raw.wav", dpath, mixo["dialogue_lufs"], -2.0, lra=9, extra=chain)
        dialogue = decode(dpath)
        lag = chain_latency(raw, dialogue)
        if lag:
            dialogue = dialogue[lag:] if lag > 0 else np.pad(dialogue, ((-lag, 0), (0, 0)))
        dialogue = dialogue[:n]
        if len(dialogue) < n:
            dialogue = np.pad(dialogue, ((0, n - len(dialogue)), (0, 0)))
        if lag:
            write_wav(dpath, dialogue)
        info(f"[audio] dialogue: noise floor ~{floor:.0f} dBFS, chain: {chain}; filter latency removed: {lag / SR * 1000:.1f} ms")
    else:
        dialogue = raw
        write_wav(dpath, dialogue)

    # 2. music
    music = np.zeros((n, 2), dtype=np.float32)
    for m in aud.get("music", []):
        clip = decode(project / m["path"])
        start = float(m.get("offset", 0))
        clip = clip[int(start * SR):]
        need = int((m["until"] - m["at"]) * SR)
        if need <= 0 or len(clip) == 0:
            continue
        if len(clip) < need and m.get("loop", True):
            xf = int(min(1.5, len(clip) / SR / 4) * SR)      # crossfaded loop
            parts = [clip]
            while sum(len(p) for p in parts) - xf * (len(parts) - 1) < need:
                parts.append(clip)
            outc = parts[0].copy()
            for p_ in parts[1:]:
                ramp = np.linspace(0, 1, xf, dtype=np.float32)[:, None]
                outc[-xf:] = outc[-xf:] * (1 - ramp) + p_[:xf] * ramp
                outc = np.concatenate([outc, p_[xf:]])
            clip = outc
        clip = clip[:max(min(need, n - int(round(m["at"] * SR))), 0)].copy()          # never past the last video sample
        if not len(clip):
            continue
        side = Path(str(project / m["path"])).with_suffix(".json")
        fitted = side.exists() and "strategy" in read_json(side, default={})
        if m.get("normalise", fitted):
            # recorded tracks arrive mastered anywhere from -7 to -22 LUFS: bring each to the dialogue level first,
            # so gain_db always means "this far under the voice"
            cur = _lufs(clip)
            if cur is not None:
                clip *= db(float(mixo["dialogue_lufs"]) - cur)
            gain = float(m.get("gain_db", mixo["music_bed_db"]))
            ride = float(m.get("ride_db", mixo["ride_db"]))
            if ride > 0 and len(clip) > 6 * SR:
                # ride the fader like a mixer would: lift quiet passages towards the track's usual level (slowly, and
                # only part of the way) so a soft intro or outro does not disappear under the voice
                hop = SR // 4
                mono = clip.mean(axis=1)
                k = len(mono) // hop
                e = (mono[: k * hop].reshape(k, hop) ** 2).mean(axis=1)
                e = np.convolve(np.pad(e, 4, mode="edge"), np.ones(9) / 9, mode="valid")          # ~2 s, centred
                edb = 10 * np.log10(e + 1e-12)
                ref = float(np.percentile(edb, 70))
                gdb = np.clip(0.65 * (ref - edb), -2.0, ride)
                gdb = np.convolve(np.pad(gdb, 3, mode="edge"), np.hanning(9)[1:-1] / np.hanning(9)[1:-1].sum(), mode="valid")
                clip *= (10 ** (np.interp(np.arange(len(clip)), (np.arange(k) + 0.5) * hop, gdb) / 20))[:, None].astype(np.float32)
        else:
            gain = float(m.get("gain_db", mixo["music_gain_db"]))
        clip *= db(gain)
        # a fitted track already starts and ends where it should; only guard against clicks
        clip = _fades(clip, float(m.get("fade_in", 0.02 if fitted else 0.6)), float(m.get("fade_out", 0.03 if fitted else 1.8)))
        if m.get("duck", True) and has_dialogue:
            o0 = int(round(m["at"] * SR))
            depth = float(m.get("duck_db", mixo["duck_db"]))
            carve = float(m.get("carve_db", mixo["carve_db"] if fitted else 0.0))
            g = duck_gain(dialogue, n, depth_db=depth)[o0:o0 + len(clip)]
            if carve < 0 and len(clip) > SR:
                # while the voice is present, take extra out of the band the voice lives in (250 Hz - 4 kHz) and less
                # from the rest: the track keeps its bass and air, the words stay clear
                sos = signal.butter(2, [250, 4000], btype="bandpass", fs=SR, output="sos")
                mid = signal.sosfiltfilt(sos, clip, axis=0).astype(np.float32)
                rest = clip - mid
                gm = duck_gain(dialogue, n, depth_db=depth + carve)[o0:o0 + len(clip)]
                clip = rest * g + mid * gm
            else:
                clip *= g
        _place(music, clip, m["at"])

    # 3. sound effects
    sfx = np.zeros((n, 2), dtype=np.float32)
    for s in aud.get("sfx", []):
        clip = decode(project / s["path"]) * db(float(s.get("gain_db", mixo["sfx_gain_db"])))
        if s.get("reverse"):                                   # a recorded riser played backwards is a downlifter
            clip = clip[::-1].copy()
        if "dur" in s:
            clip = _fades(clip[: int(float(s["dur"]) * SR)].copy(), 0.0, min(0.15, float(s["dur"]) / 3))
        # 'peak' alignment: place so the sound's loudest moment lands on the anchor (whoosh/riser into a cut)
        at = s["at"]
        if s.get("align") == "peak" and len(clip):
            e = envelope(clip, 0.01)
            at -= float(np.argmax(e)) * 0.01
        elif s.get("align") == "end":
            at -= len(clip) / SR
        _place(sfx, clip, at)

    # 4. deliberate silence: the music (and, unless kept, the effects) drops out for a beat so the next moment lands
    for z in aud.get("silence", []):
        i0, i1, fd = int(z["at"] * SR), int((z["at"] + z["dur"]) * SR), max(int(z.get("fade", 0.06) * SR), 1)
        g = np.ones(n, dtype=np.float32)
        g[max(i0, 0):min(i1, n)] = 0.0
        a0, a1 = max(i0 - fd, 0), max(i0, 0)
        g[a0:a1] = np.linspace(1, 0, a1 - a0, dtype=np.float32)
        b0, b1 = min(i1, n), min(i1 + fd, n)
        g[b0:b1] = np.linspace(0, 1, b1 - b0, dtype=np.float32)
        music *= g[:, None]
        if not z.get("keep_sfx"):
            sfx *= g[:, None]

    write_wav(mixdir / "music.wav", music)
    write_wav(mixdir / "sfx.wav", sfx)
    pre = dialogue + music + sfx
    peak = float(np.abs(pre).max())
    if peak > 0.98:
        pre *= 0.98 / peak
    write_wav(mixdir / "premaster.wav", pre)
    final = mixdir / "final.wav"
    loudnorm(mixdir / "premaster.wav", final, target, tp)
    # guarantee exact length (loudnorm can change length by a few samples)
    fin = decode(final)
    if len(fin) != n:
        fin = fin[:n] if len(fin) > n else np.pad(fin, ((0, n - len(fin)), (0, 0)))
        write_wav(final, fin)
    res = {"final": str(final), "stems": {k: str(mixdir / f"{k}.wav") for k in ("dialogue", "music", "sfx")},
           "measured": measure(final), "target_lufs": target, "target_tp": tp,
           "dialogue": measure(dpath) if has_dialogue else None,
           "music": measure(mixdir / "music.wav") if aud.get("music") else None}
    write_json(mixdir / "mix.json", res)
    info(f"[audio] master: {res['measured']} (target {target} LUFS, TP {tp})")
    return res
