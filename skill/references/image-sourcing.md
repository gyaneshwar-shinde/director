# Image sourcing: many libraries, one set of rules

A standing instruction from the user (28 December 2026) for every video, documentary, reel, motion-graphics and visual-storytelling job. It adds to `licensing.md`; it never loosens it. Pictures are never sourced from Wikimedia Commons alone.

## The twelve rules

1. **Choose the libraries from the job.** Read the script, subject, period and creative direction, then pick the libraries that fit (table below). The tool guesses a topic from the search words; override it with `--topic` when you know better.
2. **Search several libraries**, never one. A topic search already covers several; add `--providers a,b` searches for anything the topic missed.
3. **Use official routes.** Official search APIs, connectors the user has connected in the session, and the site's own download button. Never get around a bot check, a login wall or a paywall. A library that blocks automated clients is browsed by hand (see "Libraries without a search service").
4. **Take the largest size that suits video**: at least 1080 px on the short side for anything that fills the frame, larger when the camera will push in. `fetch` takes the original where the library serves it and warns when a file is smaller than 1080 px.
5. **Rank before choosing.** Results come back scored on title match, the library's own order, size, licence freedom and shape. The score cannot see authenticity or composition: open the contact sheet (`--sheet`) and choose with your own eyes.
6. **Verify rights before download**: commercial use, changes allowed, credit required. The tool reads the licence from each item's own record and refuses anything it cannot classify.
7. **Prefer public domain and CC0**, then free stock licences, then CC BY (credit required). CC BY-SA only if the user opts in.
8. **Reject** anything unlicensed, unverified, restricted (NC, ND, "in copyright", editorial-only for an advert) or watermarked. A watermarked preview is never an asset, even as a placeholder.
9. **Real history gets real pictures.** For a real historical event or person, use authentic photographs, documents, maps and artworks from the period. Never generate a fictional image of a real event. If no authentic picture exists, use a map, a document, type, or an illustration that is plainly an illustration.
10. **A failing library is not a stop.** The tool moves to the next library, retries a search with fewer words, falls back to the general libraries when a topic is thin, and keeps downloading the rest when one file fails. Say in the report which libraries were down.
11. **Keep the manifest.** Every asset is in `assets/ledger.json`; `$D assets manifest <slug>` writes `assets/manifest.csv` (source URL, creator, library, licence, size, credit needed, credit line), and `export` copies it to `deliverables/asset_manifest.csv`.
12. **Free by default.** A paid library (Storyblocks, Unsplash+, premium tiers) is used only when the user has said so for this job and has the subscription.

News photographs, newspaper pages and archive film follow `news-and-archive.md` as well: most news publishers' pictures are cite-only.

## Commands

```bash
$D assets providers                                  # which libraries are ready, which need a free key, and the topic table
$D assets search <slug> --q "bombay street 1913" --kind image --sheet            # topic guessed from the words (here: history)
$D assets search <slug> --q "market scene" --kind image --topic art --orientation portrait --sheet
$D assets search <slug> --q "tea seller" --kind image --providers wellcome,met   # named libraries only
$D assets fetch <slug> --id met:335875 wellcome:tkkkqnr5                         # downloads, checks the licence again, writes the ledger
$D assets manifest <slug>                                                        # assets/manifest.csv
```

Search words: name the subject and place ("tea seller india"), not a sentence. A year in the query picks the history libraries; the tool also retries without the year, because archives index subjects more often than dates.

## Which libraries for which subject

| `--topic` | Libraries searched, in order | Use for |
|-----------|------------------------------|---------|
| `general` | pexels, pixabay, unsplash, wikimedia, rawpixel, stocksnap, openverse | modern life, people at work, places, objects |
| `history` | wikimedia, flickrcommons, europeana, smithsonian, museums, wellcome, archive | period photographs, documents, old streets, portraits |
| `art` | met, cleveland, europeana, museums, wikimedia | paintings, prints, sculpture, manuscripts |
| `space` | nasa, wikimedia, openverse | astronomy, spaceflight, Earth from orbit |
| `science` | wellcome, nasa, smithsonian, wikimedia, openverse | instruments, diagrams, laboratories, inventions |
| `medicine` | wellcome, wikimedia, openverse | medicine and public health, past and present |
| `nature` | bhl, smithsonian, wikimedia, pexels, pixabay, unsplash | animals, plants, natural-history plates |

Libraries with no key are skipped and named in the output. If a topic gives fewer usable results than asked for, the general libraries are searched as well.

## Every approved platform and how it is reached

Status as of 28 December 2026 on the user's machine. "Tested" means a live search and a download were run and the file was looked at. Update this table when something changes; never raise a status without running it.

