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
ALLOWED = {"PD", "CC0", "CC-BY", "PEXELS", "PIXABAY", "UNSPLASH", "STOCK", "MIXKIT", "YTAL", "ORIGINAL", "OWNED", "OFL", "LOTTIE"}
NEEDS_OPT_IN = {"CC-BY-SA"}


def classify(name: str = "", url: str = "") -> str:
    """Map a licence label / URL to a policy code. Anything unrecognised is UNKNOWN (and rejected)."""
    s = f"{name} {url}".lower()
    if "publicdomain/zero" in s or re.search(r"\bcc0\b|cc-zero", s): return "CC0"
    if re.search(r"-nc|noncommercial|non-commercial|by-nc", s): return "CC-NC"
    if re.search(r"-nd|noderiv", s): return "CC-ND"
    if re.search(r"by-sa|sharealike|share-alike", s): return "CC-BY-SA"
    if re.search(r"creativecommons.org/licenses/by/|\bcc[ -]by\b|attribution \d|cc-by-\d", s): return "CC-BY"
    if re.search(r"public ?domain|publicdomain|\bpdm\b|pd-|no known copyright|no known restrictions|flickr\.com/commons/usage|us government work|usgov", s): return "PD"
    if "lottie simple license" in s: return "LOTTIE"
    if "pexels" in s: return "PEXELS"
    if "pixabay" in s: return "PIXABAY"
    if "unsplash" in s: return "UNSPLASH"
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


OV_ANON_PER_DAY = 10          # Openverse allows 10 searches a day without credentials (its x-ratelimit-limit-anon_search header)


def _ov_auth() -> dict:
    """Bearer token from free Openverse credentials (OPENVERSE_CLIENT_ID / OPENVERSE_CLIENT_SECRET in .env), which lift the 10-a-day limit."""
    cid, sec = os.environ.get("OPENVERSE_CLIENT_ID"), os.environ.get("OPENVERSE_CLIENT_SECRET")
    if not (cid and sec):
        return {}
    f = CACHE / "openverse_token.json"
    tok = read_json(f, default={})
    if tok.get("expires", 0) < time.time() + 60:
        r = requests.post("https://api.openverse.org/v1/auth_tokens/token/", data={"grant_type": "client_credentials", "client_id": cid, "client_secret": sec}, headers=UA, timeout=30)
        r.raise_for_status()
        tok = {"access_token": r.json()["access_token"], "expires": time.time() + r.json().get("expires_in", 3600)}
        write_json(f, tok)
    return {"Authorization": f"Bearer {tok['access_token']}"}


def openverse_left() -> int | None:
    """Anonymous searches left today, by our own count (None = credentials are set, so no small limit)."""
    if os.environ.get("OPENVERSE_CLIENT_ID") and os.environ.get("OPENVERSE_CLIENT_SECRET"):
        return None
    return max(OV_ANON_PER_DAY - read_json(CACHE / "openverse_quota.json", default={}).get(time.strftime("%Y-%m-%d"), 0), 0)


def openverse(q, kind, limit, source=None, **_):
    if kind == "video" or (source and kind != "image"):
        return []
    ep = "images" if kind == "image" else "audio"
    auth, day, qf = _ov_auth(), time.strftime("%Y-%m-%d"), CACHE / "openverse_quota.json"
    if not auth:
        if openverse_left() == 0:
            raise RuntimeError("429: today's 10 anonymous Openverse searches are used; add free credentials (OPENVERSE_CLIENT_ID / OPENVERSE_CLIENT_SECRET) or search again tomorrow")
        write_json(qf, {day: read_json(qf, default={}).get(day, 0) + 1})
    try:
        r = _get(f"https://api.openverse.org/v1/{ep}/", headers=auth, params={"q": q, "license_type": "commercial,modification", "page_size": min(limit, 20), **({"source": source} if source else {})}).json()
    except requests.HTTPError as e:
        if e.response is not None and e.response.status_code == 429 and not auth:
            write_json(qf, {day: OV_ANON_PER_DAY})
        raise
    out = []
    for it in r.get("results", []):
        lic = f"CC {it.get('license', '').upper()} {it.get('license_version', '')}" if it.get("license") not in ("cc0", "pdm") else it.get("license")
        out.append(_cand("openverse", kind, it["id"], it.get("title", ""), it.get("foreign_landing_url", ""), it.get("thumbnail"),
                         {"type": "url", "url": it.get("url")}, lic, it.get("license_url", ""), it.get("creator", ""), it.get("width"), it.get("height"),
                         (it.get("duration") or 0) / 1000 or None, [f"via {it.get('source')}"]))
    return out


