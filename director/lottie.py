"""Lottie animations: check, clean and file them.

Sources
  Google animated emoji   searched and fetched automatically (`assets search --kind lottie`). CC BY 4.0: credit required.
  LottieFiles             the site's terms forbid automated access. The user downloads there and `assets add --licence LOTTIE`
                          files it, or connects LottieFiles' own MCP server (https://mcp.lottiefiles.com/mcp) with their account.
"""
from __future__ import annotations

import base64
import json
import re
import unicodedata
import zipfile
from collections import Counter
from pathlib import Path

from .common import CACHE, die, read_json, write_json

MAX_BYTES = 40 << 20
EMOJI_INDEX = "https://googlefonts.github.io/noto-emoji-animation/data/api.json"
EMOJI = "https://fonts.gstatic.com/s/e/notoemoji/latest"


def _read(path: Path) -> dict:
    """A Lottie document from .json or .lottie (a zip; images are embedded into the result)."""
    if path.stat().st_size > MAX_BYTES:
        die(f"{path.name}: too large for a Lottie animation")
    if not zipfile.is_zipfile(path):
        try:
            return json.loads(path.read_text("utf-8"))
        except (UnicodeDecodeError, json.JSONDecodeError):
            die(f"{path.name}: not a Lottie file (expected JSON or .lottie)")
    with zipfile.ZipFile(path) as z:
        if sum(i.file_size for i in z.infolist()) > MAX_BYTES * 2:
            die(f"{path.name}: unpacks to too much data")
        names = z.namelist()
        anims = sorted(n for n in names if re.match(r"(animations|a)/[^/]+\.json$", n))
        if not anims:
            die(f"{path.name}: no animation inside")
        first = None
        if "manifest.json" in names:
            m = json.loads(z.read("manifest.json"))
            first = (m.get("activeAnimationId") or (m.get("initial") or {}).get("animation") or ((m.get("animations") or [{}])[0]).get("id"))
        d = json.loads(z.read(next((n for n in anims if Path(n).stem == first), anims[0])))
        for a in d.get("assets", []):
            f = a.get("p")
            if isinstance(f, str) and not f.startswith("data:"):
                hit = next((n for n in names if re.match(r"(images|i)/", n) and Path(n).name == Path(f).name), None)
                if hit:
                    ext = Path(hit).suffix.lower().lstrip(".").replace("jpg", "jpeg").replace("svg", "svg+xml")
                    a.update(u="", p=f"data:image/{ext};base64,{base64.b64encode(z.read(hit)).decode()}", e=1)
        return d


def clean(d: dict) -> tuple[dict, list[str]]:
    """Validate, and remove everything that could run code or reach the network."""
    if not isinstance(d, dict) or not isinstance(d.get("layers"), list) or not all(isinstance(d.get(k), (int, float)) for k in ("fr", "op", "w", "h")):
        die("not a Lottie animation (layers, fr, op, w or h missing)")
    if d["fr"] <= 0 or d["op"] <= d.get("ip", 0) or min(d["w"], d["h"]) <= 0:
        die("broken Lottie animation (no duration, frame rate or size)")
    notes, n = [], Counter()

    def walk(o):
        if isinstance(o, list):
            for v in o: walk(v)
        elif isinstance(o, dict):
            if isinstance(o.get("x"), str):          # an After Effects expression; numeric "x" values are curves
                del o["x"]; n["expr"] += 1
            if o.get("ty") == 5 and "t" in o: n["text"] += 1
            if o.get("ef"): n["effects"] += 1
            for v in o.values(): walk(v)
    walk(d)
    for a in d.get("assets", []):
        p = a.get("p")
        if isinstance(p, str) and not p.startswith("data:"):
            a.update(u="", p="data:image/gif;base64,R0lGODlhAQABAIAAAAAAAP///yH5BAEAAAAALAAAAAABAAEAAAIBRAA7", e=1); n["img"] += 1
    if n["expr"]: notes.append(f"{n['expr']} expression(s) removed: motion they drove is now still, so check the render")
    if n["img"]: notes.append(f"{n['img']} linked image(s) not included in the file are left blank")
    if n["text"]: notes.append("contains live text: the font may differ from the original")
    if n["effects"]: notes.append("uses After Effects effects, which this player ignores")
    return d, notes


def palette(d: dict) -> list[str]:
    c = Counter()

    def walk(o):
        if isinstance(o, list):
            for v in o: walk(v)
        elif isinstance(o, dict):
            k = (o.get("c") or {}).get("k") if o.get("ty") in ("fl", "st") and isinstance(o.get("c"), dict) else None
            if k:
                for col in ([k] if isinstance(k[0], (int, float)) else [f["s"] for f in k if isinstance(f, dict) and isinstance(f.get("s"), list)]):
                    c["#" + "".join(f"{int(min(max(v, 0), 1) * 255 + 0.5):02X}" for v in col[:3])] += 1
            for v in o.values(): walk(v)
    walk(d)
    return [h for h, _ in c.most_common(10)]


def install(src: Path, dst: Path) -> dict:
    """Clean `src` and write it to `dst` (.json). Returns what a planner needs to know."""
    d, notes = clean(_read(src))
    dst.parent.mkdir(parents=True, exist_ok=True)
    dst.write_text(json.dumps(d, separators=(",", ":"), ensure_ascii=False), "utf-8")
    return {"width": d["w"], "height": d["h"], "fps": round(d["fr"], 2), "duration": round((d["op"] - d.get("ip", 0)) / d["fr"], 2), "colors": palette(d), "notes": notes}


def _emoji_index(get) -> list[dict]:
    p = CACHE / "notoemoji.json"
    d = read_json(p, default={})
    if not d:
        d = get(EMOJI_INDEX).json()
        write_json(p, d)
    return d["icons"]


def emoji_search(q: str, limit: int, get) -> list[dict]:
    words = [w for w in re.findall(r"[a-z0-9]+", q.lower()) if len(w) > 1]
    out = []
    for it in _emoji_index(get):
        tag = " ".join(it["tags"]).replace(":", " ").replace("-", " ").strip().lower()
        uni = " ".join(unicodedata.name(chr(int(c, 16)), "") for c in it["codepoint"].split("_")).lower()
        s = sum(3 if w in tag.split() else 2 if w in uni.split() else 1 if len(w) > 3 and w[:-1] in tag else 0 for w in words)
        if s:
            out.append((s - 0.1 * len(tag.split()), it, tag))
    out.sort(key=lambda x: (-x[0], -x[1].get("popularity", 0)))
    return [{"pid": it["codepoint"], "title": tag, "url": f"{EMOJI}/{it['codepoint']}/lottie.json", "preview": f"{EMOJI}/{it['codepoint']}/512.png"} for _, it, tag in out[:limit]]
