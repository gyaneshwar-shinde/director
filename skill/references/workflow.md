# Workflow in depth

`$D` is `DIRECTOR_HOME/bin/director`. A project lives in `DIRECTOR_HOME/projects/<slug>/`:

```
raw/        symlinks to the user's footage (never modified)
work/       mezzanine video, wavs, words.json, analysis.json, transcript.md, faces.json, mix/
research/   claims.json (the facts ledger), notes
assets/     broll/, images/, music/, sfx/, ledger.json (the licence ledger)
custom/     per-project React components
plan/       storyboard.json (you write), resolved.json (the tool writes)
renders/    vN[_draft].mp4, each with the plan that produced it
qa/         <render>/report.md, sheet_NN.jpg, layers.jpg, cuts.jpg; stills/
deliverables/
```

## 1. Intake

1. `$D doctor`. Note anything missing that this job needs.
   **Style.** Unless the request already settles it, ask which named style the user wants before editing: see "Ask for the style first" in `SKILL.md`.
2. `$D profile show`. Stated preferences (fonts, colours, caption style, dos and don'ts) override your defaults. Empty sections mean no preference: decide from the brief, do not invent a house style.
3. Infer platform and length from the request ("reel" → reels 9:16, 30 to 60 s; "YouTube video" → youtube 16:9). `registry/platforms.json` lists every preset with size, fps, safe zones, loudness target and upload limits.
4. `$D init <slug> --footage a.mp4 b.mp4 --platform reels --duration 45 --language en|hi --title "..." --brief "..."`. Several files become sources A, B, C.
5. `$D ingest <slug>` runs inside `understand`; it normalises to constant-frame-rate SDR H.264, removes black bars, extracts audio.

## 2. Understand

`$D understand <slug> [--language hi] [--prompt "names and jargon to expect"]` transcribes with word timestamps, analyses the speech and tracks the face.

Read `work/transcript.md` end to end before planning anything. It gives every sentence with its word range, duration and pace, marks fillers, removable pauses, repeats and likely retakes, and ends with picture notes (exposure, contrast, saturation).

Correct the transcript. ASR gets names, acronyms, numbers and Hindi words wrong (measured: about 3% word errors on clear English, about 15% on Hindi). Write a map and apply it:

```bash
echo '{"57": "STS-1", "58": ""}' > /tmp/fix.json     # index → corrected text; "" hides a word from captions
$D retext <slug> --map /tmp/fix.json
```

Hinglish: transcribe with `--language hi` for Devanagari output or `--language en` for Roman; for Roman-script Hinglish captions from Hindi speech, correct to the spelling the creator's audience uses. The dedicated Hinglish model is not installed by default (see `extending.md`).

Decide now, from the picture notes and source resolution: grade direction, and whether the speaker fills the frame or sits in a card (source shorter than about 1080 px on the output's long axis → card).

## 3. Reference

Only when the user supplies a link, file or written style. See `reference-analysis.md`. Output: concrete plan values (pause threshold, shot length, caption style, palette, grade, music tempo, transition vocabulary).

## 4. Research

List every factual claim the speaker makes and every fact you intend to put on screen. For each one find a primary or high-quality source, read it, and record the verbatim sentence or data row. See `research-and-facts.md` for the ledger format and the evidence standard. `$D research check <slug>` must pass before a graphic may cite a claim.

Research also feeds the edit: it tells you which line deserves a graphic, which date anchors a title, and which claim must be cut.

## 5. Story

Write the `aroll` spine first, with no layers.

1. Pick the hook: the most surprising, specific, emotional or consequential line. Put it first.
2. Order the remaining ideas for retention: hook → stakes or context (short) → payoff → broader meaning → close. Reordering is allowed when each piece remains true and natural in its new place.
3. Cut: retakes, throat-clearing, repeated points, tangents, anything that does not serve the one idea of this video.
4. Use word ranges (`"words": [a, b]`). Pauses longer than `edit.max_pause` and filler words inside a range are removed automatically; `drop`/`keep` lists handle individual words; `keep_pauses: true` protects a deliberate beat.
5. `$D resolve <slug>` prints the timeline with the text of each segment and the total. Read it aloud in your head: does every join make sense? Is the total within 5% of the target?

Cuts are placed automatically at the quietest point between words (ASR boundaries are only accurate to about 50 ms). Start a segment on the first word after a breath when you can; a segment that starts mid-phrase sounds clipped however well it is cut.

## 6. Assets

Pictures: follow `image-sourcing.md` (a standing user rule). Search several libraries chosen for the subject with `$D assets search <slug> --q "…" --kind image [--topic history|art|space|science|medicine|nature|general] --sheet`, view the sheet, fetch, and keep the manifest.

For each idea that the picture should support, search, look, then fetch:

```bash
$D assets search <slug> --q "space shuttle launch" --kind video --sheet      # also writes a thumbnail sheet and prints its path
$D assets fetch <slug> --id nasa:KSC-2021… [--max-height 1080]
$D sheet projects/<slug>/assets/broll/x.mp4 --start 28 --end 40 --every 0.3   # exact frames with timecodes
```

Always sheet a clip before using it and choose `startFrom` so the used range is one continuous shot (QA checks this and will flag a shot change or black inside a clip). If the shot is shorter than the gap, use `playbackRate` below 1 or shorten the layer.

Nothing suitable and licensable? Generate it: a custom animated component, a chart, a map, recorded music and effects from the audio library (`$D library auto`, see `sound.md`; `$D music` only if nothing can be fetched), procedural effects (`$D sfx whoosh out.wav`). Register generated files with `$D assets add <slug> --file … --licence ORIGINAL`.

## 7. Design

**Decide before decorating** (`effects.md`): read the script, footage, emotional arc, audience, platform and length; set `meta.profile`; pick one look, one family of transition and the few effects the turning points need, each with its `why`. `$D effects kit <profile>` gives a shortlist and the limits. If the brief asks for something current, read `trends.md` and `$D trends list` first.

Add layers, captions, audio and grade. Then preview stills, not video:

```bash
$D frames <slug> --at 1.5 9.8 14.6 30.2 --scale 0.5      # qa/stills/frame_NNNNNN.jpg
```

Look at every graphic at its fully-revealed frame and every distinct layout. Check: text inside safe zones, nothing over the face, captions not colliding with graphics, contrast, spelling, consistent type and colour. Fix and re-run until the stills are right. This is far cheaper than discovering layout problems in a render.

## 8. Render and QA

Run `$D effects check <slug>` before the first render: it catches strobing, pile-ups, clashing styles, clutter and effects with no stated reason while they are still cheap to fix. `qa` repeats it and also measures strobing in the finished file.

```bash
$D render <slug> --draft        # half resolution, a few seconds per 10 s of video
$D qa <slug>                    # report.md + contact sheets
```

Open `qa/<render>/report.md`, then view `sheet_*.jpg` (a frame every 1.5 s), `layers.jpg` (each layer mid-life) and `cuts.jpg` (the frame after each cut). See `qa-rubric.md`. Fix every FAIL and every WARN you cannot justify, re-resolve, re-render the draft, re-run QA. Then render full resolution (`$D render <slug>`) and run QA once more on the final file. Expect two to four rounds; the first render is never the deliverable.

`--range 10-20` renders only that span when iterating on one section. `--engine lite` is the ffmpeg-only fallback (cuts, reframing, burned-in captions, mixed audio; no layers).

## 9. Deliver

```bash
$D cover <slug>        # thumbnail / reel cover from plan.cover
$D export <slug>       # deliverables/
```

`deliverables/` contains the mp4, `.srt` `.vtt` `.ass` subtitles, `timeline/` (OTIO, EDL, FCPXML, FCP7 XML for Premiere, Resolve, Final Cut), `audio/` stems (dialogue, music, sfx, final), `cover.jpg`, `citations.md`, `claims.json`, `credits.txt`, `licence_ledger.json`, `post.txt` (title, description, hashtags, credits), `qa_report.md`, the storyboard and any custom components, and `manifest.json`.

Final report to the user: what the video is and why it is built that way, the QA result, sources used, anything they must do (credits to paste, licences to keep), and what you could not do. Link the mp4.

Then record what you learned about their taste:

```bash
$D profile set captions.font Montserrat
$D profile learn captions "prefers 3-word pages, yellow highlight" --verdict liked --project <slug> --area captions
```

Only record what the user actually said or approved. Label your own inferences as inferences.

## Revisions and re-cuts

- User feedback → edit the storyboard, never start over. Record corrections with `profile learn --verdict correction`.
- Another platform: copy the storyboard, change `meta.platform`, re-check framing (`rect`, `targetY`), caption size and position, and every layer `pos`; re-run frames → render → QA. Horizontal needs larger type relative to the frame than the vertical defaults give.
- Another length: re-do phase 5. A 15 s cut is a different story (hook plus one payoff), not the 60 s cut sped up.
- Long form (more than 3 min): work chapter by chapter with `--range`, keep one storyboard, relax the visual-change rule to every 10 to 20 s, and add a ProgressBar or chapter Titles.

## Multiple sources

Sources are A, B, C in the order given to `init`. Each a-roll entry takes `"src": "B"`. Word anchors take `"src"` too. For a two-camera recording, cut between sources on sentence boundaries; for separate takes, pick the best take of each line using the retake flags in the transcript.

## News and archive research (phase 4, factual videos)

After the claims are written: `$D news queries`, `news search`, record what you will show with `news add`, `news confirm` each headline against its publisher, `news verify` for claims resting on one source, classify every picture and clip (`news classify`). Before render: `$D news check`. Details: `news-and-archive.md`.