# Libraries that Openverse indexes, searched on their own through its `source` filter (no key needed).
_SI = "smithsonian_" + ",smithsonian_".join("air_and_space_museum american_art_museum american_history_museum american_indian_museum gardens anacostia_museum libraries african_american_history_museum "
                                            "african_art_museum national_museum_of_natural_history cooper_hewitt_museum freer_gallery_of_art hirshhorn_museum portrait_gallery postal_museum "
                                            "zoo_and_conservation institution_archives".split())
OPENVERSE_SETS = {"smithsonian": _SI, "nypl": "nypl", "bhl": "bio_diversity", "rawpixel": "rawpixel", "stocksnap": "stocksnap",
                  "museums": "met,clevelandmuseum,brooklynmuseum,rijksmuseum,smk,sciencemuseum,museumsvictoria,europeana,digitaltmuseum,finnish_heritage_agency,wellcome_collection,bib_gulbenkian"}


def _ov_set(name):
    return lambda q, kind, limit, **_: openverse(q, kind, limit, source=OPENVERSE_SETS[name])


CC0_URL = "https://creativecommons.org/publicdomain/zero/1.0/"


def met(q, kind, limit, **_):
    """The Metropolitan Museum of Art, Open Access (CC0). One request per object, so keep the limit small."""
    if kind != "image":
        return []
    ids = _get("https://collectionapi.metmuseum.org/public/collection/v1.1/search", params={"q": q, "hasImages": "true", "isPublicDomain": "true", "limit": min(limit, 8), "offset": 0}).json().get("objectIDs") or []
    out = []
    for i in ids[:min(limit, 8)]:
        try:
            o = _get(f"https://collectionapi.metmuseum.org/public/collection/v1/objects/{i}").json()
        except Exception:
            continue
        if o.get("isPublicDomain") and o.get("primaryImage"):
            out.append(_cand("met", kind, i, f"{o.get('title', '')} ({o.get('objectDate', '')})", o.get("objectURL", ""), o.get("primaryImageSmall"), {"type": "url", "url": o["primaryImage"]},
                             "CC0 (The Met Open Access)", CC0_URL, o.get("artistDisplayName") or o.get("culture") or "The Metropolitan Museum of Art", extra={"date": str(o.get("objectDate", ""))}))
        time.sleep(0.15)
    return out


def cleveland(q, kind, limit, **_):
    """Cleveland Museum of Art, Open Access (CC0)."""
    if kind != "image":
        return []
    out = []
    for d in _get("https://openaccess-api.clevelandart.org/api/artworks/", params={"q": q, "cc0": 1, "has_image": 1, "limit": limit}).json().get("data", []):
        im = d.get("images") or {}
        best = im.get("print") or im.get("web")                 # "full" is a 50 MB+ TIFF: the print JPEG (about 3400 px) is plenty for video
        if not best or d.get("share_license_status") != "CC0":
            continue
        who = "; ".join(c.get("description", "") for c in (d.get("creators") or [])[:2]) or "Cleveland Museum of Art"
        out.append(_cand("cleveland", kind, d["id"], f"{d.get('title', '')} ({d.get('creation_date', '')})", d.get("url", ""), (im.get("web") or best)["url"], {"type": "url", "url": best["url"]},
                         "CC0 (Cleveland Museum of Art Open Access)", CC0_URL, who, int(best.get("width") or 0) or None, int(best.get("height") or 0) or None, extra={"date": str(d.get("creation_date", ""))}))
    return out


