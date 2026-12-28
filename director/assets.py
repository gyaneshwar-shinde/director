"""Asset discovery with licence enforcement. Search several open / public-domain / licensed libraries behind
one interface, show candidates (with a thumbnail contact sheet for visual judgement), download the chosen ones,
and record every asset's source, author, licence and required credit in the project's ledger."""
from __future__ import annotations

import hashlib
import html
import json
import os
import re
import sys
import time
from pathlib import Path
from urllib.parse import quote

import requests

from .common import CACHE, HOME, die, ff, info, media_info, now_iso, project_path, read_json, write_json

UA = {"User-Agent": "DIRECTOR-video-pipeline/0.1 (local production tool; python-requests)"}
KIND_DIR = {"video": "assets/broll", "image": "assets/images", "audio": "assets/music", "lottie": "assets/lottie"}
ALLOWED = {"PD", "CC0", "CC-BY", "PEXELS", "PIXABAY", "MIXKIT", "YTAL", "ORIGINAL", "OWNED", "OFL", "LOTTIE"}
NEEDS_OPT_IN = {"CC-BY-SA"}


def classify(name: str = "", url: str = "") -> str:
    """Map a licence label / URL to a policy code. Anything unrecognised is UNKNOWN (and rejected)."""
    s = f"{name} {url}".lower()
    if "publicdomain/zero" in s or re.search(r"\bcc0\b|cc-zero", s): return "CC0"
    if re.search(r"-nc|noncommercial|non-commercial|by-nc", s): return "CC-NC"
    if re.search(r"-nd|noderiv", s): return "CC-ND"
    if re.search(r"by-sa|sharealike|share-alike", s): return "CC-BY-SA"
    if re.search(r"creativecommons.org/licenses/by/|\bcc[ -]by\b|attribution \d|cc-by-\d", s): return "CC-BY"
    if re.search(r"public ?domain|publicdomain|\bpdm\b|pd-|no known copyright|us government work|usgov", s): return "PD"
    if "lottie simple license" in s: return "LOTTIE"
    if "pexels" in s: return "PEXELS"
    if "pixabay" in s: return "PIXABAY"
    return "UNKNOWN"


def _strip(s) -> str:
    return re.sub(r"\s+", " ", html.unescape(re.sub(r"<[^>]+>", " ", str(s or "")))).strip()


def _get(url: str, **kw):
    r = requests.get(url, headers={**UA, **kw.pop("headers", {})}, timeout=kw.pop("timeout", 30), **kw)
    r.raise_for_status()
    return r


def _cand(provider, kind, pid, title, source_url, preview, download, lic_name, lic_url="", author="", w=None, h=None, dur=None, notes=None, extra=None):
    code = classify(lic_name, lic_url)
    return {"id": f"{provider}:{pid}", "provider": provider, "kind": kind, "title": _strip(title)[:140], "author": _strip(author)[:120],
            "source_url": source_url, "preview_url": preview, "download": download, "width": w, "height": h, "duration": dur,
            "licence": {"code": code, "name": _strip(lic_name)[:80], "url": lic_url}, "notes": notes or [], **(extra or {})}


# ---- providers -----------------------------------------------------------------------------------------

def nasa(q, kind, limit, **_):
    r = _get("https://images-api.nasa.gov/search", params={"q": q, "media_type": kind, "page_size": min(limit * 2, 40)}).json()
    out = []
    for it in r["collection"]["items"]:
        d = it["data"][0]
        desc = d.get("description", "") or ""
        notes = ["Credit NASA. Do not imply NASA endorsement; avoid NASA insignia."]
        if re.search(r"©|copyright|courtesy of|credit:\s*(?!nasa)", desc, re.I):
            notes.append("REVIEW: description mentions third-party credit/copyright; confirm it is NASA-owned")
        thumb = next((l["href"] for l in it.get("links", []) if l.get("rel") == "preview"), None)
        out.append(_cand("nasa", kind, d["nasa_id"], d.get("title", ""), f"https://images.nasa.gov/details/{quote(d['nasa_id'])}", thumb,
                         {"type": "nasa", "nasa_id": d["nasa_id"]}, "Public domain (NASA media guidelines)", "https://www.nasa.gov/nasa-brand-center/images-and-media/",
                         d.get("center", "NASA"), notes=notes, extra={"description": _strip(desc)[:300], "date": (d.get("date_created") or "")[:10]}))
    return out[:limit]


