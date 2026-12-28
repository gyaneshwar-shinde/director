"""Quality assurance of a finished render. Finishing a render is not the same as producing a good video:
this measures what can be measured (delivery specs, loudness, sync, dead air, caption fit, licensing,
fact backing) and produces timestamped contact sheets for the agent's own visual review."""
from __future__ import annotations

import re
from difflib import SequenceMatcher
from pathlib import Path

import numpy as np

from .common import ff, ffmpeg, fmt_time, info, media_info, platforms, read_json, run, write_json


class Report:
    def __init__(self):
        self.checks: list[dict] = []

    def add(self, cid: str, level: str, msg: str, **data):
        self.checks.append({"id": cid, "level": level, "msg": msg, **({"data": data} if data else {})})

    def verdict(self) -> str:
        lv = {c["level"] for c in self.checks}
        return "FAIL" if "FAIL" in lv else ("WARN" if "WARN" in lv else "PASS")


def _latest(project: Path) -> Path | None:
    c = [p for p in (project / "renders").glob("*.mp4") if not p.name.endswith(".video.mp4")]
    full = [p for p in c if "_draft" not in p.name]
    c = full or c
    return max(c, key=lambda p: p.stat().st_mtime) if c else None


def _norm(s: str) -> list[str]:
    return re.sub(r"[^\w\u0900-\u097F' ]+", " ", s.lower()).split()


def _detect(path: Path, vf: str | None, af: str | None, pattern: str) -> list[tuple]:
    args = [ffmpeg(), "-hide_banner", "-nostdin", "-i", str(path)]
    if vf: args += ["-vf", vf, "-an"]
    if af: args += ["-af", af, "-vn"]
    p = run(args + ["-f", "null", "-"], check=False)
    return re.findall(pattern, p.stderr)


