"""News and archive research: find coverage across approved sources, keep an evidence file that ties every headline, clip and document
to a claim, confirm headlines against the publisher's own page, and check a plan never shows news material that is not in that file.

Discovery is not permission: most news publishers' pages, pictures and footage are copyrighted. The registry (registry/news_sources.json)
says what may be reused. Everything else is cited in an original graphic."""
from __future__ import annotations

import csv
import html
import json
import os
import re
import time
from datetime import date, datetime, timezone
from email.utils import parsedate_to_datetime
from pathlib import Path
from urllib.parse import urlparse

import requests

from .common import CACHE, REGISTRY, die, info, read_json, write_json

UA = {"User-Agent": "DIRECTOR-video-pipeline/0.1 (local production tool; python-requests)"}
KINDS = ["article", "headline", "footage", "tv", "photo", "press_conference", "interview", "announcement", "report", "filing", "paper", "document"]
PRIMARY_KINDS = {"report", "filing", "paper", "document", "announcement", "press_conference"}
CLASSES = ["archive", "reporting", "document", "illustrative", "reconstruction"]


def sources() -> dict:
    return read_json(REGISTRY / "news_sources.json", default={"sources": []})


def _key(name: str) -> str | None:
    from .common import load_env
    load_env()
    return os.environ.get(name) if name else None


def _get(url, **kw):
    r = requests.get(url, headers={**UA, **kw.pop("headers", {})}, timeout=kw.pop("timeout", 30), **kw)
    r.raise_for_status()
    return r


def _hit(provider, title, url, publisher="", when="", extra=None):
    return {"provider": provider, "title": html.unescape(re.sub(r"\s+", " ", title or "")).strip(), "url": url, "publisher": publisher,
            "date": when, **(extra or {})}


def _day(s: str) -> str:
    """Any feed date -> YYYY-MM-DD ('' when it cannot be read)."""
    if not s:
        return ""
    try:
        return parsedate_to_datetime(s).astimezone(timezone.utc).date().isoformat()
    except Exception:
        m = re.match(r"(\d{4})-?(\d{2})-?(\d{2})", s)
        return f"{m[1]}-{m[2]}-{m[3]}" if m else ""


# ------------------------------------------------------------------------------------------------ providers

_gdelt_last = [0.0]

def gdelt(q, limit=10, date_from=None, date_to=None, country=None, **_):
    query = q + (f" sourcecountry:{country}" if country else "")
    p = {"query": query, "mode": "artlist", "maxrecords": min(limit, 50), "format": "json", "sort": "datedesc" if not date_from else "dateasc"}
    if date_from: p["startdatetime"] = date_from.replace("-", "") + "000000"
    if date_to: p["enddatetime"] = date_to.replace("-", "") + "235959"
    for attempt in range(2):                                       # GDELT asks for one request every five seconds
        wait = 5.5 - (time.time() - _gdelt_last[0])
        if wait > 0: time.sleep(wait)
        r = requests.get("https://api.gdeltproject.org/api/v2/doc/doc", params=p, headers=UA, timeout=40)
        _gdelt_last[0] = time.time()
        if r.status_code != 429: break
        time.sleep(8)
    if r.status_code == 429:
        raise RuntimeError("GDELT is rate-limiting (one request every five seconds); try again in a minute")
    r.raise_for_status()
    try:
        arts = r.json().get("articles", [])
    except Exception:
        raise RuntimeError(r.text[:160] or "no results")
    return [_hit("gdelt", a.get("title"), a.get("url"), a.get("domain", ""), _day(a.get("seendate", "")), {"language": a.get("language"), "country": a.get("sourcecountry"),
            "note": "date is when GDELT first saw the page, not always the publication date"}) for a in arts]


def googlenews(q, limit=10, date_from=None, date_to=None, country=None, **_):
    query = q + (f" after:{date_from}" if date_from else "") + (f" before:{date_to}" if date_to else "")
    gl = {"india": "IN", "uk": "GB", "us": "US"}.get((country or "india").lower(), (country or "IN").upper())
    t = _get("https://news.google.com/rss/search", params={"q": query, "hl": f"en-{gl}", "gl": gl, "ceid": f"{gl}:en"}).text
    out = []
    for it in re.findall(r"<item>(.*?)</item>", t, re.S)[:limit]:
        g = lambda tag: (re.search(rf"<{tag}[^>]*>(.*?)</{tag}>", it, re.S) or [None, ""])[1]
        pub = html.unescape(g("source"))
        title = html.unescape(g("title"))
        if pub and title.endswith(" - " + pub):
            title = title[: -len(pub) - 3]
        out.append(_hit("googlenews", title, g("link"), pub, _day(g("pubDate")), {"note": "link is a Google redirect: open it and record the publisher's own address"}))
    return out