def wikimedia(q, kind, limit, **_):
    ft = {"video": "video", "image": "bitmap", "audio": "audio"}[kind]
    r = _get("https://commons.wikimedia.org/w/api.php", params={
        "action": "query", "format": "json", "generator": "search", "gsrsearch": f"{q} filetype:{ft}", "gsrnamespace": 6,
        "gsrlimit": min(limit * 2, 40), "prop": "imageinfo", "iiprop": "url|size|mime|extmetadata", "iiurlwidth": 480}).json()
    if "error" in r:
        raise RuntimeError(r["error"].get("info", "wikimedia error"))
    out = []
    for pg in sorted(r.get("query", {}).get("pages", {}).values(), key=lambda p: p.get("index", 0)):
        ii = (pg.get("imageinfo") or [{}])[0]
        em = ii.get("extmetadata", {})
        g = lambda k: _strip(em.get(k, {}).get("value", ""))
        notes = []
        if g("Restrictions"): notes.append(f"Restrictions: {g('Restrictions')}")
        if g("AttributionRequired").lower() == "true": notes.append("attribution required")
        out.append(_cand("wikimedia", kind, pg["pageid"], pg["title"].replace("File:", ""), ii.get("descriptionurl", ""), ii.get("thumburl"),
                         {"type": "url", "url": ii.get("url")}, g("LicenseShortName") or g("UsageTerms"), em.get("LicenseUrl", {}).get("value", ""),
                         g("Artist") or g("Credit"), ii.get("width"), ii.get("height"), ii.get("duration"), notes))
    return out[:limit]


def openverse(q, kind, limit, **_):
    if kind == "video":
        return []
    ep = "images" if kind == "image" else "audio"
    r = _get(f"https://api.openverse.org/v1/{ep}/", params={"q": q, "license_type": "commercial,modification", "page_size": min(limit, 20)}).json()
    out = []
    for it in r.get("results", []):
        lic = f"CC {it.get('license', '').upper()} {it.get('license_version', '')}" if it.get("license") not in ("cc0", "pdm") else it.get("license")
        out.append(_cand("openverse", kind, it["id"], it.get("title", ""), it.get("foreign_landing_url", ""), it.get("thumbnail"),
                         {"type": "url", "url": it.get("url")}, lic, it.get("license_url", ""), it.get("creator", ""), it.get("width"), it.get("height"),
                         (it.get("duration") or 0) / 1000 or None, [f"via {it.get('source')}"]))
    return out


def archive(q, kind, limit, **_):
    mt = {"video": "movies", "image": "image", "audio": "audio"}[kind]
    query = f"({q}) AND mediatype:{mt} AND (licenseurl:*publicdomain* OR licenseurl:*creativecommons.org\\/licenses\\/by\\/* OR collection:prelinger)"   # '/' must be escaped (Lucene regex delimiter)
    docs = None
    try:
        r = _get("https://archive.org/advancedsearch.php", params={"q": query, "fl[]": ["identifier", "title", "licenseurl", "creator", "collection", "year"],
                                                                    "rows": limit, "output": "json", "sort[]": "downloads desc"}).json()
        docs = r["response"]["docs"] if "response" in r else None
    except Exception:
        docs = None
    if docs is None:
        # advancedsearch (Elasticsearch-backed) is often down; the scrape API is a separate, more reliable service
        r = _get("https://archive.org/services/search/v1/scrape", params={"q": query, "fields": "identifier,title,licenseurl,creator,collection,year", "count": 100}).json()
        if "items" not in r:
            raise RuntimeError(str(r.get("error", "archive.org search error")))
        docs = r["items"][:limit]
    out = []
    for d in docs:
        cols = d.get("collection", [])
        cols = cols if isinstance(cols, list) else [cols]
        lic_url = d.get("licenseurl", "")
        lic = lic_url or ("Public domain (Prelinger Archives)" if "prelinger" in cols else "")
        out.append(_cand("archive", kind, d["identifier"], d.get("title", ""), f"https://archive.org/details/{d['identifier']}",
                         f"https://archive.org/services/img/{d['identifier']}", {"type": "archive", "identifier": d["identifier"]}, lic, lic_url,
                         d.get("creator", ""), notes=["Licence is uploader-asserted on archive.org; sanity-check the item page"], extra={"date": str(d.get("year", ""))}))
    return out


