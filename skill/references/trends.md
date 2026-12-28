# Trend intelligence

**Standing rule (user instruction, 2026-12-28).** Keep a dated registry of current editing formats, read from approved sources. Use it to know what viewers are used to seeing; never use it to promise results.

## The registry

`registry/trends.json`, read with:

```bash
$D trends list [--q captions]        # newest first: source, kind of evidence, techniques, who it suits, link
$D trends stale [--days 120]         # entries old enough to re-read before relying on them
$D trends add --source CapCut --url https://... --techniques "speed ramps" "beat-synced cuts" \
              --categories travel dance --evidence-type "editorial opinion" --evidence "what the page says, restated" --notes "..."
```

Each entry holds: `source`, `url`, `observed` (the day it was read), `published` (the page's own date, if it gives one), `techniques`, `categories`, `evidence_type`, `evidence`, `notes`, and `maps_to` (ids in `registry/effects.json`).

## Approved sources

TikTok Creative Center, Instagram Reels, YouTube Shorts, CapCut, Adobe, Storyblocks, Motion Array, Mixkit, Behance, Vimeo. `trends add` refuses any other source.

Status on 2026-12-28: pages from Storyblocks, Adobe, CapCut, Instagram, YouTube, TikTok (business library documents) and Vimeo were read. **Motion Array and Behance refuse automated readers, and the TikTok Creative Center trend pages show their data only after sign-in**; those are listed under `unreachable` in the registry with the date tried. To add them, open the page in the browser with the user signed in, or ask the user for what they see. Never get round a sign-in wall or a bot check.

## Rules

1. Record what the page says. Never estimate, round or invent a figure. A number is copied exactly and labelled with where the page says it comes from.
2. Never write, in the registry or to the user, that a technique causes or guarantees views, reach or virality. `trends add` rejects such wording.
3. Say what kind of evidence it is: `platform statement` (a platform about its own product), `editorial opinion` (a forecast or advice), `usage count shown on page`, or `none`. Almost everything published about trends is opinion from a company with something to sell; treat it that way.
4. Date everything. Re-read an entry's source once it is about four months old.
5. A trend is a reason to *consider* an effect. The effect still has to pass the test in `references/effects.md`: it must do something for this story.
6. Do not copy a specific trending video. Formats and techniques are free to use; someone's footage, music, wording or distinctive sequence is not.

## Refreshing it

When the user asks for "what's working now", or before a video whose brief says to feel current:

1. `$D trends stale` and `$D trends list`.
2. Search the approved sources for pages dated within the last few months. Open each page; do not rely on a search result's summary.
3. `$D trends add` one entry per useful page. If a page will not load for an automated reader, record it under `unreachable` rather than guessing its contents.
4. Tell the user what was read, from where, and how strong the evidence is.

## What the registry said when last read (2026-12-28)

Counted across the seven sources read, as themes, not as measured performance:

- Captions and on-screen text appear in almost every source: automatic captions, a caption-led opening line, bilingual captions.
- Sound is treated as part of the edit: sound-led and texture-led clips, effects landing on the cut, voice-over arriving before the picture changes.
- Restraint: several pages argue for few, purposeful transitions and continuity cuts over preset transitions; one states the same three-flashes-a-second limit this skill enforces.
- Handmade looks: collage, stop motion, paper, scanned print, handwritten annotations.
- Speed ramps, beat-synced cuts, glitch and split screen are named mainly by the editing-app vendors themselves.
- Vimeo's curators say they do not select for trends at all, which is worth remembering.
