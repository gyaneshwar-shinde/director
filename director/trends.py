"""Dated trend registry (registry/trends.json): what current editing formats were observed, where, when, and on what evidence.
Entries record what a source page says. They never carry invented numbers and never claim that a technique makes a video go viral."""
from __future__ import annotations

import re
from datetime import date

from .common import REGISTRY, die, read_json, write_json

PATH = REGISTRY / "trends.json"
APPROVED = ["TikTok Creative Center", "TikTok", "Instagram", "YouTube", "CapCut", "Adobe", "Storyblocks", "Motion Array", "Mixkit", "Behance", "Vimeo"]
BANNED = re.compile(r"guarantee|go(es)? viral|will go viral|viral formula|proven to", re.I)


def load() -> dict:
    return read_json(PATH, default={"_doc": "", "entries": [], "unreachable": []})


def show(q: str | None = None) -> None:
    reg = load()
    rows = [e for e in reg["entries"] if not q or q.lower() in (" ".join(e["techniques"] + e["categories"]) + e["source"] + e.get("notes", "")).lower()]
    for e in sorted(rows, key=lambda e: e["observed"], reverse=True):
        print(f"{e['observed']}  {e['source']:<12} [{e['evidence_type']}]  {', '.join(e['techniques'][:5])}\n            for: {', '.join(e['categories'][:5]) or '-'}\n            {e['url']}")
    print(f"\n{len(rows)} of {len(reg['entries'])} entries. Evidence is what the page says, restated; none of it proves a technique performs.")


def add(source: str, url: str, techniques: list[str], categories: list[str], evidence: str | None, evidence_type: str, published: str | None, notes: str | None) -> dict:
    if not (source and url and techniques):
        die("trends add needs --source, --url and --techniques")
    if not any(a.lower() in source.lower() for a in APPROVED):
        die(f"'{source}' is not an approved trend source. Approved: {', '.join(APPROVED)}")
    text = " ".join([evidence or "", notes or ""])
    if BANNED.search(text):
        die("an entry may not claim that a technique guarantees results or virality; record what the page says and stop there")
    if evidence_type == "none" and re.search(r"\d+\s?%|\d+(\.\d+)?\s?(m|k|million|billion)\b", evidence or "", re.I):
        die("a number needs its evidence type ('platform statement' or 'usage count shown on page'), not 'none'")
    reg = load()
    e = {"id": re.sub(r"[^a-z0-9]+", "-", f"{source}-{techniques[0]}".lower()).strip("-") + "-" + date.today().isoformat(), "source": source, "url": url, "observed": date.today().isoformat(),
         "published": published, "techniques": techniques, "categories": categories or [], "evidence_type": evidence_type, "evidence": evidence, "notes": notes or ""}
    reg["entries"].append(e)
    write_json(PATH, reg)
    return e


def stale(days: int = 120) -> list[dict]:
    today = date.today()
    return [e for e in load()["entries"] if (today - date.fromisoformat(e["observed"])).days > days]