def pexels(q, kind, limit, orientation=None, **_):
    key = os.environ.get("PEXELS_API_KEY")
    if not key or kind == "audio":
        return []
    h = {"Authorization": key}
    p = {"query": q, "per_page": limit, **({"orientation": orientation} if orientation else {})}
    out = []
    if kind == "video":
        for v in _get("https://api.pexels.com/videos/search", params=p, headers=h).json().get("videos", []):
            files = sorted([f for f in v["video_files"] if f.get("file_type") == "video/mp4"], key=lambda f: f.get("height") or 0)
            out.append(_cand("pexels", kind, v["id"], v.get("url", "").rstrip("/").split("/")[-1].replace("-", " "), v["url"], v.get("image"),
                             {"type": "renditions", "files": [{"url": f["link"], "height": f.get("height"), "width": f.get("width")} for f in files]},
                             "Pexels License", "https://www.pexels.com/license/", v.get("user", {}).get("name", ""), v.get("width"), v.get("height"), v.get("duration")))
    else:
        for ph in _get("https://api.pexels.com/v1/search", params=p, headers=h).json().get("photos", []):
            out.append(_cand("pexels", kind, ph["id"], ph.get("alt", ""), ph["url"], ph["src"]["medium"], {"type": "url", "url": ph["src"]["original"]},
                             "Pexels License", "https://www.pexels.com/license/", ph.get("photographer", ""), ph.get("width"), ph.get("height")))
    return out


def pixabay(q, kind, limit, orientation=None, **_):
    key = os.environ.get("PIXABAY_API_KEY")
    if not key or kind == "audio":
        return []
    out = []
    if kind == "video":
        for v in _get("https://pixabay.com/api/videos/", params={"key": key, "q": q, "per_page": max(limit, 3)}).json().get("hits", []):
            files = sorted(v["videos"].values(), key=lambda f: f.get("height") or 0)
            out.append(_cand("pixabay", kind, v["id"], v.get("tags", ""), v["pageURL"], files[0].get("thumbnail"),
                             {"type": "renditions", "files": [{"url": f["url"], "height": f.get("height"), "width": f.get("width")} for f in files if f.get("url")]},
                             "Pixabay Content License", "https://pixabay.com/service/license-summary/", v.get("user", ""), dur=v.get("duration")))
    else:
        p = {"key": key, "q": q, "per_page": max(limit, 3), "image_type": "photo", **({"orientation": "vertical" if orientation == "portrait" else "horizontal"} if orientation else {})}
        for im in _get("https://pixabay.com/api/", params=p).json().get("hits", []):
            out.append(_cand("pixabay", kind, im["id"], im.get("tags", ""), im["pageURL"], im.get("webformatURL"), {"type": "url", "url": im.get("largeImageURL")},
                             "Pixabay Content License", "https://pixabay.com/service/license-summary/", im.get("user", ""), im.get("imageWidth"), im.get("imageHeight")))
    return out


def freesound(q, kind, limit, **_):
    key = os.environ.get("FREESOUND_API_KEY")
    if not key or kind != "audio":
        return []
    r = _get("https://freesound.org/apiv2/search/text/", params={"query": q, "token": key, "page_size": limit,
                                                                  "filter": 'license:("Creative Commons 0" OR "Attribution")',
                                                                  "fields": "id,name,username,license,previews,duration,url"}).json()
    return [_cand("freesound", kind, s["id"], s["name"], s["url"], None, {"type": "url", "url": s["previews"]["preview-hq-mp3"]}, s["license"], s["license"],
                  s.get("username", ""), dur=s.get("duration"), notes=["HQ MP3 preview (full original needs OAuth)"]) for s in r.get("results", [])]