def wellcome(q, kind, limit, **_):
    """Wellcome Collection: medicine, science and everyday life in history. Only CC0, public-domain and CC BY images are requested."""
    if kind != "image":
        return []
    r = _get("https://api.wellcomecollection.org/catalogue/v2/images", params={"query": q, "locations.license": "cc-0,pdm,cc-by", "pageSize": limit, "include": "source.contributors"}).json()
    out = []
    for it in r.get("results", []):
        loc = it["locations"][0]
        base, lic, src = loc["url"].rsplit("/info.json", 1)[0], loc.get("license") or {}, it.get("source") or {}
        who = "; ".join(c.get("agent", {}).get("label", "") for c in (src.get("contributors") or [])[:2])
        out.append(_cand("wellcome", kind, it["id"], src.get("title", ""), f"https://wellcomecollection.org/works/{src.get('id', '')}", f"{base}/full/480,/0/default.jpg", {"type": "iiif", "base": base},
                         lic.get("label", ""), lic.get("url", ""), who or "Wellcome Collection", notes=["Source: Wellcome Collection"]))
    return out


def europeana(q, kind, limit, **_):
    """Europeana: European museums, archives and libraries. `reusability=open` returns only freely reusable items; each item's own rights URL is still classified."""
    if kind != "image":
        return []
    r = _get("https://api.europeana.eu/record/v2/search.json", params={"wskey": os.environ.get("EUROPEANA_API_KEY"), "query": q, "reusability": "open", "media": "true", "qf": "TYPE:IMAGE", "rows": limit, "profile": "rich"}).json()
    if not r.get("success", True):
        raise RuntimeError(r.get("error", "europeana error"))
    out = []
    for it in r.get("items", []):
        url, rights, holder = (it.get("edmIsShownBy") or [None])[0], (it.get("rights") or [""])[0], (it.get("dataProvider") or [""])[0]
        m = re.search(r"publicdomain/(mark|zero)|licenses/([a-z-]+)/([0-9.]+)", rights)
        name = rights if not m else {"mark": "Public Domain Mark 1.0", "zero": "CC0 1.0"}.get(m[1]) or f"CC {m[2].upper()} {m[3]}"
        if url:
            out.append(_cand("europeana", kind, it["id"].strip("/").replace("/", "_"), (it.get("title") or [""])[0], it.get("guid", "").split("?")[0], (it.get("edmPreview") or [None])[0],
                             {"type": "url", "url": url}, name, rights, "; ".join((it.get("dcCreator") or [])[:2]) or holder, notes=[f"held by {holder}"] if holder else [], extra={"date": str((it.get("year") or [""])[0])}))
    return out


def unsplash(q, kind, limit, orientation=None, **_):
    """Unsplash. Its API terms require credit to the photographer where possible and a call to the photo's download endpoint when the file is used (done in fetch)."""
    if kind != "image":
        return []
    p = {"query": q, "per_page": min(limit, 30), "content_filter": "high"}
    if orientation in ("portrait", "landscape"):
        p["orientation"] = orientation
    key = os.environ.get("UNSPLASH_ACCESS_KEY")
    out = []
    for ph in _get("https://api.unsplash.com/search/photos", params=p, headers={"Authorization": f"Client-ID {key}", "Accept-Version": "v1"}).json().get("results", []):
        if ph.get("premium") or ph.get("plus"):                 # Unsplash+ is a paid licence: free only
            continue
        out.append(_cand("unsplash", kind, ph["id"], ph.get("description") or ph.get("alt_description") or "", ph["links"]["html"], ph["urls"]["small"],
                         {"type": "unsplash", "url": ph["urls"]["raw"] + "&fm=jpg&q=92&w=3840&fit=max", "ping": ph["links"]["download_location"]}, "Unsplash License", "https://unsplash.com/license",
                         ph["user"]["name"], ph.get("width"), ph.get("height"), ["credit the photographer when you can; not for sale unaltered"]))
    return out


