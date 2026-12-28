"""Where recorded music and sound effects come from.

Mixkit      searched and fetched by this module, a few candidates per request. Mixkit's User Terms (clause 9) forbid
            using scripts to mass-download or copy the library, so there is a hard cap per call and no "download
            everything" mode; files are kept in the local library and never redistributed.
Pixabay     no script access (bot wall; terms forbid scraping). Download by hand into library/audio/inbox/pixabay/.
YouTube Audio Library   exists only inside a signed-in YouTube Studio. Download by hand into
            library/audio/inbox/youtube-audio-library/ (or .../youtube-audio-library-cc-by/ for tracks that need credit).
`director library scan` files, analyses and licences whatever is in the inbox.
"""
from __future__ import annotations

import html
import re
import time
from pathlib import Path

import requests

from . import musiclib as ml
from .common import CACHE, die, info, read_json, write_json

BASE = "https://mixkit.co"
UA = {"User-Agent": "Mozilla/5.0 (compatible; media-tool/1.0)"}
MAX_PER_CALL = 8            # see module docstring: on-demand candidates only
PAUSE = 1.2                 # seconds between requests
ROOT = {"music": "free-stock-music", "sfx": "free-sound-effects"}
_last = [0.0]


def _get(url: str, binary: bool = False):
    wait = PAUSE - (time.time() - _last[0])
    if wait > 0:
        time.sleep(wait)
    r = requests.get(url, headers=UA, timeout=60)
    _last[0] = time.time()
    if r.status_code in (403, 404, 410):
        return None
    r.raise_for_status()
    return r.content if binary else r.text


def _page(path: str) -> str | None:
    """A listing page, cached for a week."""
    key = re.sub(r"[^a-z0-9]+", "_", path.lower()).strip("_")
    f = CACHE / "mixkit" / f"{key}.html"
    if f.exists() and time.time() - f.stat().st_mtime < 7 * 86400:
        return f.read_text()
    t = _get(BASE + path)
    if t is not None:
        f.parent.mkdir(parents=True, exist_ok=True)
        f.write_text(t)
    return t


def _clean(s: str) -> str:
    return re.sub(r"\s+", " ", html.unescape(re.sub(r"<[^>]+>", " ", s))).strip()


def parse_cards(page: str, kind: str) -> list[dict]:
    out = []
    for rank, c in enumerate(page.split('<div class="item-grid__item">')[1:]):
        g = lambda pat: (m.group(1) if (m := re.search(pat, c, re.S)) else "")
        pid, typ = g(r'data-audio-player-item-id-value="(\d+)"'), g(r'data-audio-player-item-type-value="(\w+)"')
        prev = g(r'data-audio-player-preview-url-value="([^"]+)"')
        if not pid or not prev or typ != kind:
            continue
        links = re.findall(r'<a class="meta-links__link"[^>]*href="/' + ROOT[kind] + r'/([^"]+)"[^>]*>(.*?)</a>', c, re.S)
        tags = []
        for href, label in links:
            tags += [w for w in re.split(r"[^a-z0-9]+", (href.rstrip("/").split("/")[-1] + " " + _clean(label)).lower()) if len(w) > 1]
        mm = re.search(r'data-test-id="duration"[^>]*>\s*(\d+):(\d+)', c)
        out.append({"pid": pid, "kind": kind, "title": _clean(g(r'<h2 class="item-grid-card__title">(.*?)</h2>')),
                    "author": re.sub(r"^by\s+", "", _clean(g(r'class="item-grid-music-preview__author">(.*?)</p>'))),
                    "tags": sorted(set(tags)), "duration": (int(mm.group(1)) * 60 + int(mm.group(2))) if mm else None, "rank": rank,
                    "download": prev if kind == "music" else re.sub(r"-preview\.mp3$", ".wav", prev), "preview": prev,
                    "modal": g(r'data-download--button-modal-url-value="([^"]+)"').replace("&amp;", "&")})
    return out


def categories(kind: str) -> list[dict]:
    """Mixkit's own category list for this kind: [{url, label}], cached for a month."""
    f = CACHE / "mixkit" / f"categories_{kind}.json"
    if f.exists() and time.time() - f.stat().st_mtime < 30 * 86400:
        return read_json(f)
    t = _get(f"{BASE}/{ROOT[kind]}/search/autocomplete/")
    try:
        import json
        cats = [{"url": c["url"], "label": c["label"]} for c in json.loads(t or "[]")]
    except Exception:
        cats = []
    if cats:
        write_json(f, cats)
    return cats


def _paths(kind: str, want: dict[str, float], max_pages: int) -> list[str]:
    """Listing pages worth reading for this brief, best first."""
    scored = []
    for c in categories(kind):
        words = set(re.split(r"[^a-z0-9]+", c["label"].lower())) | set(re.split(r"[^a-z0-9]+", c["url"].lower()))
        s = sum(w for t, w in want.items() if t in words)
        if s > 0:
            scored.append((s - 0.01 * len(words), c["url"]))
    scored.sort(reverse=True)
    paths = [u for _, u in scored[:max_pages]]
    direct = [t for t, w in want.items() if w == 1.0]
    for t in direct:                                  # tag / mood / free-text pages for the brief's own words
        for p in ([f"/{ROOT[kind]}/mood/{t}/", f"/{ROOT[kind]}/tag/{t}/"] if kind == "music" else []) + [f"/{ROOT[kind]}/discover/{t}/"]:
            if p not in paths and len(paths) < max_pages + 3:
                paths.append(p)
    return paths