def ccmixter(q, kind, limit, **_):
    if kind != "audio":
        return []
    r = _get("https://ccmixter.org/api/query", params={"f": "json", "search": q, "lic": "by", "limit": limit, "tags": "instrumental"}).json()
    out = []
    for u in r if isinstance(r, list) else []:
        f = next((x for x in u.get("files", []) if x.get("download_url", "").endswith(".mp3")), None)
        if f:
            out.append(_cand("ccmixter", kind, u["upload_id"], u.get("upload_name", ""), u.get("file_page_url", ""), None, {"type": "url", "url": f["download_url"]},
                             u.get("license_name", ""), u.get("license_url", ""), u.get("user_name", ""), notes=["CC music can still trigger Content ID claims; keep this ledger entry as proof"]))
    return out


def notoemoji(q, kind, limit, **_):
    """Google's animated emoji as Lottie files (CC BY 4.0)."""
    from .lottie import emoji_search
    return [_cand("notoemoji", "lottie", e["pid"], e["title"], "https://googlefonts.github.io/noto-emoji-animation/", e["preview"], {"type": "url", "url": e["url"]},
                  "CC BY 4.0", "https://creativecommons.org/licenses/by/4.0/", "Google (Animated Noto Emoji)", 1024, 1024) for e in emoji_search(q, limit, _get)]


PROVIDERS = {"notoemoji": notoemoji, "nasa": nasa, "wikimedia": wikimedia, "archive": archive, "openverse": openverse, "ccmixter": ccmixter,
             "pexels": pexels, "pixabay": pixabay, "freesound": freesound}
KEYED = {"pexels": "PEXELS_API_KEY", "pixabay": "PIXABAY_API_KEY", "freesound": "FREESOUND_API_KEY"}
DEFAULT_ORDER = {"video": ["pexels", "pixabay", "nasa", "wikimedia", "archive"], "image": ["pexels", "pixabay", "wikimedia", "nasa", "openverse"],
                 "audio": ["freesound", "ccmixter", "wikimedia", "openverse"], "lottie": ["notoemoji"]}


def available() -> dict:
    return {n: (n not in KEYED or bool(os.environ.get(KEYED[n]))) for n in PROVIDERS}


def search(q: str, kind: str, providers: list[str] | None, limit: int, orientation: str | None, allow_sa: bool) -> list[dict]:
    av = available()
    out = []
    for name in providers or DEFAULT_ORDER[kind]:
        if name not in PROVIDERS:
            info(f"[assets] unknown provider {name}")
            continue
        if not av[name]:
            continue
        res = None
        for attempt in range(3):          # public search back-ends are often briefly busy
            try:
                res = PROVIDERS[name](q, kind, limit, orientation=orientation)
                break
            except Exception as e:
                err = str(e)[:140]
                time.sleep(2.5 * (attempt + 1))
        if res is None:
            info(f"[assets] {name} unavailable after 3 tries: {err}")
            continue
        for c in res:
            code = c["licence"]["code"]
            c["usable"] = code in ALLOWED or (allow_sa and code in NEEDS_OPT_IN)
            if not c["usable"]:
                c["notes"].append(f"REJECTED by licence policy ({code})")
        out += res
    return out


def _download(url: str, dst: Path) -> Path:
    dst.parent.mkdir(parents=True, exist_ok=True)
    with requests.get(url, headers=UA, stream=True, timeout=120) as r:
        r.raise_for_status()
        with open(dst, "wb") as f:
            for chunk in r.iter_content(1 << 20):
                f.write(chunk)
    return dst


