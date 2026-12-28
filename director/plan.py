"""Edit-plan resolver. Turns the agent's storyboard (word ranges, anchors, intentions) into a frame-exact
timeline that every renderer, the audio mixer, the caption builder, the exporters and QA all share."""
from __future__ import annotations

import bisect
from pathlib import Path

from .analyze import HARD_FILLERS, norm
from .common import REGISTRY, die, fmt_time, info, platforms, read_json, write_json

EDIT_DEFAULTS = {"max_pause": 0.32, "pad_in": 0.05, "pad_out": 0.09, "min_seg": 0.3, "drop_fillers": True,
                 "jumpcut_zoom": 0.0, "audio_fade": 0.012, "snap_cuts": True}
CROSS_TRANSITIONS = {"fade", "slide", "wipe", "push", "blur"}


def split_runs(words: list[dict], a: int, b: int, drop: set[int], edit: dict, keep_pauses: bool) -> list[dict]:
    runs: list[dict] = []
    cur: list[dict] = []
    pending_drop = False
    prev = None
    for i in range(a, b + 1):
        w = words[i]
        if i in drop:
            if cur:
                runs.append({"words": cur, "drop_before": cur_drop_before, "drop_after": True})
                cur = []
            pending_drop = True
            continue
        if cur and not keep_pauses and (w["s"] - prev["e"]) > edit["max_pause"]:
            runs.append({"words": cur, "drop_before": cur_drop_before, "drop_after": False})
            cur = []
        if not cur:
            cur_drop_before = pending_drop
        cur.append(w)
        pending_drop = False
        prev = w
    if cur:
        runs.append({"words": cur, "drop_before": cur_drop_before, "drop_after": pending_drop})
    # merge slivers back across a pause (never across a dropped word)
    merged: list[dict] = []
    for r in runs:
        dur = r["words"][-1]["e"] - r["words"][0]["s"]
        if merged and not r["drop_before"] and not merged[-1]["drop_after"] and (
                dur < edit["min_seg"] or (merged[-1]["words"][-1]["e"] - merged[-1]["words"][0]["s"]) < edit["min_seg"]):
            merged[-1]["words"] += r["words"]
            merged[-1]["drop_after"] = r["drop_after"]
        else:
            merged.append(r)
    return merged


class _Loudness:
    """Short-time level of a source's speech wav, read lazily. Used to drop each cut into the quietest
    spot between two words instead of trusting ASR word boundaries, which are only good to ~50 ms."""

    def __init__(self, path: Path):
        self.path, self.f = path, None

    def db(self, t0: float, t1: float, hop: float = 0.005, win: float = 0.02):
        import numpy as np
        import soundfile as sf
        if self.f is None:
            self.f = sf.SoundFile(str(self.path))
        sr = self.f.samplerate
        a = max(int((t0 - win / 2) * sr), 0)
        self.f.seek(min(a, max(self.f.frames - 1, 0)))
        x = self.f.read(int((t1 - t0 + win) * sr), dtype="float32", always_2d=True).mean(axis=1)
        n, h = int(win * sr), max(int(hop * sr), 1)
        if len(x) < n:
            return np.array([]), np.array([])
        idx = np.arange(0, len(x) - n + 1, h)
        cs = np.concatenate([[0.0], np.cumsum(x.astype("float64") ** 2)])
        rms = np.sqrt((cs[idx + n] - cs[idx]) / n)
        return a / sr + (idx + n / 2) / sr, 20 * np.log10(rms + 1e-9)


def quiet_cut(loud: _Loudness | None, lo: float, hi: float, want: float) -> float:
    """The time in [lo, hi] closest to `want` where the audio is quiet: under -50 dBFS, or within 6 dB of
    the quietest 20 ms of the window when the speaker never fully stops."""
    want = min(max(want, lo), hi)
    if loud is None or hi - lo < 0.02:
        return want
    try:
        t, d = loud.db(lo, hi)
    except Exception:
        return want
    keep = (t >= lo) & (t <= hi)
    t, d = t[keep], d[keep]
    if not len(t):
        return want
    ok = t[d <= max(float(d.min()) + 6.0, -50.0)]
    return float(ok[abs(ok - want).argmin()])


