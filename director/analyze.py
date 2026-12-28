"""Content analysis for the editor: sentences, pauses, fillers, repetitions, false starts, pace, picture stats.
Produces analysis.json (machine) and transcript.md (what the agent reads to make editorial decisions)."""
from __future__ import annotations

import re
from difflib import SequenceMatcher
from pathlib import Path

from .common import ffmpeg, fmt_time, info, read_json, run, write_json

# Conservative: only sounds that are never content. Discourse markers ("like", "so", "matlab") are listed
# separately as *soft* candidates for the agent to judge in context.
HARD_FILLERS = {"um", "umm", "uh", "uhh", "uhm", "er", "erm", "ah", "ahh", "hmm", "hm", "mm", "mmm", "eh",
                "अं", "अम", "उम", "आं", "हम्म", "ऊं", "उह"}
SOFT_FILLERS = {"like", "basically", "actually", "literally", "right", "okay", "ok", "so", "well", "yeah",
                "matlab", "मतलब", "toh", "तो", "haan", "हां", "हाँ", "na", "ना", "यानी", "yaani", "अच्छा", "accha"}
SOFT_PHRASES = [("you", "know"), ("i", "mean"), ("sort", "of"), ("kind", "of")]
SENT_END = re.compile(r"[.?!।…]+[\"')\]]*$")


def norm(w: str) -> str:
    return re.sub(r"[^\w\u0900-\u097F']+", "", w.lower())


def sentences(words: list[dict], gap_break: float = 0.9, max_words: int = 45) -> list[dict]:
    out, cur = [], []
    for k, w in enumerate(words):
        cur.append(w)
        nxt = words[k + 1] if k + 1 < len(words) else None
        gap = (nxt["s"] - w["e"]) if nxt else 0
        if nxt is None or SENT_END.search(w["w"]) or gap >= gap_break or len(cur) >= max_words:
            out.append({"id": len(out), "w0": cur[0]["i"], "w1": cur[-1]["i"], "s": cur[0]["s"], "e": cur[-1]["e"],
                        "text": " ".join(x["w"] for x in cur)})
            cur = []
    return out


def picture_stats(video: Path, duration: float, samples: int = 24) -> dict:
    """Average luma / saturation so the agent can decide on correction before a creative grade."""
    step = max(duration / samples, 0.5)
    p = run([ffmpeg(), "-hide_banner", "-nostdin", "-i", str(video), "-vf",
             f"fps=1/{step:.3f},scale=320:-2,signalstats,metadata=print:file=-", "-an", "-f", "null", "-"], check=False)
    vals: dict[str, list[float]] = {}
    for k, v in re.findall(r"lavfi\.signalstats\.(\w+)=([\d.]+)", p.stdout):
        vals.setdefault(k, []).append(float(v))
    avg = lambda k: round(sum(vals[k]) / len(vals[k]), 2) if vals.get(k) else None
    st = {"luma_avg": avg("YAVG"), "luma_min": avg("YMIN"), "luma_max": avg("YMAX"), "luma_low": avg("YLOW"),
          "luma_high": avg("YHIGH"), "sat_avg": avg("SATAVG"), "u_avg": avg("UAVG"), "v_avg": avg("VAVG")}
    notes = []
    if st["luma_avg"] is not None:
        if st["luma_avg"] < 75: notes.append("underexposed: lift exposure/gamma")
        if st["luma_avg"] > 170: notes.append("bright: pull exposure down")
        if st["luma_high"] and st["luma_low"] is not None and st["luma_high"] - st["luma_low"] < 110:
            notes.append("flat contrast: add contrast")
        if st["sat_avg"] is not None and st["sat_avg"] < 25: notes.append("low saturation")
        if st["u_avg"] and st["v_avg"]:
            if st["v_avg"] - 128 > 8 and 128 - st["u_avg"] > 4: notes.append("warm cast: cool slightly")
            if st["u_avg"] - 128 > 8: notes.append("cool/blue cast: warm slightly")
    st["notes"] = notes
    return st


