# Research and facts

The rule: **nothing factual reaches the screen, the captions' corrections, or the post description unless it is in the claims ledger with evidence you have read.** No invented statistics, studies, quotations or sources. If the evidence is not found, the claim is not shown.

## The claims ledger

`projects/<slug>/research/claims.json`:

```json
{"claims": [
  {"id": "c3",
   "text": "Crippen's heart rate went up to about 130 at launch",
   "type": "statistic | historical | scientific | quote | definition | attribution",
   "src": "A", "words": [126, 133],
   "status": "verified | corrected | unsupported | false | misleading | opinion | unchecked",
   "note": "First-person recollection, corroborated by a secondary source.",
   "correction": "what is actually true (when status is corrected / false / misleading)",
   "handled": "how the edit deals with a problem claim (cut / corrected on screen / kept as opinion)",
   "sources": [
     {"title": "40 years since the first space shuttle mission, STS-1",
      "publisher": "Astronomy magazine", "date": "2021-04-12",
      "url": "https://…", "accessed": "2026-12-28",
      "quote": "…Crippen's peaked at almost 130."}
   ]}
]}
```

- `words` ties a claim to the transcript so QA can see whether a problem claim is still in the edit.
- `verified` and `corrected` require at least one source with `url`, `title`, and a `quote` (verbatim, copied from the page you actually opened) or `data` (the exact figures with their table or series name).
- Layers that state a fact list the claim ids in `claims`. QA fails the render when a fact graphic has no verified claim, and when a claim marked `false`, `misleading` or `unsupported` is still spoken without `handled`.

`$D research check <slug>` validates the ledger. `$D research cite <slug>` writes `citations.md`.

## Process

1. **Extract.** Read the transcript and list every checkable statement: numbers, dates, names, "studies show", cause-and-effect, superlatives ("the first", "the largest"), quotations. Add the facts you plan to introduce yourself (context titles, stats).
2. **Search.** Use web search plus the built-in lookups:
   - `$D research papers --q "…" [--year-from 2018]`: scholarly works (OpenAlex) with citation counts, DOIs
   - `$D research doi --doi 10.…`: resolve a DOI to authoritative metadata (Crossref)
   - `$D research wiki --q "…"`: orientation and leads only; follow Wikipedia's references to the primary source
   - `$D research worldbank --country IND --indicator NY.GDP.MKTP.CD`: official country statistics
3. **Open the source and read the passage.** A search snippet is not evidence. Copy the exact sentence or figure into the ledger.
4. **Judge.** Set the status. Write a `note` for anything nuanced (old data, a contested finding, a first-person recollection, a single study).
5. **Decide the edit.** Verified → may be visualised. False or misleading → cut it, or keep it and correct on screen with the source. Unsupported → no graphic; consider cutting. Opinion → fine, but never dress an opinion as a statistic.

## Source quality

Prefer, in order: primary data and official records (government statistics, agency pages, court and company filings); peer-reviewed research and systematic reviews; major reference works and established news organisations with named authors; reputable specialist publications. Use press releases, company blogs and advocacy sites only for what the organisation itself claims, attributed as such. Do not rely on content farms, undated pages, AI-generated summaries or pages that cite nothing.

For science and health: one study is not "studies show". Prefer reviews and meta-analyses, state the population and the size of the effect, and distinguish correlation from causation. Check that the paper has not been retracted. For numbers: record the year, the unit and the definition; say "about" when rounding; never extrapolate to a newer year.

Two independent sources for anything surprising, contested or central to the video.

## Quotations

Only verbatim words from a source you have opened, attributed to the right person, with the context preserved. Do not shorten a quote in a way that changes its meaning; mark omissions with an ellipsis. Never invent a quote "in the spirit of" a person. The speaker's own words in the footage need no external source, but a factual claim inside them still does.

## When the speaker is wrong

- Minor slip (a date off by a year, a rounded number): correct on screen, e.g. a `SourceTag` or a `Stat` with the correct figure, and record `status: "corrected"`.
- Central claim is false or unsupported: stop and tell the user before building the video around it. This is one of the few cases where you must ask.
- Never "fix" the speaker by splicing different words together.

## News and archive evidence

What will be *shown* as news or as a document (a headline, a clipping, a report page, a clip) is recorded separately in `research/evidence.json` and confirmed against the publisher's own page. Procedure, commands and integrity rules: `news-and-archive.md`. A significant claim should stand on two independent publishers or one primary document (`$D news verify`).

## In the deliverables

`citations.md` lists every claim with its evidence; `evidence_manifest.csv` lists every report, document and clip shown, with source, date, timestamp, licence and attribution; `post.txt` may include a short sources line. Anything stated in the title, description or cover follows the same standard as the video.