def _focus(faces: dict | None, src: str, t0: float, t1: float) -> list[list[float]] | None:
    if not faces or src not in faces or not faces[src].get("track"):
        return None
    tr = faces[src]["track"]
    ts = [p[0] for p in tr]
    i0 = max(bisect.bisect_left(ts, t0) - 1, 0)
    i1 = min(bisect.bisect_right(ts, t1) + 1, len(tr))
    pts = [[round(p[0] - t0, 3), p[1], p[2], p[3]] for p in tr[i0:i1]]
    return pts or None


class Timeline:
    def __init__(self, fps: float):
        self.fps = fps
        self.spine: list[dict] = []
        self.wordmap: list[dict] = []
        self.frames = 0

    def t(self, frames: int) -> float:
        return frames / self.fps

    def src_to_out(self, src: str, time: float) -> float | None:
        best, bd = None, 1e9
        for s in self.spine:
            if s["kind"] != "aroll" or s["src"] != src:
                continue
            s0, s1 = s["srcIn"], s["srcIn"] + s["frames"] * s["speed"] / self.fps
            if s0 <= time <= s1:
                return s["from"] / self.fps + (time - s0) / s["speed"]
            for edge, out in ((s0, s["from"] / self.fps), (s1, (s["from"] + s["frames"]) / self.fps)):
                if abs(time - edge) < bd:
                    bd, best = abs(time - edge), out
        return best


