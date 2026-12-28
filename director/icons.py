"""Lucide icons (ISC licence, bundled with the render engine): find one by meaning, and check names used in a plan."""
from __future__ import annotations

import difflib
import re
from functools import lru_cache

from .common import ENGINE, die, read_json


@lru_cache(maxsize=1)
def tags() -> dict[str, list[str]]:
    p = ENGINE / "node_modules" / "lucide-static" / "tags.json"
    return read_json(p, default={}) if p.exists() else {}


def search(q: str, limit: int = 12) -> list[tuple[str, list[str]]]:
    words = [w for w in re.findall(r"[a-z0-9]+", q.lower()) if len(w) > 1]
    out = []
    for name, tg in tags().items():
        parts, t = name.split("-"), [x.lower() for x in tg]
        score, hit = 0.0, 0
        if len(words) > 1 and " ".join(words) in t: score += 5
        for w in words:
            before = score
            stem = w.rstrip("s") or w
            if name in (w, stem): score += 6
            elif w in parts or stem in parts: score += 3.5
            elif w in t or stem in t: score += 2.5 + 1.5 * (1 - (t.index(w) if w in t else t.index(stem)) / len(t))          # tags are listed most central first
            elif any(stem in x.split() for x in t): score += 1.5
            elif len(stem) > 3 and any(x.startswith(stem) for x in parts + t): score += 1
            hit += score > before
        if score:
            out.append((score * (0.5 + 0.5 * hit / len(words)) - 0.3 * len(parts), name, tg))
    out.sort(key=lambda x: (-x[0], x[1]))
    return [(n, t) for _, n, t in out[:limit]]


def problem(name) -> str | None:
    """None when the icon exists, otherwise a message with near matches."""
    if not tags() or name in tags():
        return None
    near = difflib.get_close_matches(str(name), tags(), 4, 0.6) or [n for n, _ in search(str(name).replace("-", " "), 4)]
    return f"unknown icon '{name}'" + (f"; did you mean {', '.join(near)}?" if near else "; find one with `director icons --q <meaning>`")


def used(typ: str, props: dict) -> list:
    if typ == "Icon":
        return [props.get("name")]
    if typ == "IconRow":
        return [i.get("icon") for i in props.get("items", []) if isinstance(i, dict)]
    if typ == "List":
        return [i for i in props.get("icons", []) if i]
    return []


def cli(a):
    if not tags():
        die("Lucide is not installed. Run: director setup")
    for q in a.q:
        print(f"# {q}")
        hits = search(q, a.limit)
        for n, t in hits:
            print(f"  {n:28} {', '.join(t[:7])}")
        if not hits:
            print("  nothing; try another word for the same idea")