def _resolve_download(c: dict, max_height: int) -> str:
    d = c["download"]
    if d["type"] == "url":
        return d["url"]
    if d["type"] == "renditions":
        ok = [f for f in d["files"] if (f.get("height") or 0) <= max_height and (f.get("width") or 0) <= max_height * 2] or d["files"][:1]
        return max(ok, key=lambda f: f.get("height") or 0)["url"]
    if d["type"] == "nasa":
        items = [i["href"] for i in _get(f"https://images-api.nasa.gov/asset/{quote(d['nasa_id'])}").json()["collection"]["items"]]
        if c["kind"] == "video":
            for suffix in (("~large.mp4", "~medium.mp4", "~orig.mp4") if max_height <= 1080 else ("~orig.mp4", "~large.mp4")):
                for h in items:
                    if h.endswith(suffix):
                        return h.replace("http://", "https://").replace(" ", "%20")
        pref = ("~large.jpg", "~orig.jpg", "~medium.jpg", "~orig.png", "~orig.tif") if c["kind"] == "image" else ("~128k.mp3", "~orig.mp3", "~orig.wav", "~128k.m4a")
        for suffix in pref:
            for h in items:
                if h.endswith(suffix):
                    return h.replace("http://", "https://").replace(" ", "%20")
        die(f"no downloadable rendition for {c['id']}")
    if d["type"] == "archive":
        files = _get(f"https://archive.org/metadata/{d['identifier']}").json().get("files", [])
        exts = {"video": (".mp4",), "image": (".jpg", ".png"), "audio": (".mp3",)}[c["kind"]]
        cands = [f for f in files if f["name"].lower().endswith(exts)]
        if not cands:
            die(f"no usable file in archive item {d['identifier']}")
        best = sorted(cands, key=lambda f: (f.get("source") != "derivative", int(f.get("size", 0) or 0)))[0]
        return f"https://archive.org/download/{d['identifier']}/{quote(best['name'])}"
    die(f"unknown download type for {c['id']}")


def attribution(e: dict) -> str:
    lic = e["licence"]
    who = e.get("author") or e.get("provider", "")
    if lic["code"] in ("ORIGINAL", "OWNED"):
        return ""
    base = f"\"{e.get('title') or Path(e['file']).name}\" by {who}" if who else f"\"{e.get('title')}\""
    tail = {"PD": "public domain", "CC0": "CC0", "PEXELS": "Pexels License", "PIXABAY": "Pixabay Content License", "MIXKIT": lic.get("name") or "Mixkit License",
            "YTAL": "YouTube Audio Library License"}.get(lic["code"], lic["name"])
    return f"{base} ({tail}) via {e.get('provider')}: {e.get('source_url')}"


def ledger_path(project: Path) -> Path:
    return project / "assets" / "ledger.json"


def ledger_add(project: Path, entry: dict):
    led = read_json(ledger_path(project), default={"assets": []})
    led["assets"] = [a for a in led["assets"] if a["file"] != entry["file"]] + [entry]
    write_json(ledger_path(project), led)


def register_local(project: Path, file: Path, code: str, title: str = "", author: str = "", source: str = "", notes: list[str] | None = None, licence_name: str = ""):
    names = {"ORIGINAL": "Original work generated by DIRECTOR (no third-party rights)", "OWNED": "Owned / supplied by the creator"}
    relp = file.resolve().relative_to(project.resolve()).as_posix()
    e = {"file": relp, "id": f"local:{relp}", "provider": "local", "title": title or file.stem, "author": author, "source_url": source,
         "licence": {"code": code, "name": licence_name or names.get(code, code), "url": ""}, "attribution_required": code == "CC-BY",
         "commercial_ok": code in ALLOWED, "retrieved": now_iso(), "notes": notes or []}
    e["attribution"] = attribution(e)
    ledger_add(project, e)
    return e


def _file_lottie(project: Path, final: Path, mi: dict, who: dict, url: str = "", notes: list[str] | None = None) -> dict:
    code = who["licence"]["code"]
    relp = final.resolve().relative_to(project.resolve()).as_posix()
    e = {"file": relp, "kind": "lottie", **who, "download_url": url, "attribution_required": code in ("CC-BY", "CC-BY-SA"), "commercial_ok": True,
         "retrieved": now_iso(), "sha256": hashlib.sha256(final.read_bytes()).hexdigest(), **mi, "notes": (notes or []) + mi["notes"]}
    e["attribution"] = attribution(e)
    ledger_add(project, e)
    info(f"[assets] {relp}  [{code}] {mi['width']}x{mi['height']} {mi['duration']}s at {mi['fps']} fps, colours {' '.join(mi['colors']) or 'none (gradients or images)'}" + "".join(f"\n[assets]   note: {n}" for n in mi["notes"]))
    return e