def flickrcommons(q, kind, limit, **_):
    """Flickr Commons: photographs that libraries and archives (Library of Congress, US National Archives, British Library, NYPL, Smithsonian, NOAA…) published with no known copyright restrictions."""
    if kind != "image":
        return []
    r = _get("https://www.flickr.com/services/rest/", params={"method": "flickr.photos.search", "api_key": os.environ.get("FLICKR_API_KEY"), "text": q, "is_commons": "true", "media": "photos", "sort": "relevance",
                                                              "per_page": limit, "format": "json", "nojsoncallback": 1, "extras": "license,owner_name,url_o,url_l,url_m,o_dims"}).json()
    if r.get("stat") != "ok":
        raise RuntimeError(r.get("message", "flickr error"))
    out = []
    for ph in r["photos"]["photo"]:
        url = ph.get("url_o") or ph.get("url_l")
        if url:
            out.append(_cand("flickrcommons", kind, ph["id"], ph.get("title", ""), f"https://www.flickr.com/photos/{ph['owner']}/{ph['id']}", ph.get("url_m") or url, {"type": "url", "url": url},
                             "No known copyright restrictions (Flickr Commons)", "https://www.flickr.com/commons/usage/", ph.get("ownername", ""), int(ph.get("width_o") or ph.get("o_width") or 0) or None,
                             int(ph.get("height_o") or ph.get("o_height") or 0) or None, ["read the institution's own rights statement on the photo page"]))
    return out


def archive(q, kind, limit, collection=None, **_):
    mt = {"video": "movies", "image": "image", "audio": "audio"}[kind]
    query = f"({q}) AND mediatype:{mt} AND (licenseurl:*publicdomain* OR licenseurl:*creativecommons.org\\/licenses\\/by\\/* OR collection:prelinger)"   # '/' must be escaped (Lucene regex delimiter)
    if collection:                                                # a named, rights-cleared collection: newsreels, Prelinger, US government films
        query = f"({q}) AND mediatype:{mt} AND collection:{collection} AND (licenseurl:*publicdomain* OR licenseurl:*creativecommons.org\\/licenses\\/by\\/* OR collection:prelinger)"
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


def _ia_collection(name):
    def f(q, kind, limit, **kw):
        out = archive(q, kind, limit, collection=name, **kw)
        for c in out:
            c["provider"] = "archive"                              # same downloader and licence handling as any Internet Archive item
        return out
    return f

# Internet Archive collections that hold authentic news and government film (skill/references/news-and-archive.md)
IA_NEWS = {"newsreel": "universal_newsreels", "prelinger": "prelinger", "usgov": "newsandpublicaffairs"}

PROVIDERS = {"notoemoji": notoemoji, "nasa": nasa, "wikimedia": wikimedia, "archive": archive, "openverse": openverse, "ccmixter": ccmixter,
             "pexels": pexels, "pixabay": pixabay, "freesound": freesound, "met": met, "cleveland": cleveland, "wellcome": wellcome, "europeana": europeana,
             "unsplash": unsplash, "flickrcommons": flickrcommons, **{n: _ov_set(n) for n in OPENVERSE_SETS}, **{n: _ia_collection(c) for n, c in IA_NEWS.items()}}
KEYED = {"pexels": "PEXELS_API_KEY", "pixabay": "PIXABAY_API_KEY", "freesound": "FREESOUND_API_KEY", "europeana": "EUROPEANA_API_KEY", "unsplash": "UNSPLASH_ACCESS_KEY",
         "flickrcommons": "FLICKR_API_KEY"}
DEFAULT_ORDER = {"video": ["pexels", "pixabay", "nasa", "wikimedia", "archive"], "image": ["pexels", "pixabay", "wikimedia", "nasa", "openverse"],
                 "audio": ["freesound", "ccmixter", "wikimedia", "openverse"], "lottie": ["notoemoji"]}