def guardian(q, limit=10, date_from=None, date_to=None, **_):
    k = _key("GUARDIAN_API_KEY")
    if not k: raise RuntimeError("needs GUARDIAN_API_KEY (free, open-platform.theguardian.com)")
    p = {"q": q, "api-key": k, "page-size": min(limit, 50), "order-by": "relevance"}
    if date_from: p["from-date"] = date_from
    if date_to: p["to-date"] = date_to
    res = _get("https://content.guardianapis.com/search", params=p).json()["response"]["results"]
    return [_hit("guardian", a["webTitle"], a["webUrl"], "The Guardian", _day(a.get("webPublicationDate", "")), {"section": a.get("sectionName")}) for a in res]


def newsapi(q, limit=10, date_from=None, date_to=None, **_):
    k = _key("NEWSAPI_KEY")
    if not k: raise RuntimeError("needs NEWSAPI_KEY (free, newsapi.org)")
    p = {"q": q, "pageSize": min(limit, 100), "sortBy": "relevancy", "language": "en"}
    if date_from: p["from"] = date_from
    if date_to: p["to"] = date_to
    arts = _get("https://newsapi.org/v2/everything", params=p, headers={"X-Api-Key": k}).json().get("articles", [])
    return [_hit("newsapi", a.get("title"), a.get("url"), (a.get("source") or {}).get("name", ""), _day(a.get("publishedAt", ""))) for a in arts]


def trove(q, limit=10, date_from=None, date_to=None, **_):
    k = _key("TROVE_API_KEY")
    if not k: raise RuntimeError("needs TROVE_API_KEY (free, trove.nla.gov.au)")
    res = _get("https://api.trove.nla.gov.au/v3/result", params={"q": q, "category": "newspaper", "encoding": "json", "n": min(limit, 20)}, headers={"X-API-KEY": k}).json()
    arts = ((res.get("category") or [{}])[0].get("records") or {}).get("article", [])
    return [_hit("trove", a.get("heading"), a.get("troveUrl"), (a.get("title") or {}).get("title", ""), a.get("date", "")) for a in arts]


def _feed(sid: str, q: str, limit: int) -> list[dict]:
    s = next((x for x in sources()["sources"] if x["id"] == sid), None)
    if not s or s["route"] != "rss":
        raise RuntimeError(f"{sid} has no feed")
    r = _get(s["endpoint"]); r.encoding = r.apparent_encoding if "pib" in sid else (r.encoding or "utf-8")
    t = r.content.decode("utf-8", "replace") if sid == "pib" else r.text
    words = [w.lower() for w in re.findall(r"\w+", q or "") if len(w) > 2]
    out = []
    for it in re.findall(r"<item>(.*?)</item>", t, re.S):
        g = lambda tag: re.sub(r"^<!\[CDATA\[|\]\]>$", "", ((re.search(rf"<{tag}[^>]*>(.*?)</{tag}>", it, re.S) or [None, ""])[1]).strip())
        title, desc = g("title"), re.sub(r"<[^>]+>", " ", html.unescape(g("description")))
        blob = (title + " " + desc).lower()
        score = sum(w in blob for w in words)
        if words and score < min(2, len(words)):
            continue
        out.append((score, _hit(sid, title, g("link"), s["name"], _day(g("pubDate")), {"note": "from the publisher's own feed (latest items only)"})))
    return [h for _, h in sorted(out, key=lambda x: -x[0])[:limit]]


def pib(q, limit=10, **_):
    return _feed("pib", q, limit)


PROVIDERS = {"gdelt": gdelt, "googlenews": googlenews, "guardian": guardian, "newsapi": newsapi, "trove": trove, "pib": pib}
FEEDS = ["thehindu", "indianexpress", "economictimes", "mint", "moneycontrol", "techcrunch", "bbc"]
DEFAULT = ["googlenews", "gdelt", "guardian", "newsapi"]