def add_lottie(project: Path, file: Path, code: str, title: str = "", author: str = "", source: str = "") -> dict:
    """File a downloaded .json / .lottie animation: cleaned copy in the project, licence on record."""
    from .lottie import install
    if not file.exists():
        die(f"file not found: {file}")
    if code not in ALLOWED:
        die(f"licence {code} is not allowed by policy")
    lic = {"LOTTIE": ("Lottie Simple License (FL 9.13.21)", "https://lottiefiles.com/page/license"), "ORIGINAL": ("Original work", ""), "OWNED": ("Owned / supplied by the creator", "")}.get(code, (code, ""))
    if code == "LOTTIE" and not source:
        info("[assets] no --source given: add the animation's LottieFiles page so its licence can be checked later")
    final = project / KIND_DIR["lottie"] / (re.sub(r"[^a-z0-9]+", "-", (title or file.stem).lower()).strip("-")[:56] + ".json")
    mi = install(file, final)
    notes = ["Free LottieFiles animation: the licence keeps modified copies of the animation file under the same terms"] if code == "LOTTIE" else []
    return _file_lottie(project, final, mi, {"id": f"local:{final.name}", "provider": "lottiefiles" if code == "LOTTIE" else "local", "title": title or file.stem, "author": author, "source_url": source,
                                             "licence": {"code": code, "name": lic[0], "url": lic[1]}}, "", notes)


def fetch(project: Path, ids: list[str], max_height: int = 1080, allow_sa: bool = False) -> list[dict]:
    cands = read_json(project / "assets" / "candidates.json", default={})
    out = []
    for cid in ids:
        c = cands.get(cid)
        if not c:
            die(f"candidate {cid} not found; run assets search first")
        code = c["licence"]["code"]
        if not (code in ALLOWED or (allow_sa and code in NEEDS_OPT_IN)):
            die(f"{cid}: licence {code} ({c['licence']['name']}) is not allowed by policy" + (" (share-alike: pass --allow-sa only if the user accepts CC BY-SA terms for the video)" if code in NEEDS_OPT_IN else ""))
        url = _resolve_download(c, max_height)
        if c["kind"] == "lottie":
            from .lottie import install
            slug = re.sub(r"[^a-z0-9]+", "-", f"{c['provider']}-{c['title']}".lower()).strip("-")[:56]
            final = project / KIND_DIR["lottie"] / f"{slug}.json"
            mi = install(_download(url, CACHE / "lottie" / f"{slug}.json"), final)
            out.append(_file_lottie(project, final, mi, {k: c[k] for k in ("id", "provider", "title", "author", "source_url", "licence")}, url, c["notes"]))
            continue
        ext = Path(url.split("?")[0]).suffix.lower() or {"video": ".mp4", "image": ".jpg", "audio": ".mp3"}[c["kind"]]
        slug = re.sub(r"[^a-z0-9]+", "-", f"{c['provider']}-{c['title']}".lower()).strip("-")[:56]
        d = project / KIND_DIR[c["kind"]]
        raw = _download(url, d / f"{slug}{ext}")
        final = raw
        if c["kind"] == "video":
            mi = media_info(raw)
            if ext != ".mp4" or mi.get("vcodec") not in ("h264",) or mi.get("pix_fmt") != "yuv420p" or min(mi["width"], mi["height"]) > max_height:
                final = d / f"{slug}.mp4"
                tmp = d / f"{slug}.tmp.mp4"
                scale = f"scale='if(gt(iw,ih),-2,{max_height})':'if(gt(iw,ih),{max_height},-2)'," if min(mi["width"], mi["height"]) > max_height else ""
                ff(["-i", raw, "-vf", f"{scale}format=yuv420p", "-c:v", "libx264", "-preset", "veryfast", "-crf", "18", "-g", "15", "-an", "-movflags", "+faststart", tmp])
                raw.unlink()
                tmp.replace(final)
        elif c["kind"] == "image" and ext in (".tif", ".tiff", ".webp", ".svg", ".gif"):
            final = d / f"{slug}.jpg"
            ff(["-i", raw, "-frames:v", "1", "-q:v", "2", final])
            raw.unlink()
        mi = media_info(final)
        relp = final.resolve().relative_to(project.resolve()).as_posix()
        e = {"file": relp, "id": c["id"], "provider": c["provider"], "kind": c["kind"], "title": c["title"], "author": c["author"], "source_url": c["source_url"],
             "download_url": url, "licence": c["licence"], "attribution_required": code in ("CC-BY", "CC-BY-SA"), "commercial_ok": True,
             "retrieved": now_iso(), "sha256": hashlib.sha256(final.read_bytes()).hexdigest(), "notes": c["notes"],
             "width": mi.get("width"), "height": mi.get("height"), "duration": round(mi.get("duration", 0), 2)}
        e["attribution"] = attribution(e)
        ledger_add(project, e)
        out.append(e)
        info(f"[assets] {cid} -> {relp}  [{code}] {mi.get('width')}x{mi.get('height')} {mi.get('duration', 0):.1f}s")
    return out