# Which image libraries suit which subject (skill/references/image-sourcing.md). Libraries without a key are skipped; `general` is the fallback for every topic.
IMAGE_TOPICS = {
    "general": ["pexels", "pixabay", "unsplash", "wikimedia", "rawpixel", "stocksnap", "openverse"],
    "history": ["wikimedia", "flickrcommons", "europeana", "smithsonian", "museums", "wellcome", "archive"],
    "art": ["met", "cleveland", "europeana", "museums", "wikimedia"],
    "space": ["nasa", "wikimedia", "openverse"],
    "science": ["wellcome", "nasa", "smithsonian", "wikimedia", "openverse"],
    "medicine": ["wellcome", "wikimedia", "openverse"],
    "nature": ["bhl", "smithsonian", "wikimedia", "pexels", "pixabay", "unsplash"],
}
_TOPIC_WORDS = {
    "space": r"nasa|galax|nebula|planet|rocket|astronaut|telescope|orbit|moon|mars|satellite|cosmos|spacecraft|comet|\bstars?\b",
    "medicine": r"medic|hospital|surge|anatom|disease|doctor|nurse|vaccin|virus|bacteri|pharma|epidemic|plague|health",
    "art": r"painting|sculpture|fresco|engraving|woodblock|miniature|portrait of|\bart\b|artwork|manuscript|ceramic|textile|statue|calligraph",
    "nature": r"bird|flower|plant|botan|insect|animal|forest|mammal|fish|wildlife|species|butterfl|\btrees?\b",
    "science": r"laborator|experiment|microscop|physic|chemis|invention|scientist|engine|machine|diagram",
    "history": r"\b1[0-9]{3}s?\b|\b19[0-9]{2}\b|century|histor|vintage|archiv|colonial|empire|ancient|medieval|world war|independence|victorian|old photo|dynasty|partition",
}


def guess_topic(q: str) -> str:
    """Pick a topic from the search words. A year or the word 'history' wins over a subject word, because period decides which archive holds the picture."""
    s = q.lower()
    if re.search(_TOPIC_WORDS["history"], s) and not re.search(_TOPIC_WORDS["space"], s):
        return "history"
    return next((t for t in ("space", "medicine", "art", "nature", "science") if re.search(_TOPIC_WORDS[t], s)), "general")


_LICENCE_RANK = {"PD": 1.0, "CC0": 1.0, "PEXELS": 0.9, "PIXABAY": 0.9, "UNSPLASH": 0.9, "CC-BY": 0.75, "CC-BY-SA": 0.4}


def rank(cands: list[dict], q: str, orientation: str | None = None) -> list[dict]:
    """Order candidates from several libraries on one scale: does the title match the search, where did its own library place it, is it large enough,
    how free is the licence, does the shape fit. Authenticity and composition cannot be scored from metadata: view the contact sheet."""
    terms = [t for t in re.findall(r"[a-z0-9]+", q.lower()) if len(t) > 2]
    per = {}
    for c in cands:
        per.setdefault(c["provider"], []).append(c)
    for group in per.values():
        for pos, c in enumerate(group):
            text = f"{c.get('title', '')} {c.get('description', '')}".lower()
            rel = sum(t in text for t in terms) / max(len(terms), 1)
            w, h = c.get("width") or 0, c.get("height") or 0
            res = min(min(w, h) / 1080, 2) / 2 if w and h else 0.4
            fit = 0.8 if not (w and h and orientation) else (1.0 if (h > w) == (orientation == "portrait") else 0.5)
            doubt = 0.15 if any(("REVIEW" in n or "Restrictions" in n or "uploader-asserted" in n) for n in c.get("notes", [])) else 0
            c["score"] = round(0.38 * rel + 0.22 * (1 - pos / max(len(group), 1)) + 0.18 * res + 0.14 * _LICENCE_RANK.get(c["licence"]["code"], 0.5) + 0.08 * fit - doubt, 3)
    return sorted(cands, key=lambda c: (not c.get("usable"), -c.get("score", 0)))


def available() -> dict:
    return {n: (n not in KEYED or bool(os.environ.get(KEYED[n]))) for n in PROVIDERS}


