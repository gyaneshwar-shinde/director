# News and archive engine

**Standing rule (user instruction, 2026-12-28).** For any video that states facts, research the news and archive record behind the script and show authentic supporting material: real reports, real documents, real film. Never invent a headline, an article screenshot, a quotation, an interview or historical footage. This file is the procedure; `registry/news_sources.json` is the source list; `research/evidence.json` in each project is the record.

Discovery is not permission. Most news publishers' pages, pictures and footage are copyrighted, so the default for news is **cite, do not copy**: an original graphic carrying the publication's name, the date and either the exact headline or a labelled summary.

## The ten rules

1. Analyse every factual statement in the script. Each one becomes a claim in `research/claims.json`.
2. Build targeted searches from names, dates, places, events and context (`$D news queries`).
3. Search several credible sources and cross-verify significant claims: two independent publishers, or one primary document.
4. Prefer original reporting, primary documents and authentic archive footage over re-tellings.
5. Find the most relevant clips, timestamps, photographs, headlines and evidence; record where in the clip or document the proof sits.
6. Check copyright, licence, editorial-use limits and commercial reuse for every asset separately.
7. Download only authorised assets through permitted routes (`$D assets fetch`, or the browser with the user's permission).
8. Use paid news archives only when the user explicitly authorises them.
9. If footage or a newspaper screenshot cannot be licensed, make an original editorial graphic: factual summary, publication name, date, source reference.
10. Never fabricate headlines, article screenshots, quotations, interviews or historical footage.

## Commands

```bash
$D news sources                                   # every platform: route, status, what may be reused, which keys are set
$D news queries <slug> --q "<subject>"            # search queries for each claim (names, dates, numbers); writes research/queries.json
$D news search <slug> --q "..." --from 2026-12-01 --to 2026-12-10 [--providers googlenews,gdelt,guardian] [--country india] [--claim c1]
$D news add <slug> --hit 2 --claim c1 --url <publisher's own address> [--quote "exact words"]      # or give --publisher --date --headline by hand
$D news add <slug> --claim c2 --kind report --url ... --publisher "..." --date ... --headline "exact title"
$D news add <slug> --kind footage --asset assets/broll/x.mp4 --class archive --timestamp "0:00-1:48" --url ... --publisher ... --date ... --headline "..."
$D news confirm <slug> --id e1                    # opens the publisher's page (or PDF) and matches the headline and the quotation, word for word
$D news confirm <slug> --id e1 --manual "read on the page in the browser, 28 Dec"                   # when the page refuses automated readers
$D news classify <slug> --asset assets/broll/x.mp4 --class archive --date 1958-02-03                # archive | reporting | document | illustrative | reconstruction
$D news verify <slug>                             # cross-verification: which claims rest on one publisher
$D news check <slug>                              # the plan against the evidence file (also runs inside qa)
$D news manifest <slug>                           # research/evidence_manifest.csv (also written by export)
$D assets search <slug> --kind video --providers newsreel,prelinger,usgov,nasa,wikimedia --q "..."  # authentic film that may be reused
```

`--kind`: article, headline, footage, tv, photo, press_conference, interview, announcement, report, filing, paper, document.

## Procedure

1. **Claims first.** Write every factual statement to `claims.json` (`research-and-facts.md`). Mark the significant ones: statistics, events, dates, quotations, financial figures.
2. **Queries.** `news queries` gives a starting set per claim. Sharpen them: add the exact figure, the month, the person.
3. **Search widely.** Google News and GDELT find coverage and dates; the publisher feeds (The Hindu, Indian Express, Economic Times, Mint, Moneycontrol, TechCrunch, BBC, PIB) cover only the latest items; Guardian, NewsAPI and Trove need free keys. A source that fails is reported and skipped. For anything older or thin, use web search too.
4. **Go to the origin.** A news story about a report is not the report. Find the regulator's table, the company filing, the paper, the press release, and record that as the evidence (`--kind report|filing|paper|announcement`). Government bodies, central banks, regulators, exchanges and international institutions count as primary.
5. **Record and confirm.** `news add` writes the evidence entry; `news confirm` matches the headline (and quotation) against the publisher's own page or PDF. Google News links are redirects: open one and record the publisher's own address. If the wording on the page differs, correct the entry to the page, never the other way round.
6. **Cross-verify.** `news verify` warns when a significant claim rests on one publisher with no primary document. Find a second independent publisher or the original record, or soften the claim.
7. **Decide what may be shown** (table below), fetch what is reusable, and classify every picture and clip.
8. **Build the graphics** with `evidence` ids on each layer, then `news check` and `qa`.

## What may be shown

| Material | Reuse | Show it as |
|---|---|---|
| Public-domain or openly licensed film and photographs (Universal Newsreels, Prelinger, US government film, NASA, Wikimedia with a clear licence) | Yes, licence recorded per item | The footage itself, with a `MediaLabel` (archive, date, source) |
| Scans of old newspapers the holding library says are free of known restrictions (Chronicling America, Trove, Europeana per item) | Per item; read the rights statement | The scan, zoomed (`ArticleHighlight` with `src`, or `DocumentReveal` with `src`) |
| Government and institutional reports, releases, filings, research papers | Facts and short quotations with attribution; page images only where the licence allows | `DocumentReveal` (title, issuer, date and the exact passage; the rest is grey bars) |
| Current news articles and headlines (The Hindu, Indian Express, Economic Times, Mint, Moneycontrol, TechCrunch, BBC, Guardian, Reuters and others) | Cite only | `NewsCard`, `HeadlineMontage`, `WordMatch`, `Newspaper`, `Citation`: the publication's name in plain type, the date, the exact headline or a labelled summary |
| Television news, agency footage and newsreel libraries (BBC, Reuters, AP Archive, British Pathé) | Paid licence | Not at all unless the user buys the licence. Use a `NewsCard` summary, or free archive film of the same event |
| Paid archives (British Newspaper Archive and similar) | Only when the user authorises it | As their licence allows |

Never: a screenshot of a news site or paper you have no licence for, a publisher's logo or page design, a mocked-up article, a headline you wrote set in a newspaper style, a quotation tidied into something the person did not say.

## The graphics

All are in `components.md`; all need `"evidence": ["e1", …]` on the layer.

| Need | Layer |
|---|---|
| Rapid montage of headlines | `HeadlineMontage` (pile or column) |
| The same word across many papers | `WordMatch` |
| One report behind a claim | `NewsCard` mode `headline` (exact words) or `summary` (your words, labelled) |
| A bulletin-style band | `NewsCard` variant `band` (labelled "Reported", never a channel's look) |
| A printed clipping | `Newspaper` with the publication's name as `masthead` |
| A report, release, filing, order | `DocumentReveal` with `passage` |
| A research finding | `DocumentReveal` kind `research paper`, with authors |
| Figures from a filing or official table | `KeyFigures` with claim ids |
| A citation while a fact is on screen, or closing sources | `Citation` style `tag` or `list` |
| Authorised page scan, zoomed | `ArticleHighlight` or `DocumentReveal` with `src` |
| Order of events | `Timeline` |
| News or archive film montage | `Video` layers in true order + `MediaLabel` + `Citation` |
| Press conference or interview cutaway | licensed `Video` + `LowerThird` (who, where, when) + `MediaLabel` |

Choose them like any other effect (`effects.md`, family `news`): one or two kinds per video, each for a reason.

## Integrity

- **Meaning.** An excerpt keeps its sense. Do not cut inside a sentence so it says something else, and do not pair a quotation with a question it did not answer.
- **Order.** Events stay in the order they happened. A montage may compress time, not rearrange cause and effect.
- **Context.** Footage shows what its record says it shows. A reel often holds several stories: record the timestamp range that is about this event and stay inside it.
- **No stand-ins.** Footage of another event is never presented as this one. If nothing authentic exists, use illustrative b-roll and label it.
- **Four kinds, visibly different.** Every picture and clip in a factual video has a class: `archive` (recorded at the event), `reporting` (news coverage of it), `document`, `illustrative` (stands for the idea), `reconstruction` (made for this video). Illustrative and reconstructed pictures carry a `MediaLabel` on screen; QA warns when one does not.
- **Dates on screen** are the publication or recording date in the evidence file.

## The evidence file and manifest

`research/evidence.json`, one entry per item: id, claim, kind, publisher, date, headline or title (exact), url, quote (exact), timestamp, asset file, media class, licence, attribution, whether it is a primary source, whether and how it was confirmed, date accessed. `news manifest` and `export` write it out as `evidence_manifest.csv` with the claim text beside each row, plus every classified asset.

## What QA enforces (`news`, `sources`)

Fails: a news or document graphic with no evidence id; wording that is not the recorded headline or title; an unconfirmed headline shown word for word; a publisher or date that differs from the evidence; a quotation or passage that is not in the recorded quotation; a page scan that is not the licensed asset; figures with no claim. Warns: an illustrative or reconstructed picture with no label; an unclassified picture in a video that uses evidence; a significant claim resting on one publisher.

## Sources: status on 2026-12-28

Run `$D news sources` for the live list. Tested and working without a key: Google News search feed, PIB feed, the seven publisher feeds, Internet Archive including Prelinger, Universal Newsreels and US government film, Wikimedia, NASA. GDELT answered once and then refused repeated requests for minutes at a time (it allows one request every five seconds): treat it as a second index, not the main one. Need a free key (not yet tested here): Guardian, NewsAPI, Trove; Europeana works for images. By hand in the browser: Library of Congress and Chronicling America (bot check, never bypassed), US National Archives catalogue, Google News Archive, Reuters, AP Archive, British Pathé (these three licence their footage for a fee). Paid and only with the user's say-so: British Newspaper Archive.

## Limits

- The feeds carry only recent items; older coverage comes through Google News, GDELT (2017 onwards) or web search.
- GDELT's date is when it first saw a page, not always the publication date: take the date from the page.
- Confirmation reads HTML titles and PDFs (PDF reading needs macOS). Pages that refuse automated readers need a look in the browser and `--manual`.
- The tool cannot judge whether a summary is fair to its source, or whether footage truly shows the event: that is your reading of the source, every time.