def resolve(project: Path, plan_path: Path | None = None, write: bool = True) -> dict:
    pj = read_json(project / "project.json")
    plan_path = plan_path or project / "plan" / "storyboard.json"
    plan = read_json(plan_path)
    plats = platforms()
    meta = dict(plan.get("meta", {}))
    platform = meta.get("platform") or pj["platform"]
    preset = plats.get(platform) or die(f"unknown platform {platform}")
    W, H = int(meta.get("width", preset["width"])), int(meta.get("height", preset["height"]))
    fps = float(meta.get("fps", preset["fps"]))
    edit = {**EDIT_DEFAULTS, **plan.get("edit", {})}
    errors, warnings = [], []

    words_by_src, faces = {}, read_json(project / "work" / "faces.json", default={})
    for key in pj["sources"]:
        wp = project / "work" / f"{key}.words.json"
        if wp.exists():
            words_by_src[key] = read_json(wp)["words"]

    tl = Timeline(fps)
    louds: dict[str, _Loudness | None] = {}
    default_src = next(iter(pj["sources"]), None)   # None: a film made only of layers (no a-roll footage)
    seg_n = 0
    for ei, entry in enumerate(plan.get("aroll", [])):
        eid = entry.get("id", f"e{ei}")
        if "gap" in entry:
            fr = max(1, round(float(entry["gap"]) * fps))
            tl.spine.append({"id": eid, "entry": eid, "kind": "gap", "from": tl.frames, "frames": fr,
                             "bg": entry.get("bg"), "note": entry.get("note", "")})
            tl.frames += fr
            continue
        src = entry.get("src", default_src)
        if src not in pj["sources"]:
            errors.append(f"aroll[{ei}]: unknown source {src}")
            continue
        sinfo = pj["sources"][src]
        speed = float(entry.get("speed", 1.0))
        words = words_by_src.get(src, [])
        if src not in louds:
            wav = sinfo.get("wav16") or sinfo.get("wav")
            louds[src] = _Loudness(project / wav) if wav and (project / wav).exists() else None
        loud = louds[src]
        pieces = []   # (in, out, [words])
        if "words" in entry:
            a, b = int(entry["words"][0]), int(entry["words"][1])
            if not words or a < 0 or b >= len(words) or a > b:
                errors.append(f"aroll[{ei}]: bad word range {entry['words']}")
                continue
            drop = set(int(x) for x in entry.get("drop", []))
            drop |= set(int(x) for x in plan.get("edit", {}).get("drop_words", {}).get(src, []))
            if edit["drop_fillers"]:
                drop |= {i for i in range(a, b + 1) if norm(words[i]["w"]) in HARD_FILLERS}
            keep = set(int(x) for x in entry.get("keep", []))
            drop -= keep
            runs = split_runs(words, a, b, drop, edit, bool(entry.get("keep_pauses")))
            for ri, r in enumerate(runs):
                f, l = r["words"][0], r["words"][-1]
                prev_w = words[f["i"] - 1] if f["i"] > 0 else None
                next_w = words[l["i"] + 1] if l["i"] + 1 < len(words) else None
                lo = 0.0
                if prev_w:
                    lo = prev_w["e"] if (ri == 0 or r["drop_before"]) else (prev_w["e"] + f["s"]) / 2
                tin = max(f["s"] - edit["pad_in"], lo)
                hi = sinfo["duration"]
                if next_w:
                    last_run = ri == len(runs) - 1
                    hi = next_w["s"] if (last_run or r["drop_after"]) else (l["e"] + next_w["s"]) / 2
                tout = min(l["e"] + edit["pad_out"], hi)
                if edit["snap_cuts"] and loud is not None:
                    # ASR word edges are only good to ~50 ms, so look a little past them for the real gap;
                    # contiguous words (no gap at all) are left exactly where they are
                    if f["s"] - lo > 0.02:
                        tin = quiet_cut(loud, max(lo, f["s"] - 0.35), f["s"] + 0.06, tin)
                    if hi - l["e"] > 0.02:
                        tout = quiet_cut(loud, l["e"] - 0.04, min(hi + 0.04, l["e"] + 0.35), tout)
                tin = max(tin, 0.0)
                tout = min(max(tout, tin + 1 / fps), sinfo["duration"])
                pieces.append((tin, tout, r["words"]))
            if "lead" in entry and pieces:   # extra handle before first word (breath, visual beat)
                pieces[0] = (max(pieces[0][0] - float(entry["lead"]), 0), pieces[0][1], pieces[0][2])
            if "tail" in entry and pieces:
                pieces[-1] = (pieces[-1][0], min(pieces[-1][1] + float(entry["tail"]), sinfo["duration"]), pieces[-1][2])
        elif "in" in entry and "out" in entry:
            tin, tout = float(entry["in"]), min(float(entry["out"]), sinfo["duration"])
            pieces.append((tin, tout, [w for w in words if w["s"] >= tin - 0.02 and w["e"] <= tout + 0.02]))
        else:
            errors.append(f"aroll[{ei}]: needs 'words', 'in'/'out' or 'gap'")
            continue

        framing = {"mode": "face", "zoom": 1.0, **plan.get("framing", {}), **entry.get("framing", {})}
        for pi, (tin, tout, pw) in enumerate(pieces):
            in_frame = round(tin * fps)
            in_q = in_frame / fps
            frames = max(1, round((tout - in_q) / speed * fps))
            fr = dict(framing)
            if edit["jumpcut_zoom"] and pi % 2 == 1:
                fr["zoom"] = fr.get("zoom", 1.0) * (1 + edit["jumpcut_zoom"])
                if "zoomTo" in fr:
                    fr["zoomTo"] = fr["zoomTo"] * (1 + edit["jumpcut_zoom"])
            if "zoomTo" in fr and len(pieces) > 1:
                # distribute a zoom move across the sub-cuts of one entry so it reads as one continuous push
                tot = sum(p[1] - p[0] for p in pieces)
                acc0 = sum(p[1] - p[0] for p in pieces[:pi]) / tot
                acc1 = sum(p[1] - p[0] for p in pieces[:pi + 1]) / tot
                z0, z1 = framing.get("zoom", 1.0), framing["zoomTo"]
                fr["zoom"], fr["zoomTo"] = z0 + (z1 - z0) * acc0, z0 + (z1 - z0) * acc1
            seg = {"id": f"{eid}.{pi}" if len(pieces) > 1 else eid, "entry": eid, "kind": "aroll", "src": src,
                   "path": sinfo.get("mezz"), "srcIn": round(in_q, 5), "srcInFrame": in_frame, "from": tl.frames,
                   "frames": frames, "speed": speed, "framing": fr, "srcW": sinfo.get("width"), "srcH": sinfo.get("height"),
                   "srcFps": sinfo.get("fps"), "srcDuration": sinfo.get("duration"),
                   "focus": _focus(faces, src, in_q, in_q + frames * speed / fps),
                   "grade": entry.get("grade"), "note": entry.get("note", ""), "first_of_entry": pi == 0}
            fg = sinfo.get("fg")
            if fg and (project / fg["path"]).exists() and in_q >= fg["start"] - 1e-3 and in_q + frames * speed / fps <= fg["end"] + 0.05:
                seg["fg"] = {"path": fg["path"], "trim": in_frame - round(fg["start"] * fps)}
            if pi == 0 and entry.get("transition"):
                tr = dict(entry["transition"])
                tr["frames"] = max(1, round(float(tr.get("dur", 0.3)) * fps))
                seg["transition"] = tr
                if tr.get("type") in CROSS_TRANSITIONS and tl.spine:
                    tl.spine[-1]["hold"] = tr["frames"]
            if not seg["path"]:
                errors.append(f"aroll[{ei}]: source {src} has no video mezzanine (run ingest)")
            for w in pw:
                if w["w"] == "":
                    continue
                ws = tl.frames / fps + max(w["s"] - in_q, 0) / speed
                we = tl.frames / fps + min(max(w["e"] - in_q, 0) / speed, frames / fps)
                tl.wordmap.append({"i": w["i"], "src": src, "w": w["w"], "a": w.get("w_asr", w["w"]), "s": round(ws, 3), "e": round(max(we, ws + 0.04), 3),
                                   "seg": seg["id"]})
            tl.spine.append(seg)
            tl.frames += frames
            seg_n += 1
    if not tl.spine:
        errors.append("plan has no aroll entries")

    total = tl.frames / fps
    seg_by_id = {s["id"]: s for s in tl.spine}
    entry_first = {}
    entry_last = {}
    for s in tl.spine:
        entry_first.setdefault(s["entry"], s)
        entry_last[s["entry"]] = s
    wm_by_src: dict[str, dict[int, dict]] = {}
    for w in tl.wordmap:
        wm_by_src.setdefault(w["src"], {})[w["i"]] = w

    # beat grid of the (first) fitted music track, in output time: lets anything be placed or nudged onto the beat
    beat_grid: list[float] = []
    _m0 = (plan.get("audio", {}).get("music") or [None])[0]
    if _m0 and (project / _m0["path"]).with_suffix(".json").exists():
        _side = read_json((project / _m0["path"]).with_suffix(".json"), default={})
        _at = _m0.get("at", 0)
        _at = float(_at) if isinstance(_at, (int, float)) else float(_at.get("t", 0)) if isinstance(_at, dict) else 0.0
        beat_grid = [b + _at - float(_m0.get("offset", 0)) for b in _side.get("beats", [])]

    def anchor(a, what: str) -> float:
        t = _anchor(a, what)
        if isinstance(a, dict) and a.get("snap") == "beat":
            if not beat_grid:
                warnings.append(f"{what}: snap=beat but the music has no beat grid (use `director library use` to fit a track)")
            else:
                near = min(beat_grid, key=lambda b: abs(b - t))
                if abs(near - t) <= float(a.get("snap_max", 0.22)):
                    return near
        return t

    def _anchor(a, what: str) -> float:
        if a is None:
            return 0.0
        if isinstance(a, (int, float)):
            return float(a) if a >= 0 else total + float(a)
        if a == "end":
            return total
        if isinstance(a, dict):
            off = float(a.get("offset", 0))
            if "word" in a:
                src = a.get("src", default_src)
                m = wm_by_src.get(src, {})
                i = int(a["word"])
                if i not in m:
                    later = sorted(k for k in m if k > i)
                    earlier = sorted(k for k in m if k < i)
                    if not later and not earlier:
                        errors.append(f"{what}: no kept words to anchor to")
                        return 0.0
                    j = later[0] if later else earlier[-1]
                    warnings.append(f"{what}: word {i} is not in the edit; anchored to kept word {j}")
                    i = j
                return m[i]["e" if a.get("edge") == "end" else "s"] + off
            if "seg" in a:
                s = (entry_last if a.get("edge") == "end" else entry_first).get(a["seg"]) or seg_by_id.get(a["seg"])
                if not s:
                    errors.append(f"{what}: unknown segment {a['seg']}")
                    return 0.0
                return (s["from"] + (s["frames"] if a.get("edge") == "end" else 0)) / fps + off
            if "time" in a:
                t = tl.src_to_out(a.get("src", default_src), float(a["time"]))
                if t is None:
                    errors.append(f"{what}: cannot map source time {a['time']}")
                    return 0.0
                return t + off
            if "beat" in a:
                if not beat_grid:
                    errors.append(f"{what}: beat anchor but the music has no beat grid")
                    return 0.0
                return beat_grid[max(min(int(a["beat"]), len(beat_grid) - 1), 0)] + off
            if "t" in a:
                return float(a["t"]) + off
        errors.append(f"{what}: bad anchor {a!r}")
        return 0.0

    def span(item: dict, what: str, default_dur: float = 2.0) -> tuple[int, int]:
        t0 = anchor(item.get("at", 0), what)
        if "until" in item:
            t1 = anchor(item["until"], what)
        else:
            t1 = t0 + float(item.get("dur", default_dur))
        t0 = min(max(t0, 0.0), total)
        t1 = min(max(t1, t0 + 1 / fps), total) if not item.get("allow_overrun") else max(t1, t0 + 1 / fps)
        f0 = round(t0 * fps)
        return f0, max(1, round(t1 * fps) - f0)

    catalogue = read_json(REGISTRY / "components.json", default={})
    known = set(catalogue.get("components", {}).keys())
    custom = {p.stem for p in (project / "custom").glob("*.tsx")}
    layers = []
    for li, L in enumerate(plan.get("layers", [])):
        what = f"layers[{li}] ({L.get('id', L.get('type'))})"
        typ = L.get("type")
        if typ not in known and typ not in custom:
            errors.append(f"{what}: unknown component type '{typ}'. Built-ins: registry/components.json; custom: <project>/custom/{typ}.tsx")
            continue
        f0, fr = span(L, what)
        props = dict(L.get("props", {}))
        for k in ("src", "image", "video", "poster"):
            if isinstance(props.get(k), str) and not props[k].startswith(("http://", "https://", "data:")):
                if not (project / props[k]).exists():
                    errors.append(f"{what}: file not found: {props[k]}")
        if typ not in custom:
            from . import icons
            errors += [f"{what}: {m}" for m in map(icons.problem, icons.used(typ, props)) if m]
        layers.append({"id": L.get("id", f"L{li}"), "type": typ, "custom": typ in custom and typ not in known,
                       "from": f0, "frames": fr, "track": int(L.get("track", 10 + li)), "props": props,
                       "covers": bool(L.get("covers", catalogue.get("components", {}).get(typ, {}).get("covers", False))),
                       "claims": L.get("claims", []), "evidence": L.get("evidence", []), "enter": L.get("enter"), "exit": L.get("exit"),
                       "behindSubject": bool(L.get("behindSubject"))})
        if L.get("behindSubject"):
            ok = any(sg.get("fg") and sg["from"] < f0 + fr and sg["from"] + sg["frames"] > f0 for sg in tl.spine)
            if not ok:
                warnings.append(f"{what}: behindSubject needs a subject cut-out for the footage under it; run `director matte <project>` first (it will render in front of the speaker until then)")

    # picture effects on the timeline (snap zoom, whip, glitch ...) and the named film look
    effects = read_json(REGISTRY / "effects.json", default={})
    fx_types = effects.get("events", {})
    fx_events = []
    for fi, e in enumerate(plan.get("fx", [])):
        what = f"fx[{fi}] ({e.get('type')})"
        spec = fx_types.get(e.get("type"))
        if not spec:
            errors.append(f"{what}: unknown picture effect. Known: {', '.join(sorted(fx_types))} (registry/effects.json)")
            continue
        f0, fr = span(e, what, default_dur=float(spec.get("dur", 0.4)))
        if spec.get("centred") and e.get("centred", True):      # these straddle a cut: `at` names the cut itself
            f0 = max(0, f0 - fr // 2)
        if not e.get("why"):
            warnings.append(f"{what}: no \"why\" given. Every effect needs a reason (what it tells the viewer); add one or remove the effect")
        fx_events.append({"type": e["type"], "from": f0, "frames": fr, "why": e.get("why", ""),
                          **{k: e[k] for k in ("intensity", "direction", "easing", "x", "y", "attack", "seed") if k in e}})
    def look_fx(name: str, k: float, what: str) -> dict:
        look = effects.get("looks", {}).get(name)
        if not look:
            errors.append(f"{what}: unknown look '{name}'. Known: {', '.join(sorted(effects.get('looks', {})))}")
            return {}
        lfx = {n: (round(v * k, 3) if isinstance(v, (int, float)) else v) for n, v in look.get("fx", {}).items()}
        lg = {}
        for n, v in look.get("grade", {}).items():
            neutral = 1.0 if n in ("contrast", "saturation", "gamma") else 0.0
            lg[n] = [round(0.5 + (c - 0.5) * k, 3) for c in v] if isinstance(v, list) else round(neutral + (v - neutral) * k, 3)
        return {**lfx, **({"grade": lg} if lg else {})}

    grade = dict(plan.get("grade", {}))
    if grade.get("look"):                                         # one look for the whole video; lookAmount 0..1.5
        grade["fx"] = {**look_fx(grade["look"], float(grade.get("lookAmount", 1.0)), "grade.look"), **grade.get("fx", {})}
    ranges = []
    for gi, g in enumerate(grade.get("looks", [])):               # a look for one passage only (a flashback, an archive section)
        what = f"grade.looks[{gi}] ({g.get('look')})"
        f0, fr = span(g, what, default_dur=3.0)
        ranges.append({"look": g.get("look"), "from": f0, "frames": fr, "fx": {**look_fx(g.get("look", ""), float(g.get("amount", 1.0)), what), **g.get("fx", {})}})
    grade["ranges"] = ranges

    audio_plan = plan.get("audio", {})
    music, sfx = [], []
    for mi_, m in enumerate(audio_plan.get("music", [])):
        what = f"audio.music[{mi_}]"
        if not (project / m["path"]).exists():
            errors.append(f"{what}: file not found: {m['path']}")
        t0 = anchor(m.get("at", 0), what)
        t1 = anchor(m["until"], what) if "until" in m else total
        music.append({**m, "at": round(t0, 3), "until": round(t1, 3)})
    for si, s in enumerate(audio_plan.get("sfx", [])):
        what = f"audio.sfx[{si}]"
        if not (project / s["path"]).exists():
            errors.append(f"{what}: file not found: {s['path']}")
        sfx.append({**s, "at": round(max(anchor(s.get("at", 0), what), 0), 3)})

    silences = []
    for si, z in enumerate(audio_plan.get("silence", [])):
        t0 = anchor(z.get("at", 0), f"audio.silence[{si}]")
        silences.append({"at": round(max(t0, 0), 3), "dur": float(z.get("dur", 0.5)), "fade": float(z.get("fade", 0.06)), "keep_sfx": bool(z.get("keep_sfx", False)), "why": z.get("why", "")})

    cap = plan.get("captions", {"enabled": True})
    lines = []
    for ci, c in enumerate(cap.get("lines", []) or []):
        f0, fr = span(c, f"captions.lines[{ci}]")
        lines.append({"from": f0, "frames": fr, "text": c["text"]})

    resolved = {
        "meta": {"title": meta.get("title", pj["title"]), "platform": platform, "width": W, "height": H, "fps": fps,
                 "durationInFrames": tl.frames, "duration": round(total, 3), "safe": meta.get("safe", preset["safe"]),
                 "target_duration": meta.get("target_duration", pj.get("target_duration")), "language": pj.get("language"),
                 "background": meta.get("background", "#000000"), "loop": meta.get("loop", False)},
        "theme": plan.get("theme", {}),
        "grade": grade, "fx": fx_events,
        "spine": tl.spine, "layers": sorted(layers, key=lambda l: l["track"]),
        "captions": {**{k: v for k, v in cap.items() if k != "lines"}, "lines": lines, "pages": []},
        "audio": {"music": music, "sfx": sfx, "silence": silences, "dialogue": audio_plan.get("dialogue", {}), "mix": audio_plan.get("mix", {}),
                  "fade": edit["audio_fade"]},
        "wordmap": tl.wordmap, "edit": edit,
        "cover": plan.get("cover", {}),
        "errors": errors, "warnings": warnings,
    }
    from .captions import build_pages
    resolved["captions"]["pages"] = build_pages(resolved)
    if write:
        write_json(project / "plan" / "resolved.json", resolved)
    return resolved


def report(project: Path, resolved: dict) -> str:
    m = resolved["meta"]
    fps = m["fps"]
    out = [f"Plan: {m['title']}  {m['width']}x{m['height']}@{fps:g}  platform={m['platform']}",
           f"Duration: {m['duration']:.2f}s" + (f"  (target {m['target_duration']}s, delta {m['duration'] - m['target_duration']:+.2f}s)" if m.get("target_duration") else "")]
    cuts = sum(1 for s in resolved["spine"] if s["kind"] == "aroll")
    out.append(f"Spine: {len(resolved['spine'])} segments ({cuts} a-roll), {len(resolved['layers'])} layers, "
               f"{len(resolved['captions']['pages'])} caption pages, {len(resolved['audio']['music'])} music, {len(resolved['audio']['sfx'])} sfx")
    cur = None
    for s in resolved["spine"]:
        if s["entry"] != cur:
            cur = s["entry"]
            segs = [x for x in resolved["spine"] if x["entry"] == cur]
            t0, t1 = segs[0]["from"] / fps, (segs[-1]["from"] + segs[-1]["frames"]) / fps
            txt = " ".join(w["w"] for w in resolved["wordmap"] if any(w["seg"] == x["id"] for x in segs))
            kind = "gap" if s["kind"] == "gap" else f"{s['src']} x{len(segs)}"
            out.append(f"  {fmt_time(t0)}-{fmt_time(t1)} [{cur}] {kind}: {txt[:110]}{'...' if len(txt) > 110 else ''}")
    for L in resolved["layers"]:
        out.append(f"  layer {fmt_time(L['from'] / fps)} +{L['frames'] / fps:.2f}s  {L['type']} ({L['id']})")
    for w in resolved["warnings"]:
        out.append(f"WARNING: {w}")
    for e in resolved["errors"]:
        out.append(f"ERROR: {e}")
    return "\n".join(out)