def search(q: str, kind: str, providers: list[str] | None, limit: int, orientation: str | None, allow_sa: bool, topic: str | None = None) -> list[dict]:
    av = available()
    out = []
    order = list(providers or DEFAULT_ORDER[kind])
    if kind == "image" and not providers:
        topic = topic if topic in IMAGE_TOPICS else guess_topic(q)
        order = list(IMAGE_TOPICS[topic])
        info(f"[assets] topic '{topic}': " + ", ".join(n if av[n] else f"{n} (no key, skipped)" for n in order))
    plain = re.sub(r"\s+", " ", re.sub(r"\b1[0-9]{3}s?\b|\b20[0-9]{2}s?\b", " ", q)).strip() or q      # archives index subjects, not dates: a year in the query often matches nothing
    variants = list(dict.fromkeys([q, plain, " ".join(plain.split()[:2])]))
    ov_sets = ",".join(dict.fromkeys(OPENVERSE_SETS[n] for n in order if n in OPENVERSE_SETS))
    ov_used = False
    while order:
        name = order.pop(0)
        if name not in PROVIDERS:
            info(f"[assets] unknown provider {name}")
            continue
        if not av[name]:
            continue
        via_ov = kind == "image" and (name == "openverse" or name in OPENVERSE_SETS)
        if via_ov and ov_used and openverse_left() is not None:
            continue                                         # without credentials Openverse allows 10 searches a day: spend one per search, covering all its libraries at once
        res = None
        for attempt in range(3):          # public search back-ends are often briefly busy
            try:
                if via_ov:
                    ov_used = True
                    res = openverse(plain, kind, limit, source=ov_sets if name in OPENVERSE_SETS and not providers else OPENVERSE_SETS.get(name))
                else:
                    for qq in variants:  # nothing found: ask again with fewer words
                        res = PROVIDERS[name](qq, kind, limit, orientation=orientation)
                        if res or kind != "image":
                            break
                break
            except Exception as e:
                err = str(e)[:150]
                if "429" in err:          # over a quota: asking again only makes it worse
                    break
                time.sleep(2.5 * (attempt + 1))
        if res is None:
            info(f"[assets] {name} unavailable: {err}")
        for c in res or []:
            code = c["licence"]["code"]
            c["usable"] = code in ALLOWED or (allow_sa and code in NEEDS_OPT_IN)
            if not c["usable"]:
                c["notes"].append(f"REJECTED by licence policy ({code})")
        out += res or []
        if kind == "image" and not providers and not order and sum(c["usable"] for c in out) < limit and topic != "general":
            order, topic = [n for n in IMAGE_TOPICS["general"] if n not in IMAGE_TOPICS[topic]], "general"     # a thin or failed topic: fall back to the general libraries
            ov_sets = ",".join(dict.fromkeys(OPENVERSE_SETS[n] for n in order if n in OPENVERSE_SETS))
            if any(av[n] for n in order):
                info("[assets] few usable results: also searching " + ", ".join(n for n in order if av[n]))
    seen = set()
    out = [c for c in out if not (c["id"] in seen or seen.add(c["id"]))]
    return rank(out, q, orientation) if kind == "image" else out


def _download(url: str, dst: Path, patient: bool = True) -> Path:
    dst.parent.mkdir(parents=True, exist_ok=True)
    for pause in ((20, 45, 90, 0) if patient else (0,)):                          # a busy server asks us to slow down: do so, then try again
        with requests.get(url, headers=UA, stream=True, timeout=120) as r:
            if r.status_code == 429 and pause:
                ra = r.headers.get("retry-after", "")
                pause = min(max(int(ra) if ra.isdigit() else 0, pause), 120)
                info(f"[assets] server is busy, waiting {pause}s")
            else:
                r.raise_for_status()
                with open(dst, "wb") as f:
                    for chunk in r.iter_content(1 << 20):
                        f.write(chunk)
                return dst
        time.sleep(pause)
    return dst