def search(q: str, providers: list[str] | None = None, limit: int = 8, date_from: str | None = None, date_to: str | None = None, country: str | None = None,
           project: Path | None = None, claim: str | None = None) -> dict:
    """Search several sources. A source that fails or needs a key is reported and skipped, never fatal."""
    names = providers or DEFAULT
    hits, report = [], {}
    for n in names:
        try:
            got = _feed(n, q, limit) if n in FEEDS else PROVIDERS[n](q, limit=limit, date_from=date_from, date_to=date_to, country=country)
            report[n] = f"{len(got)} results"
            hits += got
        except KeyError:
            report[n] = "unknown source (director news sources)"
        except Exception as e:
            report[n] = f"skipped: {str(e)[:110]}"
    seen, uniq = set(), []
    for h in hits:                                                 # the same story often comes back from two indexes
        k = re.sub(r"[^a-z0-9]+", "", h["title"].lower())[:70]
        if k and k not in seen:
            seen.add(k); uniq.append(h)
    res = {"query": q, "date_from": date_from, "date_to": date_to, "searched": datetime.now().isoformat(timespec="seconds"), "sources": report, "claim": claim, "hits": uniq}
    if project:
        write_json(project / "research" / "news_hits.json", res)
    return res


# ------------------------------------------------------------------------------------------------ queries from the script

STOP = set("the a an of and or in on at to for with by from as is are was were be been it its this that these those than then into over about after before more most "
           "how why what when where who which every each per not no new first last one two three many much up down out their his her our your".split())

MONTHS = "January February March April May June July August September October November December".split()

def queries(project: Path, context: str = "") -> list[dict]:
    """Turn each claim into search queries built from its names, dates, numbers and key words. `context` (the video's subject) is added to
    claims that name nothing themselves. A starting point: sharpen them by hand."""
    claims = read_json(project / "research" / "claims.json", default={"claims": []})["claims"]
    out = []
    for c in claims:
        text = c.get("text", "")
        toks = re.findall(r"[A-Za-z][\w&'-]*", text)
        names = []
        for k, w in enumerate(toks):
            if w in MONTHS or w.lower() in STOP:
                continue
            if re.fullmatch(r"[A-Z][A-Z0-9&]{1,}", w) or (k > 0 and w[0].isupper()):       # acronyms always; capitalised words unless they only start the sentence
                names.append(w)
        names = list(dict.fromkeys(names))
        years = re.findall(r"\b(1[6-9]\d\d|20\d\d)\b", text)
        months = [m for m in MONTHS if re.search(rf"\b{m}\b", text)]
        nums = [n.strip() for n in re.findall(r"(?<![\w.])\d[\d,.]*\s?(?:%|percent|lakh crore|crore|lakh|million|billion|trillion)?", text) if n.strip() not in years]
        words = list(dict.fromkeys(w.lower() for w in toks if len(w) >= 4 and w.lower() not in STOP and w not in names and w not in MONTHS))
        head = " ".join(names[:3]) or context
        if context and context.lower() not in head.lower() and len(names) < 2:
            head = f"{context} {head}".strip()
        qs = [f"{head} {' '.join(words[:4])}"]
        if years or months:
            qs.append(f"{head} {' '.join(words[:2])} {' '.join(months[:1] + years[:1])}")
        if nums:
            qs.append(f"{head} {' '.join(words[:2])} {nums[0]}")
        qs = list(dict.fromkeys(re.sub(r"\s+", " ", q).strip() for q in qs if len(q.split()) >= 2))
        y = years[0] if years else None
        out.append({"claim": c["id"], "text": text, "status": c.get("status"), "names": names, "queries": qs,
                    "date_from": f"{y}-01-01" if y else None, "date_to": f"{y}-12-31" if y else None, "has_evidence": bool(c.get("sources"))})
    write_json(project / "research" / "queries.json", {"made": date.today().isoformat(), "context": context, "claims": out})
    return out


# ------------------------------------------------------------------------------------------------ evidence file

def ev_path(project: Path) -> Path:
    return project / "research" / "evidence.json"


def evidence(project: Path) -> list[dict]:
    return read_json(ev_path(project), default={"evidence": []})["evidence"]


def _domain(url: str) -> str:
    d = urlparse(url).netloc.lower()
    d = re.sub(r"^(www|m|amp|edition|economictimes)\.", "", d) if not d.startswith("economictimes.") else "economictimes.indiatimes.com"
    return d


def norm(s: str) -> str:
    return re.sub(r"[^a-z0-9\u0900-\u097f]+", " ", html.unescape(s or "").lower().replace("&", " and ")).strip()