def find(kind: str, query: str, n: int = 4, min_dur: float | None = None, max_dur: float | None = None, max_pages: int = 4,
         pids: list[str] | None = None) -> list[dict]:
    """Search Mixkit for a brief, fetch the best `n` candidates that are not in the library yet, and file them
    (analysed, licence recorded). Returns the library records. Already-held matches are not fetched again."""
    if kind not in ROOT:
        die("--kind music|sfx")
    n = min(n, MAX_PER_CALL)
    if pids:                                       # exact items chosen from `browse`
        n = min(len(pids), MAX_PER_CALL)
    want = ml._expand(query) if kind == "music" else {t: 1.0 for t in ml._words(query)}
    if kind == "sfx":
        for t in list(want):
            for i, s in enumerate(ml.SFX_KINDS.get(t, [])):
                want.setdefault(s, 0.6 if i else 1.0)
    if not want:
        die("--q required (words describing the music or the sound)")
    seen, cands = set(), []
    for pi, path in enumerate(_paths(kind, want, max_pages)):
        page = _page(path)
        if not page:
            continue
        for c in parse_cards(page, kind):
            if c["pid"] in seen:
                continue
            seen.add(c["pid"])
            if pids and c["pid"] in pids:
                min_dur = max_dur = None
            if min_dur and c["duration"] and c["duration"] < min_dur:
                continue
            if max_dur and c["duration"] and c["duration"] > max_dur:
                continue
            hay = set(c["tags"]) | set(ml._words(c["title"]))
            hay |= {h[:-1] for h in hay if h.endswith("s")}
            direct = [t for t, w in want.items() if w == 1.0]
            if kind == "sfx" and not pids and not all(t in hay or t.rstrip("s") in hay for t in direct):
                continue                                       # an effect must be what was asked for, not a near word
            c["score"] = sum(w for t, w in want.items() if t in hay) + 0.5 * max(0, 1 - c["rank"] / 36) - 0.15 * pi
            c["page"] = path
            if pids and c["pid"] not in pids:
                continue
            cands.append(c)
    cands.sort(key=lambda c: -c["score"])
    have = {i.get("source_id"): i for i in ml.load()["items"] if i["source"] == "mixkit"}
    out, authors = [], {}
    for c in cands:
        if len(out) >= n:
            break
        sid = f"{kind}:{c['pid']}"
        if sid in have:
            continue
        if kind == "music" and not pids and authors.get(c["author"], 0) >= 2:      # variety: at most two tracks per composer per call
            continue
        data = _get(c["download"], binary=True)
        if data is None and c["modal"]:
            frag = _get(BASE + c["modal"]) or ""
            m = re.search(r'data-download--modal-url-value="([^"]+)"', frag)
            if m:
                c["download"] = html.unescape(m.group(1))
                data = _get(c["download"], binary=True)
        if not data and c["preview"] != c["download"]:
            c["download"] = c["preview"]                       # the preview is the same recording as an mp3
            data = _get(c["preview"], binary=True)
        if not data:
            info(f"[mixkit] could not fetch {c['title']}")
            continue
        ext = ".wav" if c["download"].endswith(".wav") else ".mp3"
        tmp = CACHE / "mixkit" / "dl" / f"{kind}-{c['pid']}{ext}"
        tmp.parent.mkdir(parents=True, exist_ok=True)
        tmp.write_bytes(data)
        it = ml.add(tmp, kind, "mixkit", c["title"], c["author"], c["tags"], f"{BASE}/{ROOT[kind]}/download/{c['pid']}/",
                    rank=c["rank"], move=True, extra={"source_id": sid, "found_on": BASE + c["page"]})
        authors[c["author"]] = authors.get(c["author"], 0) + 1
        f = it["features"]
        voc = (f.get("vocals") or {}).get("vocals")
        info(f"[mixkit] + {it['id']}  {f.get('duration')}s" + (f" {f.get('bpm')} bpm energy {f.get('energy')}" if kind == "music" else "") + ("  (has vocals)" if voc else ""))
        out.append(it)
    if not out:
        info(f"[mixkit] nothing new for '{query}' ({len(cands)} candidates seen, the best are already in the library)" if cands else f"[mixkit] no results for '{query}'")
    return out


def browse(kind: str, query: str, max_pages: int = 4) -> list[dict]:
    """What Mixkit has for a brief, by title, without downloading anything."""
    want = ml._expand(query) if kind == "music" else {t: 1.0 for t in ml._words(query)}
    seen, out = set(), []
    for path in _paths(kind, want, max_pages):
        for c in parse_cards(_page(path) or "", kind):
            if c["pid"] not in seen:
                seen.add(c["pid"])
                out.append(c)
    return out