def _sheet(video: Path, out: Path, times: list[float], cols: int = 6, tile_w: int = 300, label: bool = True) -> Path | None:
    """Contact sheet of exact frames at given times, each stamped with its timecode."""
    if not times:
        return None
    tmp = out.parent / f".{out.stem}_frames"
    tmp.mkdir(parents=True, exist_ok=True)
    for i, t in enumerate(times):
        txt = fmt_time(t).replace(":", "\\:")
        vf = f"scale={tile_w}:-2" + (f",drawtext=text='{txt}':x=6:y=6:fontsize=20:fontcolor=white:box=1:boxcolor=black@0.65:boxborderw=4" if label else "")
        ff(["-ss", f"{max(t, 0):.3f}", "-i", video, "-frames:v", "1", "-vf", vf, "-q:v", "3", tmp / f"{i:04d}.jpg"], check=False)
    n = len(list(tmp.glob("*.jpg")))
    if n == 0:
        return None
    rows = -(-n // cols)
    ff(["-framerate", "1", "-i", tmp / "%04d.jpg", "-vf", f"tile={cols}x{rows}:padding=4:color=0x202020", "-frames:v", "1", "-q:v", "3", out], check=False)
    for f in tmp.glob("*.jpg"):
        f.unlink()
    tmp.rmdir()
    return out if out.exists() else None


def qa(project: Path, render: str | None = None, transcribe_check: bool = True) -> dict:
    video = Path(render) if render else _latest(project)
    if not video or not video.exists():
        raise SystemExit("no render found; run: director render")
    name = video.stem
    rpath = video.with_name(f"{name}.resolved.json")
    r = read_json(rpath if rpath.exists() else project / "plan" / "resolved.json")
    meta = r["meta"]
    fps = meta["fps"]
    preset = platforms()[meta["platform"]]
    outdir = project / "qa" / name
    outdir.mkdir(parents=True, exist_ok=True)
    rep = Report()
    mi = media_info(video)
    draft = "_draft" in name

    # 1. delivery specs
    exp_w, exp_h = (meta["width"] // 2, meta["height"] // 2) if draft else (meta["width"], meta["height"])
    if (mi.get("width"), mi.get("height")) == (exp_w, exp_h):
        rep.add("resolution", "WARN" if draft else "PASS", f"{mi['width']}x{mi['height']}" + (" (draft render, not deliverable)" if draft else ""))
    else:
        rep.add("resolution", "FAIL", f"is {mi.get('width')}x{mi.get('height')}, expected {exp_w}x{exp_h}")
    rep.add("fps", "PASS" if abs(mi.get("fps", 0) - fps) < 0.01 else "FAIL", f"{mi.get('fps')} fps (expected {fps:g})")
    ok_codec = mi.get("vcodec") == "h264" and mi.get("pix_fmt") == "yuv420p"
    rep.add("codec", "PASS" if ok_codec else "FAIL", f"video {mi.get('vcodec')}/{mi.get('pix_fmt')}, audio {mi.get('acodec')} {mi.get('sample_rate')}Hz {mi.get('channels')}ch")
    if not mi.get("has_audio"):
        rep.add("audio_stream", "FAIL", "no audio stream")
    d_err = abs(mi["duration"] - meta["duration"])
    rep.add("duration_match", "PASS" if d_err < 0.12 else "FAIL", f"file {mi['duration']:.2f}s vs plan {meta['duration']:.2f}s")
    tgt = meta.get("target_duration")
    if tgt:
        delta = meta["duration"] - tgt
        tol = max(2.0, tgt * 0.07)
        rep.add("target_duration", "PASS" if abs(delta) <= tol else "WARN", f"{meta['duration']:.1f}s vs requested {tgt}s ({delta:+.1f}s)")
    if meta["duration"] > preset["max_duration"]:
        rep.add("platform_limit", "FAIL", f"{meta['duration']:.0f}s exceeds {preset['label']} limit {preset['max_duration']}s")

    # 2. loudness
    from .audio import SR, decode, envelope, measure
    if mi.get("has_audio"):
        m = measure(video)
        target, tp = preset["lufs"], preset["true_peak"]
        if m["lufs"] is not None:
            dl = abs(m["lufs"] - target)
            rep.add("loudness", "PASS" if dl <= 1.0 else ("WARN" if dl <= 2.5 else "FAIL"), f"integrated {m['lufs']} LUFS (target {target}), LRA {m['lra']} LU", **m)
            if m["true_peak"] is not None:
                rep.add("true_peak", "PASS" if m["true_peak"] <= tp + 0.6 else ("WARN" if m["true_peak"] <= -0.1 else "FAIL"), f"true peak {m['true_peak']} dBTP (ceiling {tp})")

    # 3. dialogue vs music balance (from stems)
    mixdir = project / "work" / "mix"
    if (mixdir / "dialogue.wav").exists() and r["audio"]["music"]:
        d, mu = decode(mixdir / "dialogue.wav"), decode(mixdir / "music.wav")
        n = min(len(d), len(mu))
        ed, em = envelope(d[:n]), envelope(mu[:n])
        mask = ed > 10 ** (-38 / 20)
        if mask.sum() > 10:
            rd = 20 * np.log10(np.sqrt((ed[mask] ** 2).mean()) + 1e-9)
            rm = 20 * np.log10(np.sqrt((em[mask] ** 2).mean()) + 1e-9)
            gap = rd - rm
            from .audio import BALANCE, DEFAULT_BALANCE
            bname = r["audio"].get("mix", {}).get("balance", DEFAULT_BALANCE)
            lo_, hi_ = BALANCE[bname]["under"]
            rep.add("speech_over_music", "PASS" if lo_ <= gap <= hi_ else ("WARN" if gap >= lo_ - 3 else "FAIL"),
                    f"speech sits {gap:.1f} dB above music while talking ({bname} balance wants {lo_} to {hi_} dB" + ("; the music is too quiet for this balance)" if gap > hi_ else ")"),
                    speech_db=round(float(rd), 1), music_db=round(float(rm), 1))
        # how the music leaves: a track chopped mid-note is the clearest sign of a careless edit
        mono = np.abs(mu[:n]).mean(axis=1)
        win = int(0.05 * SR)
        if len(mono) > 4 * SR:
            e = np.sqrt((mono[: len(mono) // win * win].reshape(-1, win) ** 2).mean(axis=1) + 1e-12)
            edb = 20 * np.log10(e + 1e-9)
            body = float(np.percentile(edb[edb > edb.max() - 35], 50))
            last, before = float(edb[-2:].mean()), float(edb[-12:-6].mean())
            if last > body - 14 and before > body - 10:
                rep.add("music_ending", "WARN", f"music is still at full level ({last - body:+.0f} dB vs its usual level) in the last 100 ms: it stops abruptly. Fit it with `director library use` so it ends on its own last note, or fade it")
            else:
                rep.add("music_ending", "PASS", f"music is {body - last:.0f} dB down by the last frame (ends or fades rather than being cut off)")
        # is the music actually there the whole way, or does it sink out of hearing for a stretch?
        if len(mono) > 8 * SR:
            sec = np.sqrt((mono[: len(mono) // SR * SR].reshape(-1, SR) ** 2).mean(axis=1) + 1e-12)
            sdb = 20 * np.log10(sec + 1e-9)
            dsec = np.sqrt((np.abs(d[:n]).mean(axis=1)[: len(sec) * SR].reshape(-1, SR) ** 2).mean(axis=1) + 1e-12)
            ref = float(np.median(sdb))
            low = sdb < ref - 12
            runs, a0 = [], None
            for i, v in enumerate(list(low) + [False]):
                if v and a0 is None:
                    a0 = i
                elif not v and a0 is not None:
                    if i - a0 >= 4:
                        runs.append((a0, i))
                    a0 = None
            talk_free = [i for i in range(len(sec)) if 20 * np.log10(dsec[i] + 1e-9) < -45]
            weak_gap = [i for i in talk_free if sdb[i] < -40]
            msg = []
            if runs:
                msg.append("music sinks more than 12 dB below its usual level for " + ", ".join(f"{fmt_time(a)}-{fmt_time(b)}" for a, b in runs))
            if weak_gap:
                msg.append(f"with no one speaking at {', '.join(fmt_time(i) for i in weak_gap[:4])} the music is below -40 dB: those moments are near silent")
            rep.add("music_presence", "WARN" if msg else "PASS", "; ".join(msg) + (". Try another edit or track (`director library auto`)" if msg else "") if msg
                    else f"music holds within 12 dB of its usual level throughout, and carries the moments without speech")
    # where the sound came from: synthesised beds and effects are a fallback, not a finish
    led = {x["file"]: x for x in read_json(project / "assets" / "ledger.json", default={"assets": []})["assets"]}
    synth = [m["path"] for m in r["audio"]["music"] + r["audio"]["sfx"]
             if led.get(m["path"], {}).get("licence", {}).get("code") == "ORIGINAL" and led.get(m["path"], {}).get("provider") == "local"]
    used_audio = len(r["audio"]["music"]) + len(r["audio"]["sfx"])
    if used_audio:
        rep.add("audio_provenance", "WARN" if synth else "PASS",
                (f"{len(synth)} of {used_audio} music/effect files are synthesised by DIRECTOR ({', '.join(Path(x).name for x in synth[:4])}{'...' if len(synth) > 4 else ''}). "
                 "They read as artificial; use recorded audio from the library (`director library music` / `sfx`)") if synth
                else f"all {used_audio} music/effect files are recordings from a licensed source")

    # 4. dead air / black / frozen picture
    gaps = [(s["from"] / fps, (s["from"] + s["frames"]) / fps) for s in r["spine"] if s["kind"] == "gap"]
    gaps += [(z["at"] - 0.2, z["at"] + z["dur"] + 0.2) for z in r["audio"].get("silence", [])]      # deliberate silences are planned
    planned = lambda a, b: any(a >= g0 - 0.3 and b <= g1 + 0.3 for g0, g1 in gaps)
    covered = [(L["from"] / fps, (L["from"] + L["frames"]) / fps) for L in r["layers"] if L.get("covers")]
    has_music = bool(r["audio"]["music"])
    sil = _detect(video, None, "silencedetect=noise=-45dB:d=1.0", r"silence_start: (-?[\d.]+)[\s\S]*?silence_end: (-?[\d.]+)")
    bad = [(float(a), float(b)) for a, b in sil if not planned(float(a), float(b)) and float(b) - float(a) >= 1.0]
    rep.add("dead_air", "WARN" if bad else "PASS", "silence: " + ", ".join(f"{fmt_time(a)}-{fmt_time(b)}" for a, b in bad) if bad else "no unplanned silence >= 1s")
    blk = _detect(video, "blackdetect=d=0.4:pic_th=0.98", None, r"black_start:(-?[\d.]+) black_end:(-?[\d.]+)")
    badb = [(float(a), float(b)) for a, b in blk if not planned(float(a), float(b))]
    rep.add("black_frames", "WARN" if badb else "PASS", "black picture: " + ", ".join(f"{fmt_time(a)}-{fmt_time(b)}" for a, b in badb) if badb else "no unplanned black frames")
    frz = _detect(video, "freezedetect=n=0.002:d=1.5", None, r"freeze_start: (-?[\d.]+)[\s\S]*?freeze_end: (-?[\d.]+)")
    badf = [(float(a), float(b)) for a, b in frz]
    rep.add("frozen_picture", "WARN" if badf else "PASS", "frozen picture: " + ", ".join(f"{fmt_time(a)}-{fmt_time(b)}" for a, b in badf) if badf else "no frozen stretches")

    # 5. cuts that may clip a word (energy right at the cut point in the source audio)
    pj = read_json(project / "project.json")
    import soundfile as sf
    risky = []
    ar = [s for s in r["spine"] if s["kind"] == "aroll"]
    s_out = lambda s: s["srcIn"] + s["frames"] * s["speed"] / fps
    # a punch-in or reframe on continuous source audio is not a real audio cut
    joined = {(a["id"], "out") for a, b in zip(ar, ar[1:]) if a["src"] == b["src"] and abs(s_out(a) - b["srcIn"]) < 1.5 / fps and a["from"] + a["frames"] == b["from"]}
    joined |= {(b["id"], "in") for a, b in zip(ar, ar[1:]) if (a["id"], "out") in joined}
    for s in ar:
        if not pj["sources"][s["src"]].get("wav"):
            continue
        with sf.SoundFile(str(project / pj["sources"][s["src"]]["wav"])) as f:
            sr = f.samplerate
            for edge, t in (("in", s["srcIn"]), ("out", s_out(s))):
                if (s["id"], edge) in joined:
                    continue
                a = max(int((t - 0.135) * sr), 0)
                f.seek(min(a, max(f.frames - 1, 0)))
                x = f.read(int(0.27 * sr), dtype="float32", always_2d=True).mean(axis=1)
                n = int(0.03 * sr)
                if len(x) < n:
                    continue
                lv = [20 * np.log10(np.sqrt((x[k:k + n] ** 2).mean()) + 1e-9) for k in range(0, len(x) - n + 1, max(n // 3, 1))]
                at = lv[min(int((t * sr - a - n / 2) / max(n // 3, 1)), len(lv) - 1)] if t * sr - a >= n / 2 else lv[0]
                # risky = loud at the cut AND a clearly quieter spot existed within 120 ms (or it is plainly mid-word)
                if at > -27 and (at - min(lv) > 8 or at > -14):
                    risky.append(f"{s['id']} {edge} @ {fmt_time(s['from'] / fps if edge == 'in' else (s['from'] + s['frames']) / fps)}")
    rep.add("cut_cleanliness", "WARN" if risky else "PASS", ("loud audio exactly at cut (possible clipped syllable; listen): " + "; ".join(risky[:12])) if risky else "all cuts land in quiet audio")

    # 6. captions: fit, reading speed, safe zone
    cap = r["captions"]
    pages = cap.get("pages", [])
    if cap.get("enabled", True) and (pages or cap.get("lines")):
        st = cap.get("style", {})
        size = st.get("size", 78)
        maxw = min(st.get("maxWidth", 0.86), 1 - meta["safe"]["left"] - meta["safe"]["right"]) * 1080
        cw = 0.60 if st.get("uppercase") else 0.54
        too_wide = [p["text"] for p in pages if max((len(w["text"]) for w in p["words"]), default=0) * size * cw > maxw]
        many_lines = [p["text"] for p in pages if len(p["text"]) * size * cw / maxw > 3.0]
        fast = [p["text"] for p in pages if len(p["text"]) / max(p["frames"] / fps, 0.01) > 26]
        brief = [p["text"] for p in pages if p["frames"] / fps < 0.2]
        pos = st.get("position", "bottom")
        y = pos if isinstance(pos, (int, float)) else {"top": meta["safe"]["top"] + 0.07, "center": 0.5, "upper": 0.3, "lower": 0.66}.get(pos, 1 - meta["safe"]["bottom"] - 0.07)
        half = size * 1.2 * 1.1 / (1920 if meta["height"] > meta["width"] else 1080) * (2 if any(len(p["text"]) * size * cw > maxw for p in pages) else 1) / 2
        inside = (y - half) >= meta["safe"]["top"] - 0.005 and (y + half) <= 1 - meta["safe"]["bottom"] + 0.005
        rep.add("caption_safe_zone", "PASS" if inside else "FAIL", f"caption band {y - half:.2f}-{y + half:.2f} of height; safe {meta['safe']['top']:.2f}-{1 - meta['safe']['bottom']:.2f}")
        if too_wide: rep.add("caption_overflow", "FAIL", f"single words wider than the caption box: {too_wide[:5]}")
        if many_lines: rep.add("caption_lines", "WARN", f"{len(many_lines)} pages need >3 lines: {many_lines[:3]}")
        spoken = [w for w in r["wordmap"] if w["w"].strip()]
        shown = sum(len(p["words"]) for p in pages)
        if pages and len(spoken) - shown > 0:
            lost = (len(spoken) - shown) / max(len(spoken), 1)
            rep.add("caption_coverage", "WARN" if (len(spoken) - shown) > 3 or lost > 0.05 else "PASS",
                    f"{len(spoken) - shown} of {len(spoken)} spoken words never appear in captions (hidden by hide_during / hide_under_covers); make sure a graphic carries those words")
        pace_bad = brief or len(fast) > max(2, 0.1 * len(pages))
        rep.add("caption_pace", "WARN" if pace_bad else "PASS", (f"{len(fast)} of {len(pages)} pages faster than 26 chars/s, {len(brief)} on screen < 0.2s: {(fast + brief)[:4]}") if (fast or brief) else f"{len(pages)} pages, readable pace")
        # face overlap in a-roll that is not covered by a full-screen layer
        hits = 0
        for s in r["spine"]:
            if s["kind"] != "aroll" or not s.get("focus") or s["framing"].get("mode", "face") != "face":
                continue
            fh = float(np.mean([p[3] for p in s["focus"]]))
            scale = max(meta["width"] / s["srcW"], meta["height"] / s["srcH"]) * s["framing"].get("zoom", 1.0)
            face_h = fh * s["srcH"] * scale / meta["height"]
            ty = s["framing"].get("targetY", 0.36 if meta["height"] > meta["width"] else 0.42)
            if (y - half) < ty + face_h * 0.62 and (y + half) > ty - face_h * 0.62:
                hits += 1
        if hits:
            rep.add("caption_face_overlap", "WARN", f"captions may overlap the speaker's face in {hits} segments (check sheets; move captions or reframe)")

    # 7. captions/audio agreement by re-transcribing the final mix
    if transcribe_check and mi.get("has_audio") and r["wordmap"]:
        try:
            import mlx_whisper
            from .transcribe import DEFAULT_MLX_MODEL
            wav = outdir / "final16k.wav"
            ff(["-i", video, "-vn", "-ac", "1", "-ar", "16000", wav])
            tr = mlx_whisper.transcribe(str(wav), path_or_hf_repo=DEFAULT_MLX_MODEL, word_timestamps=True, language=meta.get("language"),
                                        condition_on_previous_text=False, verbose=None)
            wav.unlink(missing_ok=True)
            hyp = [(t, float(w["start"])) for sg in tr["segments"] for w in sg.get("words", []) for t in _norm(w["word"])[:1]]
            ref = [(t, w["s"]) for w in r["wordmap"] for t in _norm(w.get("a", w["w"]))[:1]]
            sm = SequenceMatcher(None, [x[0] for x in ref], [x[0] for x in hyp], autojunk=False)
            errs, offs = 0, []
            for tag, i1, i2, j1, j2 in sm.get_opcodes():
                if tag == "equal":
                    offs += [hyp[j1 + k][1] - ref[i1 + k][1] for k in range(i2 - i1)]
                else:
                    errs += max(i2 - i1, j2 - j1)
            wer = errs / max(len(ref), 1)
            med = float(np.median(offs)) if offs else 0.0
            p90 = float(np.percentile(np.abs(np.array(offs) - med), 90)) if offs else 0.0
            rep.add("speech_intelligible", "PASS" if wer <= 0.08 else ("WARN" if wer <= 0.2 else "FAIL"),
                    f"re-transcription of the final mix matches the edit: WER {wer * 100:.1f}% ({len(ref)} words)")
            rep.add("caption_sync", "PASS" if abs(med) <= 0.12 and p90 <= 0.25 else ("WARN" if abs(med) <= 0.25 else "FAIL"),
                    f"caption timing vs spoken audio: median offset {med * 1000:+.0f} ms, 90% within {p90 * 1000:.0f} ms", median_ms=round(med * 1000), p90_ms=round(p90 * 1000))
        except Exception as e:      # QA must not die because a model is missing
            rep.add("speech_intelligible", "WARN", f"re-transcription skipped: {e}")

    # 8. licensing
    from .assets import ledger_check
    lic = ledger_check(project, r)
    for level, msg in lic:
        rep.add("licensing", level, msg)

    # 8b. restraint: effects budget, clashing styles, clutter, readable type, authenticity; and measured strobing in the file
    from .effects import check as fx_check, measure_strobing
    for level, msg in fx_check(project, r):
        rep.add("effects", level, msg)
    st = measure_strobing(video)
    rep.add("strobing", "FAIL" if st["worst"] > 3 else "PASS",
            (f"{st['worst']} flashes within one second at {fmt_time(st['at'])} (limit 3): unsafe for photosensitive viewers" if st["worst"] > 3
             else f"no rapid strobing measured ({st['flashes']} brightness flashes in the whole video, never more than {st['worst']} in a second)"), **st)

    # 8c. news and archive integrity: nothing news-like on screen without confirmed evidence; pictures say what they are
    from .news import check as news_check, verify as news_verify, evidence as news_evidence
    for level, msg in news_check(project, r):
        rep.add("news", level, msg)
    if news_evidence(project):
        for level, msg in news_verify(project):
            if level != "PASS":
                rep.add("sources", level, msg)

    # 9. factual backing
    claims = read_json(project / "research" / "claims.json", default={"claims": []}).get("claims", [])
    cmap = {c["id"]: c for c in claims}
    data_types = {"Stat", "BarChart", "LineChart", "Timeline", "Comparison", "Quote", "Map"}
    for L in r["layers"]:
        if L["type"] in data_types and L["type"] != "Map" and not L.get("claims"):
            rep.add("facts", "FAIL", f"layer {L['id']} ({L['type']}) shows data with no backing claim id")
        for cid in L.get("claims", []):
            c = cmap.get(cid)
            if not c:
                rep.add("facts", "FAIL", f"layer {L['id']} cites unknown claim '{cid}'")
            elif c.get("status") != "verified":
                rep.add("facts", "FAIL", f"layer {L['id']} cites claim '{cid}' with status {c.get('status')}")
            elif not c.get("sources"):
                rep.add("facts", "FAIL", f"claim '{cid}' is marked verified but lists no source")
    kept = {(w["src"], w["i"]) for w in r["wordmap"]}
    for c in claims:
        if c.get("status") in ("unsupported", "false", "misleading") and c.get("words") and not c.get("handled"):
            a, b = c["words"]
            if any((c.get("src", "A"), i) in kept for i in range(a, b + 1)):
                rep.add("facts", "FAIL", f"claim '{c['id']}' is {c['status']} but is still spoken in the edit ({c.get('text', '')[:70]}); cut it, correct it on screen, or mark handled with a reason")
    unchecked = [c["id"] for c in claims if c.get("status") in (None, "unchecked", "pending")]
    if unchecked:
        rep.add("facts", "WARN", f"claims not yet researched: {unchecked}")
    if not any(c["id"] == "facts" and c["level"] != "PASS" for c in rep.checks):
        rep.add("facts", "PASS", f"{sum(1 for c in claims if c.get('status') == 'verified')} verified claims; every data graphic is backed" if claims else "no claims ledger (nothing factual shown on screen)")

    # 10. b-roll integrity: a clip that runs across a shot change or into black inside its used range
    bad_clips = []
    for L in r["layers"]:
        pr = L.get("props", {})
        if L["type"] != "Video" or not pr.get("src") or not (project / pr["src"]).exists():
            continue
        rate = float(pr.get("playbackRate", 1.0))
        a, d = float(pr.get("startFrom", 0)), L["frames"] / fps * rate
        p = run([ffmpeg(), "-hide_banner", "-nostdin", "-ss", f"{a:.3f}", "-t", f"{d:.3f}", "-i", str(project / pr["src"]),
                 "-vf", "blackdetect=d=0.15:pic_th=0.98,scdet=threshold=14", "-an", "-f", "null", "-"], check=False)
        cuts = [float(t) for t in re.findall(r"lavfi\.scd\.time: (-?[\d.]+)", p.stderr) if 0.1 < float(t) < d - 0.1]
        blk = re.findall(r"black_start:(-?[\d.]+) black_end:(-?[\d.]+)", p.stderr)
        mi2 = media_info(project / pr["src"])
        if a + d > mi2.get("duration", 1e9) + 0.05:
            bad_clips.append(f"{L['id']}: runs {a + d - mi2['duration']:.1f}s past the end of the source")
        if cuts:
            bad_clips.append(f"{L['id']}: shot change inside the clip at source {', '.join(fmt_time(a + t) for t in cuts[:3])}")
        if blk:
            bad_clips.append(f"{L['id']}: black picture at source {', '.join(fmt_time(a + float(x)) + '-' + fmt_time(a + float(y)) for x, y in blk[:3])}")
    if any(L["type"] == "Video" for L in r["layers"]):
        rep.add("broll_integrity", "WARN" if bad_clips else "PASS", "; ".join(bad_clips) if bad_clips else "every b-roll clip is one continuous shot with picture throughout")

    # 11. sharpness / upscale and pacing
    for s in r["spine"]:
        if s["kind"] == "aroll":
            rc = s["framing"].get("rect") or {"w": 1, "h": 1}   # speaker shown in a card: only the card is filled
            bw, bh = meta["width"] * rc.get("w", 1), meta["height"] * rc.get("h", 1)
            sc = max(bw / s["srcW"], bh / s["srcH"]) * max(s["framing"].get("zoom", 1), s["framing"].get("zoomTo", 1))
            if s["framing"].get("mode", "face") != "fit" and sc > 1.6:
                rep.add("upscale", "WARN", f"a-roll is enlarged {sc:.1f}x to fill {bw:.0f}x{bh:.0f} (source {s['srcW']}x{s['srcH']}); expect softness. Record at higher resolution, use fit framing, or show the speaker in a card (framing.rect)")
                break
    events = sorted({s["from"] / fps for s in r["spine"] if s.get("first_of_entry") or s["kind"] == "gap"} | {L["from"] / fps for L in r["layers"]} | {(L["from"] + L["frames"]) / fps for L in r["layers"]} | {0.0, meta["duration"]})
    longest = max(((b - a, a) for a, b in zip(events, events[1:])), default=(0, 0))
    limit = 7.0 if meta["duration"] <= 180 else 20.0
    rep.add("visual_pacing", "WARN" if longest[0] > limit else "PASS", f"longest stretch with no visual change: {longest[0]:.1f}s at {fmt_time(longest[1])}" + (f" (over {limit:.0f}s; add b-roll, a punch-in or a graphic)" if longest[0] > limit else ""))

    # 11. contact sheets for visual review
    dur = mi["duration"]
    step = 1.5 if dur <= 90 else (3 if dur <= 300 else dur / 120)
    times = [round(i * step + step / 2, 2) for i in range(int(dur / step))]
    sheets = []
    per = 24
    for k in range(0, len(times), per):
        p = _sheet(video, outdir / f"sheet_{k // per + 1:02d}.jpg", times[k:k + per])
        if p: sheets.append(str(p))
    ltimes = [min((L["from"] + min(L["frames"] * 0.6, L["frames"] - 1)) / fps, dur - 0.05) for L in r["layers"] if L["type"] not in ("ProgressBar", "Particles", "Backdrop")]
    p = _sheet(video, outdir / "layers.jpg", ltimes[:36], cols=6)
    if p: sheets.append(str(p))
    ctimes = [min(s["from"] / fps + 0.08, dur - 0.05) for s in r["spine"] if s["kind"] == "aroll" and s["from"] > 0][:36]
    p = _sheet(video, outdir / "cuts.jpg", ctimes, cols=6)
    if p: sheets.append(str(p))

    out = {"render": str(video), "verdict": rep.verdict(), "checks": rep.checks, "sheets": sheets,
           "review": "Open every sheet. Judge: framing/headroom, caption legibility and overlap, graphic relevance and timing, colour consistency, anything ugly or off-brand. Fix the plan and re-render; technical PASS alone is not approval."}
    write_json(outdir / "report.json", out)
    lines = [f"# QA {name}: {out['verdict']}", ""]
    for c in rep.checks:
        lines.append(f"- **{c['level']}** `{c['id']}`: {c['msg']}")
    lines += ["", "Sheets to review:"] + [f"- {Path(s).resolve().relative_to(project.resolve())}" for s in sheets]
    (outdir / "report.md").write_text("\n".join(lines))
    print("\n".join(lines))
    return out