def add(project: Path, claim: str | None, url: str, publisher: str, pub_date: str, headline: str = "", kind: str = "article", quote: str = "", timestamp: str = "",
        asset: str = "", media_class: str = "", licence: str = "", attribution: str = "", primary: bool = False, note: str = "") -> dict:
    if not (url and publisher):
        die("evidence needs --url and --publisher (and --date when the source gives one)")
    if kind not in KINDS:
        die(f"--kind must be one of: {', '.join(KINDS)}")
    if media_class and media_class not in CLASSES:
        die(f"--class must be one of: {', '.join(CLASSES)}")
    if "news.google.com" in url:
        die("that is a Google redirect link. Open it and record the publisher's own address")
    claims = {c["id"] for c in read_json(project / "research" / "claims.json", default={"claims": []})["claims"]}
    if claim and claim not in claims:
        die(f"claim '{claim}' is not in research/claims.json")
    if asset and not (project / asset).exists():
        die(f"asset not found: {asset}")
    ev = evidence(project)
    e = {"id": f"e{max([int(x['id'][1:]) for x in ev if x['id'][1:].isdigit()] or [0]) + 1}", "claim": claim, "kind": kind, "publisher": publisher, "date": pub_date or "",
         "headline": headline, "url": url, "domain": _domain(url), "quote": quote, "timestamp": timestamp, "asset": asset, "media_class": media_class or ("document" if kind in ("report", "filing", "paper", "document") else "reporting"),
         "licence": licence or ("cite only" if not asset else ""), "attribution": attribution or f"{publisher}{', ' + pub_date if pub_date else ''}", "primary": bool(primary or kind in PRIMARY_KINDS or is_primary(_domain(url))),
         "confirmed": False, "accessed": date.today().isoformat(), "note": note}
    if asset:                                                     # a file must already be licence-cleared in the asset ledger
        led = {a["file"]: a for a in read_json(project / "assets" / "ledger.json", default={"assets": []})["assets"]}
        if asset not in led:
            die(f"{asset} has no licence record: bring it in with `director assets fetch/add` first")
        e["licence"] = (led[asset].get("licence") or {}).get("name", e["licence"])
        set_class(project, asset, e["media_class"], pub_date, quiet=True)
    ev.append(e)
    write_json(ev_path(project), {"evidence": ev})
    return e


def confirm(project: Path, eid: str, manual: str | None = None) -> dict:
    """A headline may be shown word for word only after it has been matched against the publisher's own page."""
    ev = evidence(project)
    e = next((x for x in ev if x["id"] == eid), None)
    if not e:
        die(f"no evidence '{eid}'")
    if manual:
        e.update(confirmed=True, confirmed_how=f"read in the browser: {manual}", confirmed_on=date.today().isoformat())
    else:
        try:
            r = requests.get(e["url"], headers=UA, timeout=30)
        except Exception as ex:
            die(f"could not open the page ({str(ex)[:80]}). Open it in the browser and use --manual \"what you saw\"")
        if r.status_code != 200:
            die(f"the page answered {r.status_code} to an automated reader. Open it in the browser and use --manual \"what you saw\"")
        if "pdf" in r.headers.get("content-type", "").lower() or r.content[:5] == b"%PDF-":
            body = norm(_pdf_text(r.content, 400 if e.get("quote") else 2))
            want = norm(e["headline"])
            if not want or want not in body[:6000]:
                die("the title was not found in the first pages of the PDF. Correct the entry to the document's exact title, or confirm by hand with --manual")
            e.update(confirmed=True, confirmed_how="title matched in the document (PDF)", confirmed_on=date.today().isoformat(), quote_found=bool(e.get("quote")) and norm(e["quote"]) in body)
            write_json(ev_path(project), {"evidence": ev})
            return e
        page = r.content.decode(r.encoding or "utf-8", "replace")
        titles = re.findall(r"<title[^>]*>(.*?)</title>", page, re.S | re.I) + re.findall(r'property=["\']og:title["\'][^>]*content=["\'](.*?)["\']', page, re.S | re.I) \
            + re.findall(r'content=["\'](.*?)["\'][^>]*property=["\']og:title["\']', page, re.S | re.I) + re.findall(r"<h[12][^>]*>(.*?)</h[12]>", page, re.S | re.I)
        titles = [norm(re.sub(r"<[^>]+>", " ", t)) for t in titles]
        want = norm(e["headline"])
        if not want:
            die("this entry has no headline to confirm")
        if not any(want in t or (len(t) > 20 and t in want) for t in titles):
            die(f"the headline was not found on the page. Page titles: {[t[:90] for t in titles[:3]]}. Correct the entry to the publisher's exact wording, or do not show it")
        body = norm(re.sub(r"<script.*?</script>|<style.*?</style>|<[^>]+>", " ", page, flags=re.S))
        e.update(confirmed=True, confirmed_how="headline matched on the publisher's page", confirmed_on=date.today().isoformat(),
                 quote_found=bool(e.get("quote")) and norm(e["quote"]) in body)
    write_json(ev_path(project), {"evidence": ev})
    return e


