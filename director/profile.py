"""Persistent creative memory: the creator's evolving preferences, plus a log of feedback and decisions.
Read at the start of every production; updated whenever the creator reacts to a result."""
from __future__ import annotations

import json

from .common import PROFILE_DIR, now_iso, read_json, write_json

PATH = PROFILE_DIR / "creative_profile.json"
LOG = PROFILE_DIR / "feedback.jsonl"
EMPTY = {
    "_doc": "Creative profile for DIRECTOR. Facts here override generic defaults. Empty sections mean 'no stated preference yet': decide from the brief and references, do not invent a house style.",
    "identity": {"creator": "", "channel": "", "niche": "", "audience": "", "languages": [], "tone": ""},
    "brand": {"colors": {}, "fonts": {}, "logo": "", "handle": ""},
    "captions": {}, "pacing": {}, "grade": {}, "sound": {}, "graphics": {}, "platform_defaults": {},
    "do": [], "dont": [], "approved_decisions": [],
}


def load() -> dict:
    return read_json(PATH, default=json.loads(json.dumps(EMPTY)))


def set_key(key: str, value: str):
    p = load()
    try:
        v = json.loads(value)
    except Exception:
        v = value
    node = p
    parts = key.split(".")
    for k in parts[:-1]:
        node = node.setdefault(k, {})
    node[parts[-1]] = v
    p["updated"] = now_iso()
    write_json(PATH, p)


def learn(text: str, verdict: str, area: str | None, project: str | None):
    PROFILE_DIR.mkdir(parents=True, exist_ok=True)
    rec = {"when": now_iso(), "verdict": verdict, "area": area or "general", "project": project, "text": text}
    with open(LOG, "a") as f:
        f.write(json.dumps(rec, ensure_ascii=False) + "\n")
    p = load()
    tag = f"[{area}] " if area else ""
    if verdict == "liked" and text not in p["approved_decisions"]:
        p["approved_decisions"].append(tag + text)
    elif verdict == "rejected":
        p["dont"].append(tag + text)
    elif verdict == "correction":
        p["do"].append(tag + text)
    p["updated"] = now_iso()
    write_json(PATH, p)


def history(n: int = 30) -> list[dict]:
    if not LOG.exists():
        return []
    return [json.loads(l) for l in LOG.read_text().splitlines()[-n:] if l.strip()]


def cli(a):
    if a.action == "show":
        print(json.dumps(load(), indent=2, ensure_ascii=False))
        h = history(12)
        if h:
            print("\nRecent feedback:")
            for r in h:
                print(f"  {r['when'][:10]} {r['verdict']:10} [{r['area']}] {r['text']}")
    elif a.action == "set":
        set_key(a.key, a.value)
        print(f"set {a.key}")
    elif a.action == "learn":
        learn(a.key, a.verdict, a.area, a.project)
        print("recorded")
    elif a.action == "history":
        for r in history(200):
            print(json.dumps(r, ensure_ascii=False))