def used_files(resolved: dict) -> set[str]:
    used = set()
    for L in resolved["layers"]:
        for k in ("src", "image", "video", "poster"):
            v = L["props"].get(k)
            if isinstance(v, str) and not v.startswith(("http", "data:")):
                used.add(v)
    for m in resolved["audio"]["music"] + resolved["audio"]["sfx"]:
        used.add(m["path"])
    if resolved.get("cover", {}).get("image"):
        used.add(resolved["cover"]["image"])
    return used


def ledger_check(project: Path, resolved: dict) -> list[tuple[str, str]]:
    led = {a["file"]: a for a in read_json(ledger_path(project), default={"assets": []})["assets"]}
    res = []
    used = sorted(f for f in used_files(resolved) if not f.startswith(("work/", "raw/")))
    for f in used:
        a = led.get(f)
        if not a:
            res.append(("FAIL", f"{f} is used but has no licence record in assets/ledger.json"))
        elif a["licence"]["code"] not in ALLOWED | NEEDS_OPT_IN:
            res.append(("FAIL", f"{f}: licence {a['licence']['code']} not permitted for commercial edited use"))
        elif a["licence"]["code"] == "YTAL" and resolved["meta"].get("platform", "") not in ("youtube", "shorts", "youtube_shorts") and not a.get("reviewed"):
            res.append(("WARN", f"{f}: YouTube Audio Library track in a video for {resolved['meta'].get('platform')}. YouTube's help page grants its use on YouTube only; "
                                "use a Mixkit or Pixabay track for other platforms, or mark the ledger entry reviewed if you have confirmed the licence text in Studio"))
        elif any(n.startswith("REVIEW") for n in a.get("notes", [])) and not a.get("reviewed"):
            res.append(("WARN", f"{f}: {next(n for n in a['notes'] if n.startswith('REVIEW'))}"))
    need = [led[f] for f in used if f in led and led[f].get("attribution_required")]
    if not res:
        res.append(("PASS", f"{len(used)} third-party/generated assets in use, all with an allowed licence on record; {len(need)} require on-post credit (see deliverables/credits.txt)"))
    return res


def credits(project: Path, resolved: dict) -> str:
    led = {a["file"]: a for a in read_json(ledger_path(project), default={"assets": []})["assets"]}
    used = [led[f] for f in sorted(used_files(resolved)) if f in led]
    req = [a for a in used if a.get("attribution_required")]
    opt = [a for a in used if not a.get("attribution_required") and a.get("attribution")]
    lines = []
    if req:
        lines += ["REQUIRED CREDITS (include in the post description):"] + [f"- {a['attribution']}" for a in req] + [""]
    if opt:
        lines += ["Courtesy credits (not legally required, good practice):"] + [f"- {a['attribution']}" for a in opt] + [""]
    gen = [a for a in used if a["licence"]["code"] in ("ORIGINAL", "OWNED")]
    if gen:
        lines += ["Original / creator-owned material (no credit needed):"] + [f"- {a['file']}: {a['licence']['name']}" for a in gen]
    return "\n".join(lines) or "No third-party assets used."