def _pdf_text(data: bytes, pages: int = 3) -> str:
    """Text of a PDF's first pages through macOS PDFKit (skill/tools/pdf_text.swift)."""
    import shutil, subprocess, tempfile
    from .common import HOME
    tool, code = CACHE / "bin" / "pdf_text", HOME / "skill" / "tools" / "pdf_text.swift"
    if not tool.exists() or tool.stat().st_mtime < code.stat().st_mtime:
        if not shutil.which("swiftc"):
            die("reading a PDF needs macOS with the Swift compiler. Open the document yourself and confirm with --manual \"what you saw\"")
        tool.parent.mkdir(parents=True, exist_ok=True)
        subprocess.run(["swiftc", "-O", str(code), "-o", str(tool)], check=True, capture_output=True)
    with tempfile.TemporaryDirectory() as d:
        f = Path(d) / "doc.pdf"; f.write_bytes(data)
        return subprocess.run([str(tool), str(f), str(pages)], capture_output=True, text=True).stdout


def set_class(project: Path, file: str, media_class: str, recorded: str = "", depicts: str = "", quiet: bool = False) -> None:
    """Record what a picture or clip is: archive of the event, reporting, a document, an illustration or a reconstruction."""
    if media_class not in CLASSES:
        die(f"class must be one of: {', '.join(CLASSES)}")
    p = project / "assets" / "ledger.json"
    led = read_json(p, default={"assets": []})
    a = next((x for x in led["assets"] if x["file"] == file), None)
    if not a:
        die(f"{file} is not in the licence ledger")
    a["media_class"] = media_class
    if recorded: a["recorded"] = recorded
    if depicts: a["depicts"] = depicts
    write_json(p, led)
    if not quiet:
        info(f"[news] {file}: {media_class}" + (f", recorded {recorded}" if recorded else ""))


OFFICIAL = re.compile(r"(\.gov(\.[a-z]{2})?|\.nic\.in|\.gouv\.fr|\.europa\.eu|\.int|\.mil)$|^(rbi\.org\.in|npci\.org\.in|sebi\.gov\.in|bseindia\.com|nseindia\.com|nasa\.gov|who\.int|worldbank\.org|imf\.org|bis\.org|un\.org|oecd\.org)$")

def is_primary(domain: str) -> bool:
    """Government bodies, central banks, regulators, exchanges and international institutions publish the record itself."""
    return bool(OFFICIAL.search(domain or ""))


def verify(project: Path) -> list[tuple[str, str]]:
    """Cross-verification: a significant claim stands on two independent publishers or one primary document."""
    claims = read_json(project / "research" / "claims.json", default={"claims": []})["claims"]
    ev, out = evidence(project), []
    for c in claims:
        mine = [e for e in ev if e.get("claim") == c["id"]]
        doms = {e["domain"] for e in mine} | {_domain(s.get("url", "")) for s in c.get("sources", []) if s.get("url")}
        prim = any(e.get("primary") for e in mine) or any(s.get("primary") for s in c.get("sources", [])) or any(is_primary(d) for d in doms)
        sig = c.get("significant", c.get("type") in ("statistic", "event", "quote", "date", "financial"))
        if c.get("status") not in ("verified", "corrected"):
            continue
        if not doms:
            out.append(("FAIL", f"claim {c['id']} is marked {c['status']} but has no source at all"))
        elif sig and len(doms) < 2 and not prim:
            out.append(("WARN", f"claim {c['id']} rests on one publisher ({next(iter(doms))}) and no primary document: find a second independent source or the original record"))
        else:
            out.append(("PASS", f"claim {c['id']}: {len(doms)} independent publisher(s)" + (", primary document" if prim else "")))
    for e in ev:
        if e.get("asset") and not e.get("licence"):
            out.append(("FAIL", f"evidence {e['id']} uses {e['asset']} with no licence recorded"))
    return out