def analyze(project: Path, pause_min: float = 0.35) -> dict:
    pj = read_json(project / "project.json")
    result = {"sources": {}}
    md = [f"# Transcript: {pj['title']}", "",
          "Sentence lines: `[S<id> | start-end | w<first>-w<last> | dur | wpm]`. Use word indexes in the plan "
          "(`{\"src\":\"A\",\"words\":[first,last]}`). Flags: ~~word~~ = hard filler, (pause N s) = removable gap, "
          "{REPEAT}/{RESTART} = likely retake of the next sentence.", ""]
    for key, s in pj["sources"].items():
        wp = project / "work" / f"{key}.words.json"
        if not wp.exists():
            continue
        d = read_json(wp)
        words = d["words"]
        sents = sentences(words)
        fillers, soft, pauses, repeats = [], [], [], []
        for k, w in enumerate(words):
            n = norm(w["w"])
            if n in HARD_FILLERS:
                fillers.append(w["i"])
            elif n in SOFT_FILLERS:
                soft.append(w["i"])
            if k + 1 < len(words):
                n2 = norm(words[k + 1]["w"])
                if (n, n2) in SOFT_PHRASES:
                    soft += [w["i"], words[k + 1]["i"]]
                if n and n == n2 and n not in {"very", "really", "so", "no", "बहुत"}:
                    repeats.append({"type": "word", "drop": [w["i"]], "text": w["w"]})
                if k + 3 < len(words) and n and n2 and (n, n2) == (norm(words[k + 2]["w"]), norm(words[k + 3]["w"])):
                    repeats.append({"type": "bigram", "drop": [w["i"], words[k + 1]["i"]], "text": f"{w['w']} {words[k+1]['w']}"})
                gap = words[k + 1]["s"] - w["e"]
                if gap >= pause_min:
                    pauses.append({"after": w["i"], "s": w["e"], "e": words[k + 1]["s"], "dur": round(gap, 2)})
        # false starts / retakes: a sentence whose opening is repeated by the next one
        restarts = []
        for a, b in zip(sents, sents[1:]):
            ta = [norm(x) for x in a["text"].split()]
            tb = [norm(x) for x in b["text"].split()]
            if len(ta) < 2:
                continue
            k = min(len(ta), len(tb), 8)
            ratio = SequenceMatcher(None, ta[:k], tb[:k]).ratio()
            whole = SequenceMatcher(None, ta, tb).ratio()
            if whole > 0.8:
                restarts.append({"sentence": a["id"], "kind": "REPEAT", "similarity": round(whole, 2)})
            elif ratio > 0.74 and (len(ta) <= len(tb) or not SENT_END.search(a["text"])):
                restarts.append({"sentence": a["id"], "kind": "RESTART", "similarity": round(ratio, 2)})
        rmap = {r["sentence"]: r["kind"] for r in restarts}
        lead = words[0]["s"] if words else 0
        tail = (d["duration"] - words[-1]["e"]) if words else 0
        speech = sum(w["e"] - w["s"] for w in words)
        pause_total = sum(p["dur"] for p in pauses)
        stats = {"duration": d["duration"], "words": len(words), "sentences": len(sents),
                 "wpm": round(len(words) / max((words[-1]["e"] - words[0]["s"]) / 60, 1e-6), 1) if words else 0,
                 "pause_total": round(pause_total, 2), "removable_pause": round(sum(max(p["dur"] - 0.15, 0) for p in pauses), 2),
                 "lead_silence": round(lead, 2), "tail_silence": round(tail, 2), "speech_time": round(speech, 2),
                 "hard_fillers": len(fillers), "low_confidence_words": [w["i"] for w in words if w.get("p", 1) < 0.5]}
        src_res = {"stats": stats, "sentences": sents, "fillers": fillers, "soft_fillers": sorted(set(soft)),
                   "pauses": pauses, "repeats": repeats, "restarts": restarts}
        if s.get("mezz"):
            src_res["picture"] = picture_stats(project / s["mezz"], s["duration"])
        result["sources"][key] = src_res

        md += [f"## Source {key}  ({fmt_time(d['duration'])}, {len(words)} words, {stats['wpm']} wpm, language {d.get('language')})",
               f"Pauses >= {pause_min}s: {len(pauses)} totalling {stats['pause_total']}s. Hard fillers: {len(fillers)}. "
               f"Retake candidates: {len(restarts)}. Low-confidence words (verify spelling): {len(stats['low_confidence_words'])}.", ""]
        fset, pmap, low = set(fillers), {p["after"]: p for p in pauses}, set(stats["low_confidence_words"])
        for st in sents:
            toks = []
            for i in range(st["w0"], st["w1"] + 1):
                w = words[i]
                t = w["w"]
                if i in fset: t = f"~~{t}~~"
                elif i in low: t = f"{t}(?)"
                toks.append(t)
                if i in pmap and i != st["w1"]:
                    toks.append(f"(pause {pmap[i]['dur']}s)")
            dur = st["e"] - st["s"]
            wpm = round((st["w1"] - st["w0"] + 1) / max(dur / 60, 1e-6))
            flag = f" {{{rmap[st['id']]}}}" if st["id"] in rmap else ""
            md.append(f"[S{st['id']} | {fmt_time(st['s'])}-{fmt_time(st['e'])} | w{st['w0']}-w{st['w1']} | {dur:.1f}s | {wpm}wpm]{flag} "
                      + " ".join(toks))
            if st["w1"] in pmap:
                md.append(f"    (pause {pmap[st['w1']]['dur']}s)")
        md.append("")
        if src_res.get("picture"):
            md += [f"Picture: {src_res['picture']}", ""]
    write_json(project / "work" / "analysis.json", result)
    (project / "work" / "transcript.md").write_text("\n".join(md))
    info(f"[analyze] wrote work/analysis.json and work/transcript.md")
    return result