| Platform | Reached through | Key | Status |
|----------|-----------------|-----|--------|
| Wikimedia Commons | `wikimedia` | none | Tested. Original file first; if the server is busy, the largest ready-made size |
| Openverse | `openverse` | none for 10 searches a day; free credentials lift that | Tested. One anonymous search is spent per image search |
| Metropolitan Museum of Art | `met` | none | Tested (CC0) |
| Cleveland Museum of Art | `cleveland` | none | Tested (CC0) |
| Wellcome Collection | `wellcome` | none | Tested (public domain, CC0, CC BY only) |
| NASA Image Library | `nasa` | none | Tested |
| Internet Archive | `archive` | none | Search tested; licence is stated by the uploader, so read the item page |
| Europeana | `europeana`; also inside `museums` | free `EUROPEANA_API_KEY` | Tested with Europeana's public demo key; needs the user's own key for regular use |
| Smithsonian Open Access | `smithsonian` (through Openverse) | none | Built. The Openverse filter was checked by a direct call; the day's quota ran out before a result came back through the tool |
| NYPL Digital Collections | `nypl` (through Openverse, a small part of the collection) | none | Built, same note. The rest: by hand |
| Biodiversity Heritage Library | `bhl` (through Openverse) | none | Built, same note |
| Rawpixel (public-domain set) | `rawpixel` (through Openverse) | none | Filter checked by a direct call. Files there are often 1024 px: for a larger one, download from the item page by hand |
| StockSnap | `stocksnap` (through Openverse) | none | Filter checked by a direct call (CC0) |
| Unsplash | `unsplash` | free `UNSPLASH_ACCESS_KEY` | Built; checked against a sample reply only. Unsplash+ items are skipped |
| Pexels | `pexels` | free `PEXELS_API_KEY` | Built; never run (no key) |
| Pixabay | `pixabay` | free `PIXABAY_API_KEY` | Built; never run (no key) |
| Flickr Commons | `flickrcommons` | free `FLICKR_API_KEY` | Built; checked against a sample reply only |
| Library of Congress | `flickrcommons`, `wikimedia`; else by hand | | loc.gov turns automated clients away with a bot check, which is not bypassed |
| US National Archives | `wikimedia` (large NARA donation), `flickrcommons`; else by hand | | Its catalogue API needs a key issued on request: not built |
| British Library | `flickrcommons` (its million book images), `wikimedia` | | No direct search built |
| Art Institute of Chicago | by hand | | Its API turns automated clients away with a bot check |
| National Gallery of Art | `wikimedia` (open-access uploads); else by hand | | No search API |
| Getty Open Content | `wikimedia`; else by hand | | No simple search API |
| European Southern Observatory | `wikimedia`; else by hand | | Its feed has no working search. CC BY 4.0: credit exactly as the page states |
| NASA Earth Observatory | by hand | | No search API. Mostly public domain: read the credit line |
| CERN Document Server | by hand | | Licences differ per item: read each one |
| USGS Multimedia Gallery | by hand | | Mostly public domain; some items are third-party |
| NOAA Photo Library | `flickrcommons`; else by hand | | Mostly public domain |
| CDC Image Library (PHIL) | by hand | | Use only items whose record says copyright restrictions: none |
| Burst by Shopify, Kaboompics, Gratisography, Life of Pix | by hand | | No search API. Each has its own free licence: read it on the day |
| Storyblocks | by hand, **paid** | the user's subscription | Only when the user authorises it for the job. Never a watermarked preview |

Free keys go in `DIRECTOR_HOME/.env`, one per line: `PEXELS_API_KEY=`, `PIXABAY_API_KEY=`, `UNSPLASH_ACCESS_KEY=`, `EUROPEANA_API_KEY=`, `FLICKR_API_KEY=`, `OPENVERSE_CLIENT_ID=` and `OPENVERSE_CLIENT_SECRET=`. Creating a key means creating an account: that is the user's step, never done for them without asking. When a job would clearly be better with a missing key, say which one and why.

## Libraries without a search service ("by hand")

1. Open the library in the browser and search there. Work from the item's own page, never from an image search engine.
2. Read the rights line on that page and the site's licence page. Continue only if it allows commercial use and changes.
3. Ask the user before downloading (file name, site, size), or ask them to download it. Take the largest size offered. If the site wants a login or payment, stop and tell the user.
4. Register it, which puts it in the ledger and the manifest:

```bash
$D assets add <slug> --file path.jpg --licence PD --source "<item page URL>" --author "<creator or institution>" --title "…"
$D assets add <slug> --file path.jpg --licence STOCK --licence-name "Burst licence" --licence-url "<licence page>" --source "<item page URL>" --author "…"
$D assets add <slug> --file path.jpg --licence OWNED --source "Storyblocks subscription, <item URL>"      # paid: only with the user's go-ahead
```

`STOCK` means "this site's own free licence, read on the day": it needs the licence name and the page the file came from.

## Choosing among results

- Period first: a photograph from the time beats a later re-creation, and a re-creation is never presented as the real thing.
- Then the picture itself: one clear subject, room for text, light that survives a grade, a face that is not cut by the frame edge.
- Then size and licence. Between two equal pictures, take the public-domain one.
- Check the item page when a note says REVIEW, Restrictions, or that the licence is stated by the uploader.
- A real, recognisable person: the licence covers the photograph, not their endorsement. Do not place a stranger's face beside a claim about their money, health or beliefs.
- Credits: `credits.txt` lists what must be credited. Museums and observatories often ask for an exact credit line; use it as written.