def manifest(project: Path) -> Path:
    claims = {c["id"]: c.get("text", "") for c in read_json(project / "research" / "claims.json", default={"claims": []})["claims"]}
    led = {a["file"]: a for a in read_json(project / "assets" / "ledger.json", default={"assets": []})["assets"]}
    p = project / "research" / "evidence_manifest.csv"
    cols = ["id", "claim", "claim_text", "kind", "media_class", "publisher", "publication_date", "headline_or_title", "source_url", "timestamp", "quote", "asset_file", "licence", "attribution", "primary", "confirmed", "accessed"]
    with open(p, "w", newline="") as f:
        w = csv.writer(f); w.writerow(cols)
        for e in evidence(project):
            w.writerow([e["id"], e.get("claim") or "", claims.get(e.get("claim"), ""), e["kind"], e.get("media_class", ""), e["publisher"], e.get("date", ""), e.get("headline", ""), e["url"], e.get("timestamp", ""),
                        e.get("quote", ""), e.get("asset", ""), e.get("licence", ""), e.get("attribution", ""), "yes" if e.get("primary") else "", "yes" if e.get("confirmed") else "no", e.get("accessed", "")])
        for file, a in led.items():                                # classified media that is not tied to an evidence entry still belongs in the record
            if a.get("media_class") and not any(e.get("asset") == file for e in evidence(project)):
                w.writerow(["", "", "", a.get("kind", ""), a["media_class"], a.get("author", "") or a.get("provider", ""), a.get("recorded", ""), a.get("title", ""), a.get("source_url", ""), "", "", file,
                            (a.get("licence") or {}).get("name", ""), a.get("attribution", "") or a.get("credit", ""), "", "", a.get("fetched", "")[:10] if a.get("fetched") else ""])
    return p


# ------------------------------------------------------------------------------------------------ plan check (used by qa)

NEWS_LAYERS = {"Newspaper", "HeadlineMontage", "WordMatch", "NewsCard", "DocumentReveal", "Citation", "KeyFigures", "ArticleHighlight"}

def _shown(L: dict) -> list[dict]:
    """The news statements a layer puts on screen: {headline, publisher, date, verbatim}."""
    p, t = L["props"], L["type"]
    if t == "HeadlineMontage":
        return [{"headline": i.get("headline", ""), "publisher": i.get("publisher", ""), "date": i.get("date", ""), "verbatim": True} for i in p.get("items", [])]
    if t == "Newspaper":
        return [{"headline": p.get("headline", ""), "publisher": p.get("masthead", "") or p.get("source", ""), "date": p.get("date", ""), "verbatim": not p.get("summary")}]
    if t == "NewsCard":
        return [{"headline": p.get("headline", ""), "publisher": p.get("publisher", ""), "date": p.get("date", ""), "verbatim": p.get("mode", "headline") == "headline"}]
    if t == "DocumentReveal":
        return [{"headline": p.get("title", ""), "publisher": p.get("issuer", ""), "date": p.get("date", ""), "verbatim": True}]
    if t == "WordMatch":
        return [{"headline": i.get("headline", ""), "publisher": i.get("publisher", ""), "date": i.get("date", ""), "verbatim": True, "word": p.get("word", "")} for i in p.get("items", [])]
    if t == "Citation":
        return [{"headline": i.get("title", ""), "publisher": i.get("publisher", ""), "date": i.get("date", ""), "verbatim": bool(i.get("title"))} for i in (p.get("items") or [p])]
    return []


