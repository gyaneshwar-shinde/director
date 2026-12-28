"""Caption building: word-synced on-screen pages for the renderer, plus SRT / VTT / ASS sidecar files."""
from __future__ import annotations

import re
from pathlib import Path

STYLE_DEFAULTS = {
    "mode": "page",            # page: group visible, active word highlighted | word: one word at a time | build: words accumulate
    "maxWords": 4, "maxChars": 18, "lines": 2, "uppercase": False, "punctuation": False,
    "gapBreak": 0.45, "linger": 0.25, "minDur": 0.28, "sentenceBreak": True, "clauseBreak": True,
}
END_PUNCT = re.compile(r"[.?!।…]+[\"')\]]*$")
NUMERIC = re.compile(r"\d")


def _clean(text: str, style: dict) -> str:
    t = text
    if not style["punctuation"]:
        t = re.sub(r"[,.;:।\"“”…]+$", "", t)
        t = re.sub(r"^[\"“”(]+", "", t)
    if style["uppercase"]:
        t = t.upper()
    return t


def build_pages(resolved: dict) -> list[dict]:
    cap = resolved["captions"]
    if not cap.get("enabled", True) or cap.get("lines"):
        return []
    style = {**STYLE_DEFAULTS, **cap.get("style", {})}
    fps = resolved["meta"]["fps"]
    total = resolved["meta"]["durationInFrames"]
    emph_idx = {(e.get("src"), e["word"]) if isinstance(e, dict) else (None, e) for e in cap.get("emphasis", []) if not isinstance(e, str)}
    emph_txt = {e.lower() for e in cap.get("emphasis", []) if isinstance(e, str)}
    hide = []
    ids = set(cap.get("hide_during", []))
    for L in resolved["layers"]:
        if L["id"] in ids or (cap.get("hide_under_covers") and L.get("covers")):
            hide.append((L["from"] / fps, (L["from"] + L["frames"]) / fps))
    words = [w for w in resolved["wordmap"] if w["w"].strip() and not any(a <= w["s"] < b for a, b in hide)]

    budget = style["maxChars"] * style["lines"]
    pages, cur, chars = [], [], 0
    for k, w in enumerate(words):
        txt = _clean(w["w"], style)
        if not txt:
            continue
        item = {"text": txt, "s": w["s"], "e": w["e"], "i": w["i"],
                "emph": ((None, w["i"]) in emph_idx or (w["src"], w["i"]) in emph_idx
                         or re.sub(r"[^\w]", "", txt.lower()) in emph_txt
                         or (cap.get("auto_emphasis_numbers", True) and bool(NUMERIC.search(txt))))}
        if cur and (len(cur) >= style["maxWords"] or chars + 1 + len(txt) > budget
                    or w["s"] - cur[-1]["e"] > style["gapBreak"]
                    or (style["mode"] == "word")):
            pages.append(cur)
            cur, chars = [], 0
        cur.append(item)
        chars += len(txt) + (1 if chars else 0)
        if (style["sentenceBreak"] and END_PUNCT.search(w["w"])) or (style["clauseBreak"] and len(cur) >= 2 and re.search(r"[,;:]$", w["w"])):
            pages.append(cur)
            cur, chars = [], 0
    if cur:
        pages.append(cur)

    out = []
    for pi, pg in enumerate(pages):
        s = pg[0]["s"]
        nxt = pages[pi + 1][0]["s"] if pi + 1 < len(pages) else total / fps
        e = min(max(pg[-1]["e"] + style["linger"], s + style["minDur"]), nxt)
        for a, b in hide:
            if s < a < e:
                e = a
        f0 = round(s * fps)
        fr = max(1, round(e * fps) - f0)
        out.append({"from": f0, "frames": fr, "text": " ".join(x["text"] for x in pg),
                    "words": [{"text": x["text"], "from": max(round(x["s"] * fps) - f0, 0),
                               "to": max(round(x["e"] * fps) - f0, 1), "emph": x["emph"], "i": x["i"]} for x in pg]})
    return out


# ---- sidecar subtitle files -------------------------------------------------------------------------

def _cues(resolved: dict, max_chars: int = 42, max_lines: int = 2, max_dur: float = 6.0) -> list[tuple[float, float, str]]:
    cap = resolved["captions"]
    fps = resolved["meta"]["fps"]
    if cap.get("lines"):
        return [(l["from"] / fps, (l["from"] + l["frames"]) / fps, l["text"]) for l in cap["lines"]]
    cues, cur = [], []
    words = [w for w in resolved["wordmap"] if w["w"].strip()]
    for k, w in enumerate(words):
        cur.append(w)
        text = " ".join(x["w"] for x in cur)
        nxt = words[k + 1] if k + 1 < len(words) else None
        if (nxt is None or END_PUNCT.search(w["w"]) or (nxt["s"] - w["e"]) > 0.7
                or len(text) + 1 + len(nxt["w"]) > max_chars * max_lines or nxt["e"] - cur[0]["s"] > max_dur):
            end = min(w["e"] + 0.2, nxt["s"]) if nxt else w["e"] + 0.2
            cues.append((cur[0]["s"], end, text))
            cur = []
    return cues


