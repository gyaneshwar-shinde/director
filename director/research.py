"""Research helpers: scholarly search (OpenAlex, Crossref), reference lookups (Wikipedia, World Bank data)
and the claims ledger that ties every on-screen fact to a source. General web research is done by the agent
with its own search tools; this module covers structured sources and enforces the no-fabrication rule."""
from __future__ import annotations

import json
from pathlib import Path
from urllib.parse import quote

import requests

from .common import die, now_iso, project_path, read_json, write_json

UA = {"User-Agent": "DIRECTOR-video-pipeline/0.1 (local production tool; python-requests)"}
STATUSES = {"verified", "corrected", "unsupported", "false", "misleading", "opinion", "unchecked"}


def _get(url, **kw):
    r = requests.get(url, headers=UA, timeout=30, **kw)
    r.raise_for_status()
    return r.json()


def papers(q: str, limit: int = 6, year_from: int | None = None) -> list[dict]:
    params = {"search": q, "per-page": limit, "sort": "relevance_score:desc"}
    if year_from:
        params["filter"] = f"from_publication_date:{year_from}-01-01"
    out = []
    for w in _get("https://api.openalex.org/works", params=params).get("results", []):
        inv = w.get("abstract_inverted_index") or {}
        pos = sorted((p, t) for t, ps in inv.items() for p in ps)
        src = ((w.get("primary_location") or {}).get("source") or {})
        out.append({"title": w.get("title"), "year": w.get("publication_year"), "venue": src.get("display_name"),
                    "authors": [a["author"]["display_name"] for a in w.get("authorships", [])[:5]],
                    "doi": w.get("doi"), "cited_by": w.get("cited_by_count"), "open_access": (w.get("open_access") or {}).get("oa_url"),
                    "type": w.get("type"), "abstract": " ".join(t for _, t in pos)[:900]})
    return out


def doi(d: str) -> dict:
    m = _get(f"https://api.crossref.org/works/{quote(d.replace('https://doi.org/', ''))}")["message"]
    return {"title": (m.get("title") or [""])[0], "container": (m.get("container-title") or [""])[0], "publisher": m.get("publisher"),
            "year": (m.get("issued", {}).get("date-parts") or [[None]])[0][0], "type": m.get("type"),
            "authors": [f"{a.get('given', '')} {a.get('family', '')}".strip() for a in m.get("author", [])[:8]], "url": m.get("URL")}


def wiki(q: str, limit: int = 3) -> list[dict]:
    hits = _get("https://en.wikipedia.org/w/api.php", params={"action": "query", "list": "search", "srsearch": q, "format": "json", "srlimit": limit})["query"]["search"]
    out = []
    for h in hits:
        s = _get(f"https://en.wikipedia.org/api/rest_v1/page/summary/{quote(h['title'].replace(' ', '_'))}")
        out.append({"title": s.get("title"), "extract": s.get("extract"), "url": s.get("content_urls", {}).get("desktop", {}).get("page"),
                    "note": "Wikipedia is a lead, not a citation: follow its references to a primary source."})
    return out


def worldbank(country: str, indicator: str) -> dict:
    d = _get(f"https://api.worldbank.org/v2/country/{country}/indicator/{indicator}", params={"format": "json", "per_page": 200})
    if len(d) < 2 or not d[1]:
        die("no World Bank data for that country/indicator")
    pts = sorted([[int(r["date"]), r["value"]] for r in d[1] if r["value"] is not None])
    return {"indicator": d[1][0]["indicator"]["value"], "country": d[1][0]["country"]["value"], "points": pts,
            "source": f"World Bank, {d[1][0]['indicator']['value']} ({indicator})", "url": f"https://data.worldbank.org/indicator/{indicator}?locations={country}",
            "last_updated": d[0].get("lastupdated")}


def check(project: Path) -> list[str]:
    path = project / "research" / "claims.json"
    data = read_json(path, default={"claims": []})
    problems, seen = [], set()
    for c in data["claims"]:
        cid = c.get("id")
        if not cid or cid in seen:
            problems.append(f"claim missing/duplicate id: {cid}")
        seen.add(cid)
        st = c.get("status", "unchecked")
        if st not in STATUSES:
            problems.append(f"{cid}: unknown status '{st}'")
        if st in ("verified", "corrected"):
            srcs = c.get("sources", [])
            if not srcs:
                problems.append(f"{cid}: {st} but no sources")
            for s in srcs:
                if not s.get("url") or not s.get("title"):
                    problems.append(f"{cid}: source needs title and url")
                if not s.get("quote") and not s.get("data"):
                    problems.append(f"{cid}: source '{s.get('title', '')[:40]}' has no supporting quote/data copied from the page (required so the citation is checkable)")
        if st == "corrected" and not c.get("correction"):
            problems.append(f"{cid}: corrected but no correction text")
    counts = {}
    for c in data["claims"]:
        counts[c.get("status", "unchecked")] = counts.get(c.get("status", "unchecked"), 0) + 1
    print(f"claims: {len(data['claims'])}  " + "  ".join(f"{k}={v}" for k, v in sorted(counts.items())))
    for p in problems:
        print("PROBLEM:", p)
    return problems


def citations(project: Path) -> str:
    data = read_json(project / "research" / "claims.json", default={"claims": []})
    lines = ["# Research citations", "", f"Generated {now_iso()}. Each claim lists the evidence it rests on.", ""]
    n = 0
    for c in data["claims"]:
        lines.append(f"## {c['id']}: {c.get('text', '')}")
        lines.append(f"Status: **{c.get('status', 'unchecked')}**" + (f". Correction: {c['correction']}" if c.get("correction") else "") + (f". Note: {c['note']}" if c.get("note") else ""))
        for s in c.get("sources", []):
            n += 1
            lines.append(f"{n}. {s.get('title')}. {s.get('publisher', '')}{', ' + str(s['date']) if s.get('date') else ''}. {s.get('url')}" + (f"\n   > {s['quote']}" if s.get("quote") else ""))
        lines.append("")
    return "\n".join(lines)


def cli(a):
    if a.action == "papers":
        print(json.dumps(papers(a.q, a.limit, a.year_from), indent=1, ensure_ascii=False))
    elif a.action == "doi":
        print(json.dumps(doi(a.doi), indent=1, ensure_ascii=False))
    elif a.action == "wiki":
        print(json.dumps(wiki(a.q, a.limit), indent=1, ensure_ascii=False))
    elif a.action == "worldbank":
        print(json.dumps(worldbank(a.country, a.indicator), ensure_ascii=False))
    elif a.action == "check":
        raise SystemExit(1 if check(project_path(a.project)) else 0)
    elif a.action == "cite":
        p = project_path(a.project)
        (p / "research" / "citations.md").write_text(citations(p))
        print(p / "research" / "citations.md")