def _resolve_download(c: dict, max_height: int) -> str:
    d = c["download"]
    if c["provider"] == "wikimedia" and c["kind"] == "image" and "/500px-" in (c.get("preview_url") or ""):
        w = c.get("width") or 0
        size = next((n for n in (3840, 1920, 1280, 960) if n < w), None)   # ready-made sizes: originals are rate-limited and can be 50 MB+
        thumb = c["preview_url"].replace("/500px-", f"/{size}px-") if size else None
        if thumb and (w > 4200 or size == 3840):
            return thumb
        if thumb:
            c["fallback_url"] = thumb                        # try the original first; if the server is busy, take the largest ready-made size
    if d["type"] == "iiif":                                  # the image server states the true size; take it whole up to 4000 px on the long side
        try:
            i = _get(d["base"] + "/info.json").json()
            c["width"], c["height"] = i.get("width"), i.get("height")
        except Exception:
            i = {}
        return d["base"] + ("/full/full/0/default.jpg" if 0 < max(i.get("width", 0), i.get("height", 0)) <= 4000 else "/full/!4000,4000/0/default.jpg")
    if d["type"] == "unsplash":
        try:                                                 # Unsplash API terms: report the download when a photo is used
            _get(d["ping"], headers={"Authorization": f"Client-ID {os.environ.get('UNSPLASH_ACCESS_KEY')}"})
        except Exception:
            pass
        return d["url"]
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


def register_derived(project: Path, file: str, parent: str, note: str = "cut out from the original"):
    """Record a file made from a ledgered one (a cut-out, a crop): it keeps the parent's licence and credit."""
    src = next((a for a in read_json(ledger_path(project), default={"assets": []})["assets"] if a["file"] == parent), None)
    if not src:
        die(f"{parent} is not in the licence ledger")
    ledger_add(project, {**src, "file": file, "derived_from": parent, "notes": [*src.get("notes", []), note]})


def register_local(project: Path, file: Path, code: str, title: str = "", author: str = "", source: str = "", notes: list[str] | None = None, licence_name: str = "", licence_url: str = ""):
    names = {"ORIGINAL": "Original work generated by DIRECTOR (no third-party rights)", "OWNED": "Owned / supplied by the creator"}
    if code == "STOCK" and not (licence_name and source):
        die("STOCK means a named site's own free licence: give --licence-name (for example 'Burst licence') and --source (the page the file came from)")
    relp = file.resolve().relative_to(project.resolve()).as_posix()
    e = {"file": relp, "id": f"local:{relp}", "provider": "local", "title": title or file.stem, "author": author, "source_url": source,
         "licence": {"code": code, "name": licence_name or names.get(code, code), "url": licence_url}, "attribution_required": code == "CC-BY",
         "commercial_ok": code in ALLOWED, "retrieved": now_iso(), "notes": notes or []}
    if file.suffix.lower() in (".jpg", ".jpeg", ".png", ".webp", ".tif", ".tiff", ".mp4", ".mov", ".webm"):
        mi = media_info(file)
        e.update(width=mi.get("width"), height=mi.get("height"))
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
    out, failed = [], []
    for cid in ids:
        try:
            out += _fetch_one(project, cands, cid, max_height, allow_sa)
        except requests.RequestException as e:               # a library that is down or busy must not stop the rest
            failed.append(cid)
            info(f"[assets] {cid} could not be downloaded ({str(e)[:110]}): pick the next candidate, from another library if this one stays down")
    if failed:
        die("not downloaded: " + " ".join(failed))
    return out


def _fetch_one(project: Path, cands: dict, cid: str, max_height: int, allow_sa: bool) -> list[dict]:
    out = []
    for cid in [cid]:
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
        try:
            raw = _download(url, d / f"{slug}{ext}", patient=not c.get("fallback_url"))
        except requests.RequestException:
            if not c.get("fallback_url"):
                raise
            url = c["fallback_url"]
            info(f"[assets] {cid}: original not served just now, taking the {re.search(r'/([0-9]+)px-', url)[1]} px copy")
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
        if c["kind"] == "image" and 0 < min(mi.get("width") or 0, mi.get("height") or 0) < 1080:
            e["notes"] = [*e["notes"], "below 1080 px on its short side: keep it small on screen"]
            info(f"[assets] {cid} is only {mi.get('width')}x{mi.get('height')}: fine as an inset, soft if it fills the frame")
        e["attribution"] = attribution(e)
        ledger_add(project, e)
        out.append(e)
        info(f"[assets] {cid} -> {relp}  [{code}] {mi.get('width')}x{mi.get('height')} {mi.get('duration', 0):.1f}s")
    return out