def _wrap(text: str, max_chars: int) -> str:
    if len(text) <= max_chars:
        return text
    ws = text.split()
    best, bi = 1e9, 1
    for i in range(1, len(ws)):
        d = abs(len(" ".join(ws[:i])) - len(" ".join(ws[i:])))
        if d < best:
            best, bi = d, i
    return " ".join(ws[:bi]) + "\n" + " ".join(ws[bi:])


def _ts(t: float, sep: str) -> str:
    ms = round(t * 1000)
    h, ms = divmod(ms, 3600000)
    m, ms = divmod(ms, 60000)
    s, ms = divmod(ms, 1000)
    return f"{h:02d}:{m:02d}:{s:02d}{sep}{ms:03d}"


def export(resolved: dict, outdir: Path, stem: str = "captions") -> list[Path]:
    outdir.mkdir(parents=True, exist_ok=True)
    cues = _cues(resolved)
    srt = "\n".join(f"{i + 1}\n{_ts(a, ',')} --> {_ts(b, ',')}\n{_wrap(t, 42)}\n" for i, (a, b, t) in enumerate(cues))
    vtt = "WEBVTT\n\n" + "\n".join(f"{_ts(a, '.')} --> {_ts(b, '.')}\n{_wrap(t, 42)}\n" for a, b, t in cues)
    paths = [outdir / f"{stem}.srt", outdir / f"{stem}.vtt", outdir / f"{stem}.ass"]
    paths[0].write_text(srt)
    paths[1].write_text(vtt)
    paths[2].write_text(ass(resolved))
    return paths


def _ass_ts(t: float) -> str:
    cs = round(t * 100)
    h, cs = divmod(cs, 360000)
    m, cs = divmod(cs, 6000)
    s, cs = divmod(cs, 100)
    return f"{h}:{m:02d}:{s:02d}.{cs:02d}"


def _ass_color(hexc: str) -> str:
    h = hexc.lstrip("#")
    r, g, b = h[0:2], h[2:4], h[4:6]
    return f"&H00{b}{g}{r}".upper()


def ass(resolved: dict) -> str:
    """Word-highlight ASS subtitles. Used by the ffmpeg-only fallback renderer and editable in Aegisub."""
    m = resolved["meta"]
    cap = resolved["captions"]
    st = cap.get("style", {})
    fps = m["fps"]
    W, H = m["width"], m["height"]
    size = round(st.get("size", 78) * W / 1080)
    font = st.get("font", "Inter")
    col = _ass_color(st.get("color", "#FFFFFF"))
    hi = _ass_color(st.get("highlight", "#FFD400"))
    safe = m["safe"]
    pos = st.get("position", "bottom")
    y = {"top": safe["top"] + 0.05, "center": 0.5}.get(pos, 1 - safe["bottom"] - 0.06) if isinstance(pos, str) else float(pos)
    head = f"""[Script Info]
ScriptType: v4.00+
PlayResX: {W}
PlayResY: {H}
WrapStyle: 0
ScaledBorderAndShadow: yes

[V4+ Styles]
Format: Name, Fontname, Fontsize, PrimaryColour, SecondaryColour, OutlineColour, BackColour, Bold, Italic, Underline, StrikeOut, ScaleX, ScaleY, Spacing, Angle, BorderStyle, Outline, Shadow, Alignment, MarginL, MarginR, MarginV, Encoding
Style: Cap,{font},{size},{col},{col},&H00000000,&H96000000,-1,0,0,0,100,100,0,0,1,{max(size // 14, 3)},{max(size // 30, 1)},5,{round(W * safe['left'])},{round(W * safe['right'])},0,1

[Events]
Format: Layer, Start, End, Style, Name, MarginL, MarginR, MarginV, Effect, Text
"""
    ev = []
    px, py = W // 2, round(H * y)
    if cap.get("lines"):
        for l in cap["lines"]:
            ev.append(f"Dialogue: 0,{_ass_ts(l['from'] / fps)},{_ass_ts((l['from'] + l['frames']) / fps)},Cap,,0,0,0,,{{\\pos({px},{py})}}{l['text']}")
    for pg in cap.get("pages", []):
        for wi, w in enumerate(pg["words"]):
            a = pg["from"] + (w["from"] if wi else 0)
            b = pg["from"] + (pg["words"][wi + 1]["from"] if wi + 1 < len(pg["words"]) else pg["frames"])
            if b <= a:
                continue
            parts = [(f"{{\\c{hi}}}{x['text']}{{\\c{col}}}" if j == wi else x["text"]) for j, x in enumerate(pg["words"])]
            text = " ".join(parts)
            # balance to two lines when long
            plain = pg["text"]
            if len(plain) > st.get("maxChars", 18) and len(pg["words"]) > 1:
                k = len(_wrap(plain, st.get("maxChars", 18)).split("\n")[0].split())
                text = " ".join(parts[:k]) + "\\N" + " ".join(parts[k:])
            ev.append(f"Dialogue: 0,{_ass_ts(a / fps)},{_ass_ts(b / fps)},Cap,,0,0,0,,{{\\pos({px},{py})}}{text}")
    return head + "\n".join(ev) + "\n"