def check(project: Path, r: dict) -> list[tuple[str, str]]:
    """Nothing news-like may be on screen unless the evidence file backs it: right words, right publisher, right date, confirmed."""
    ev = {e["id"]: e for e in evidence(project)}
    out, used_news = [], 0
    for L in r["layers"]:
        if L["type"] not in NEWS_LAYERS:
            continue
        if L["type"] == "ArticleHighlight" and not L["props"].get("src") and not L.get("evidence"):
            continue                                              # a passage of our own text is not a news item
        used_news += 1
        ids = L.get("evidence") or []
        if L["type"] == "KeyFigures" and not ids:
            if not L.get("claims"):
                out.append(("FAIL", f"layer {L['id']} (KeyFigures) shows figures with no claim or evidence id"))
            continue
        if not ids:
            out.append(("FAIL", f"layer {L['id']} ({L['type']}) shows news or a document with no evidence id: add \"evidence\": [\"e1\"] or remove it"))
            continue
        missing = [i for i in ids if i not in ev]
        if missing:
            out.append(("FAIL", f"layer {L['id']} cites evidence that does not exist: {', '.join(missing)}"))
            continue
        pool = [ev[i] for i in ids]
        for s in _shown(L):
            if not (s["headline"] or s["publisher"]):
                continue
            same_pub = lambda e: bool(s["publisher"]) and (norm(s["publisher"]) in norm(e["publisher"]) or norm(e["publisher"]) in norm(s["publisher"]))
            if s["verbatim"] and s["headline"]:
                m = next((e for e in pool if norm(s["headline"]) == norm(e.get("headline", ""))), None)
                if not m:
                    out.append(("FAIL", f"layer {L['id']}: the wording \"{s['headline'][:70]}\" is not the headline or title recorded in {', '.join(ids)}. Show the exact wording, or use a summary graphic (mode summary)"))
                    continue
            else:                                                     # a summary or a bare citation: it must still name a publisher the evidence holds
                m = next((e for e in pool if same_pub(e)), None)
                if not m:
                    out.append(("FAIL", f"layer {L['id']}: names \"{s['publisher']}\" but none of {', '.join(ids)} is from that publisher"))
                    continue
            if s.get("word") and norm(s["word"]) not in norm(s["headline"]):
                out.append(("FAIL", f"layer {L['id']}: the match word \"{s['word']}\" is not in the headline \"{s['headline'][:60]}\""))
            if s["verbatim"] and not m.get("confirmed"):
                out.append(("FAIL", f"layer {L['id']}: {m['id']} has not been confirmed against the publisher's page (`director news confirm`)"))
            if s["publisher"] and norm(s["publisher"]) not in norm(m["publisher"]) and norm(m["publisher"]) not in norm(s["publisher"]):
                out.append(("FAIL", f"layer {L['id']}: shows publisher \"{s['publisher']}\" but {m['id']} is from {m['publisher']}"))
            if s["date"] and m.get("date") and not _same_day(s["date"], m["date"]):
                out.append(("FAIL", f"layer {L['id']}: shows date \"{s['date']}\" but {m['id']} is dated {m['date']}"))
            if not s["verbatim"] and m.get("claim") and L.get("claims") and m["claim"] not in L["claims"]:
                out.append(("WARN", f"layer {L['id']}: its summary cites {m['id']} (claim {m['claim']}) but the layer lists other claims"))
        said = L["props"].get("passage") or L["props"].get("quote")
        if said and L["type"] in ("DocumentReveal", "NewsCard") and not any(norm(said) in norm(e.get("quote", "")) for e in pool):
            out.append(("FAIL", f"layer {L['id']}: the quoted words are not in the quotation recorded in {', '.join(ids)}. Quote only what the evidence file holds, word for word"))
        if L["type"] == "ArticleHighlight" and L["props"].get("src"):
            e = pool[0]
            if e.get("asset") != L["props"]["src"]:
                out.append(("FAIL", f"layer {L['id']} shows a page scan that is not the licensed asset recorded in {e['id']}"))
    led = {a["file"]: a for a in read_json(project / "assets" / "ledger.json", default={"assets": []})["assets"]}
    if ev or any(a.get("media_class") for a in led.values()):
        fps = r["meta"]["fps"]
        labels = [(L["from"], L["from"] + L["frames"]) for L in r["layers"] if L["type"] == "MediaLabel"]
        for L in r["layers"]:
            if L["type"] not in ("Video", "Image", "Parallax", "FreezeFrame", "Print", "SplitScreen"):
                continue
            files = [L["props"].get(k) for k in ("src", "bg")] + [p.get("src") for p in L["props"].get("panes", [])]
            for f in filter(None, files):
                a = led.get(f) or led.get(re.sub(r"_(fg\.png|plate\.jpg)$", ".jpg", f))
                if not a:
                    continue
                cls = a.get("media_class")
                labelled = any(a0 < L["from"] + L["frames"] and b0 > L["from"] for a0, b0 in labels) or re.search(r"illustrat|reconstruct|recreat|representat", str(L["props"].get("credit", "")) + str(L["props"].get("caption", "")), re.I)
                if cls in ("illustrative", "reconstruction") and not labelled:
                    out.append(("WARN", f"layer {L['id']}: {f} is {cls} but is not labelled on screen (add a MediaLabel, or say so in its credit) at {L['from'] / fps:.1f}s"))
                elif not cls:
                    out.append(("WARN", f"layer {L['id']}: {f} has no media class. Say what it is (`director news classify`): archive of the event, reporting, document, illustrative or reconstruction"))
    if not out:
        out.append(("PASS", f"{used_news} news or document graphics, each backed by confirmed evidence" if used_news else "no news or document graphics in this video"))
    elif not any(l == "FAIL" for l, _ in out) and used_news:
        out.insert(0, ("PASS", f"{used_news} news or document graphics, each backed by confirmed evidence"))
    return out