def manifest(project: Path) -> Path:
    """Write assets/manifest.csv: one row per asset with where it came from, who made it, its licence, size and the credit it needs."""
    import csv
    led = read_json(ledger_path(project), default={"assets": []})["assets"]
    out = project / "assets" / "manifest.csv"
    with open(out, "w", newline="") as f:
        w = csv.writer(f)
        w.writerow(["file", "title", "creator", "source_url", "library", "licence", "licence_url", "resolution", "credit_required", "credit_line", "notes", "retrieved"])
        for e in led:
            w.writerow([e["file"], e.get("title", ""), e.get("author", ""), e.get("source_url", ""), e.get("provider", ""), e["licence"].get("name") or e["licence"]["code"], e["licence"].get("url", ""),
                        f"{e['width']}x{e['height']}" if e.get("width") and e.get("height") else "", "yes" if e.get("attribution_required") else "no",
                        e.get("attribution", "") if e.get("attribution_required") else "", "; ".join(e.get("notes") or []), e.get("retrieved", "")])
    return out


def used_files(resolved: dict) -> set[str]:
    used = set()

    def walk(v):                                             # scenes nest their media (background, cut-outs, cards), so look all the way down
        for k, x in (v.items() if isinstance(v, dict) else enumerate(v)):
            if isinstance(x, (dict, list)):
                walk(x)
            elif k in ("src", "image", "video", "poster") and isinstance(x, str) and not x.startswith(("http", "data:")):
                used.add(x)

    for L in resolved["layers"]:
        walk(L["props"])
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
            print(f"{'ready  ' if ok else 'no key '} {n}" + (f"  (set {KEYED[n]} in {HOME / '.env'})" if n in KEYED and not ok else "") + (f"  (through Openverse)" if n in OPENVERSE_SETS else ""))
        print("\nimage topics (--topic, or guessed from the search words):")
        for t, names in IMAGE_TOPICS.items():
            print(f"  {t:9} {', '.join(names)}")
        return
    project = project_path(a.project)
    if a.action == "search":
        if not a.q:
            die("--q required")
        res = search(a.q, a.kind, a.providers.split(",") if a.providers else None, a.limit, a.orientation, a.allow_sa, a.topic)
        store = read_json(project / "assets" / "candidates.json", default={})
        for c in res:
            store[c["id"]] = c
        write_json(project / "assets" / "candidates.json", store)
        for i, c in enumerate(res):
            dims = f"{c['width']}x{c['height']}" if c.get("width") else ""
            dur = f"{c['duration']:.0f}s" if c.get("duration") else ""
            print(f"[{i}] {'OK ' if c['usable'] else 'NO '} {c['id']} | {c['licence']['code']} | {dims} {dur} | {c['title'][:70]} | {c['author'][:30]}" + (f" | score {c['score']}" if "score" in c else "") + (f" | {'; '.join(c['notes'])[:110]}" if c["notes"] else ""))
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
            die("--file and --licence (ORIGINAL|OWNED|PD|CC0|CC-BY|PEXELS|PIXABAY|UNSPLASH|STOCK|LOTTIE) required")
        if a.licence == "LOTTIE" or a.kind == "lottie" or Path(a.file).suffix.lower() == ".lottie":
            add_lottie(project, Path(a.file).expanduser(), a.licence, a.title or "", a.author or "", a.source or "")
            return
        print(json.dumps(register_local(project, Path(a.file), a.licence, a.title or "", a.author or "", a.source or "", licence_name=a.licence_name or "", licence_url=a.licence_url or "")))
    elif a.action == "manifest":
        print(manifest(project))
    elif a.action == "ledger":
        led = read_json(ledger_path(project), default={"assets": []})["assets"]
        for e in led:
            print(f"{e['licence']['code']:9} {e['file']} | {e.get('title', '')[:50]} | {e.get('source_url', '')}")
        if (project / "plan" / "resolved.json").exists():
            for level, msg in ledger_check(project, read_json(project / "plan" / "resolved.json")):
                print(f"{level}: {msg}")