def _contact_sheet(cands: list[dict], out: Path) -> Path | None:
    tmp = CACHE / "thumbs"
    tmp.mkdir(parents=True, exist_ok=True)
    n = 0
    for i, c in enumerate(cands):
        if not c.get("preview_url"):
            continue
        try:
            raw = tmp / f"raw_{i:03d}"
            _download(c["preview_url"], raw)
            label = f"{i} {c['provider']} {c['licence']['code']}".replace(":", "\\:").replace("'", "")
            ff(["-i", raw, "-frames:v", "1", "-vf", f"scale=320:200:force_original_aspect_ratio=decrease,pad=320:200:(ow-iw)/2:(oh-ih)/2:color=0x181818,"
                f"drawtext=text='{label}':x=6:y=6:fontsize=18:fontcolor=white:box=1:boxcolor=black@0.7:boxborderw=4", "-q:v", "3", tmp / f"t_{n:03d}.jpg"])
            raw.unlink(missing_ok=True)
            n += 1
        except Exception:
            continue
    if not n:
        return None
    cols = min(n, 5)
    ff(["-framerate", "1", "-i", tmp / "t_%03d.jpg", "-vf", f"tile={cols}x{-(-n // cols)}:padding=4:color=0x202020", "-frames:v", "1", "-q:v", "3", out])
    for f in tmp.glob("t_*.jpg"):
        f.unlink()
    return out


def cli(a):
    if a.action == "providers":
        for n, ok in available().items():
            print(f"{'ready  ' if ok else 'no key '} {n}" + (f"  (set {KEYED[n]} in {HOME / '.env'})" if n in KEYED and not ok else ""))
        return
    project = project_path(a.project)
    if a.action == "search":
        if not a.q:
            die("--q required")
        res = search(a.q, a.kind, a.providers.split(",") if a.providers else None, a.limit, a.orientation, a.allow_sa)
        store = read_json(project / "assets" / "candidates.json", default={})
        for c in res:
            store[c["id"]] = c
        write_json(project / "assets" / "candidates.json", store)
        for i, c in enumerate(res):
            dims = f"{c['width']}x{c['height']}" if c.get("width") else ""
            dur = f"{c['duration']:.0f}s" if c.get("duration") else ""
            print(f"[{i}] {'OK ' if c['usable'] else 'NO '} {c['id']} | {c['licence']['code']} | {dims} {dur} | {c['title'][:70]} | {c['author'][:30]}" + (f" | {'; '.join(c['notes'])[:110]}" if c["notes"] else ""))
        if a.sheet and res:
            sheet = _contact_sheet(res, project / "assets" / f"candidates_{re.sub(r'[^a-z0-9]+', '-', a.q.lower())[:40]}.jpg")
            if sheet:
                print(f"SHEET {sheet}")
        if not res:
            print("no results (try other terms / providers; keyed providers: director assets providers)")
    elif a.action == "fetch":
        fetch(project, a.id or [], a.max_height, a.allow_sa)
    elif a.action == "add":
        if not a.file or not a.licence:
            die("--file and --licence (ORIGINAL|OWNED|PD|CC0|CC-BY|PEXELS|PIXABAY|LOTTIE) required")
        if a.licence == "LOTTIE" or a.kind == "lottie" or Path(a.file).suffix.lower() == ".lottie":
            add_lottie(project, Path(a.file).expanduser(), a.licence, a.title or "", a.author or "", a.source or "")
            return
        print(json.dumps(register_local(project, Path(a.file), a.licence, a.title or "", a.author or "", a.source or "")))
    elif a.action == "ledger":
        led = read_json(ledger_path(project), default={"assets": []})["assets"]
        for e in led:
            print(f"{e['licence']['code']:9} {e['file']} | {e.get('title', '')[:50]} | {e.get('source_url', '')}")
        if (project / "plan" / "resolved.json").exists():
            for level, msg in ledger_check(project, read_json(project / "plan" / "resolved.json")):
                print(f"{level}: {msg}")