def _same_day(a: str, b: str) -> bool:
    def parse(s):
        s = s.strip()
        for f in ("%Y-%m-%d", "%Y-%m", "%d %B %Y", "%B %d, %Y", "%d %b %Y", "%b %d, %Y", "%A %d %B %Y", "%B %Y", "%Y"):
            try:
                return datetime.strptime(s, f).date(), f
            except ValueError:
                pass
        return None, None
    (da, fa), (db, fb) = parse(a), parse(b)
    if not da or not db:
        return norm(a) == norm(b)
    if "%d" not in (fa or "") or "%d" not in (fb or ""):          # only month or year shown
        return da.year == db.year and (("%B" not in fa and "%b" not in fa and "%m" not in fa) or ("%B" not in fb and "%b" not in fb and "%m" not in fb) or da.month == db.month)
    return da == db


# ------------------------------------------------------------------------------------------------ command line

def cli(a) -> None:
    from .common import PROJECTS
    proj = (PROJECTS / a.project) if a.project else None
    if proj and not (proj / "project.json").exists():
        die(f"no such project: {a.project}")
    need = lambda: proj or die("this action needs a project")
    if a.action == "sources":
        reg = sources()
        for s in reg["sources"]:
            key = "" if not s["key_env"] else (" [key set]" if _key(s["key_env"]) else f" [needs {s['key_env']}]")
            print(f"{s['name']:<40} {s['route']:<5} {s['status']:<20} {s['reuse']}{key}")
        print("\nreuse: " + "; ".join(f"{k} = {v}" for k, v in reg["reuse_key"].items()))
    elif a.action == "queries":
        for c in queries(need(), a.q or ""):
            print(f"{c['claim']} [{c['status']}] {c['text'][:90]}\n    " + "\n    ".join(c["queries"]) + (f"\n    dates: {c['date_from']} to {c['date_to']}" if c["date_from"] else ""))
    elif a.action == "search":
        if not a.q: die("search needs --q")
        res = search(a.q, a.providers.split(",") if a.providers else None, a.limit, a.date_from, a.date_to, a.country, proj, a.claim)
        for n, s in res["sources"].items():
            print(f"  {n}: {s}")
        for i, h in enumerate(res["hits"]):
            print(f"[{i}] {h['date'] or '????-??-??'}  {h['publisher'][:26]:<26} {h['title'][:110]}\n      {h['url'][:140]}")
        if proj: print(f"\nsaved to research/news_hits.json; record one with: director news add {a.project} --hit N --claim cX [--url <publisher's own address>]")
    elif a.action == "add":
        h = {}
        if a.hit is not None:
            hits = read_json(need() / "research" / "news_hits.json", default={"hits": []})["hits"]
            if a.hit >= len(hits): die("no such hit; run news search first")
            h = hits[a.hit]
        e = add(need(), a.claim, a.url or h.get("url", ""), a.publisher or h.get("publisher", ""), a.date or h.get("date", ""), a.headline or h.get("title", ""), a.kind, a.quote or "", a.timestamp or "",
                a.asset or "", a.media_class or "", a.licence or "", a.attribution or "", a.primary, a.note or "")
        print(json.dumps(e, indent=1, ensure_ascii=False))
        print("not yet confirmed: run `director news confirm` before showing this headline word for word")
    elif a.action == "confirm":
        e = confirm(need(), a.id or die("confirm needs --id"), a.manual)
        print(f"{e['id']} confirmed: {e['confirmed_how']}" + ("; quote found on the page" if e.get("quote_found") else ("; QUOTE NOT FOUND on the page" if e.get("quote") and "quote_found" in e else "")))
    elif a.action == "classify":
        set_class(need(), a.asset or die("classify needs --asset"), a.media_class or die("classify needs --class"), a.date or "", a.note or "")
    elif a.action == "verify":
        res = verify(need())
        for level, msg in res: print(f"{level:<5} {msg}")
        raise SystemExit(1 if any(l == "FAIL" for l, _ in res) else 0)
    elif a.action == "check":
        r = read_json(need() / "plan" / "resolved.json", default=None) or die("resolve the plan first")
        res = check(proj, r)
        for level, msg in res: print(f"{level:<5} {msg}")
        raise SystemExit(1 if any(l == "FAIL" for l, _ in res) else 0)
    elif a.action == "manifest":
        print(manifest(need()))
    elif a.action == "list":
        for e in evidence(need()):
            print(f"{e['id']:<4} {e.get('claim') or '-':<5} {'ok ' if e.get('confirmed') else '?? '} {e['kind']:<12} {e.get('date') or '':<11} {e['publisher'][:22]:<22} {e.get('headline', '')[:80]}")
