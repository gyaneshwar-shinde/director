# Capabilities: what has been tested

Last updated 2026-12-28. Machine: Apple M5, 16 GB RAM, macOS, Node 22, Python 3.13, ffmpeg-full 9.1, Remotion 4.0.551.

Status words mean exactly this:

- **Verified**: run on real input, and the result was measured or looked at.
- **Ran**: executed without error; the output was not inspected closely enough to vouch for quality.
- **Untested**: code exists, never exercised.
- **Not built**: no code.

Nobody has listened to any audio this system produced. Every audio claim below rests on measurement (loudness, stems, re-transcription, sync pattern), not on a human ear.

## End-to-end production

**Verified.** `examples/crippen`: a raw 2 min 23 s NASA interview (1280×720, 59.94 fps, pillarboxed webcam picture) became a 44.8 s 1080×1920 reel with a reordered hook, 7 spine segments, 5 licensed b-roll inserts, a lower third, two count-up stats, a dated title, a custom animated Earth to Moon to Mars diagram, word-highlight captions, a recorded music track chosen and cut automatically, 8 recorded sound effects, a grade, an end card and a cover. Four on-screen facts are backed by verbatim quotes from NASA and Astronomy magazine. Six renders; final QA verdict PASS. Full-resolution render time about 40 s.

Defects found and fixed along the way (by the automated checks, the sync test pattern, or viewing the sheets): wrong b-roll in-point (0.7 s of black), two b-roll clips crossing a shot change, captions hidden under a graphic, cuts landing 40 ms inside words, a 29 ms audio delay from filter latency, an over-enlarged speaker (2.7x), a broken cover frame.

## By capability

| area | status | evidence / limits |
|------|--------|-------------------|
| Ingest: CFR mezzanine, audio extraction, black-bar removal | Verified | 59.94 fps source, grey pillarbox bars detected and cropped to 960×720 |
| HDR to SDR tonemap, rotated phone footage, variable frame rate | Untested | code paths exist; no such footage was available |
| English transcription with word timestamps (mlx-whisper large-v3-turbo) | Verified | all spoken words matched NASA's own subtitle file on a 93 s clip; 26 s to process |
| Hindi transcription (Devanagari) | Verified, with errors | synthetic voice clip: 5 of 37 words wrong before correction. Real Hindi speech and code-switched Hinglish audio are untested |
| Roman-script Hinglish model (Oriserve fine-tune via whisper.cpp) | Not installed | identified in research; needs download and a test |
| Transcript correction (`retext`) | Verified | English and Hindi |
| Speech analysis: sentences, pauses, fillers, pace | Verified | 339 words, 20 sentences, 30 s of removable pause found |
| Retake / repeat detection | Ran | the test footage contained no clear retakes, so accuracy is unknown |
| Face tracking and vertical reframing | Verified | one speaker, 79% face coverage. Two or more speakers: untested |
| Storyboard resolve: word ranges, anchors, pause and filler removal | Verified | |
| Cut placement at the quietest point between words | Verified | moved two cuts that were inside words; QA cut check then passed |
| Remotion render, 1080×1920 @ 30 fps | Verified | |
| Remotion render, 1920×1080 | Verified at draft resolution | `examples/selftest`; charts needed a height fix, now applied |
| 4K, square, 4:5, 60 fps output | Untested | presets exist |
| Long form (over 3 min) | Untested | |
| Multiple sources / multicam | Untested | supported by the schema |
| Speaker-in-card layout with blurred backdrop | Verified | used in the final reel |
| Zoom moves, punch-ins on contiguous words | Verified | |
| Transitions: flash | Verified | |
| Transitions: whip, zoom, glitch | Ran | rendered in the self-test; not inspected frame by frame |
| Transitions: dip, whip-up, push, slide, fade, blur, punch | Untested | |
| Speed change with pitch-preserving audio | Verified | audio leads picture by about 15 ms in sped-up segments (below one frame) |
| Components: Title, KineticText, LowerThird, Stat, Video, Image, Particles, Backdrop, CTA, Quote, List, BarChart, LineChart, Timeline, Comparison, Diagram, Map, ProgressBar, Callout, SourceTag | Verified | each rendered and viewed at least once |
| Components: LightLeak, Letterbox | Ran | rendered; not clearly visible in the frames sampled |
| Component: Flash (as a layer) | Untested | |
| Effects registry (`registry/effects.json`, `director effects list/show/kit`) | Verified | 67 effects in five families plus 10 looks, each with purpose, when to avoid, parameters, clashes, fallback and an honest status |
| Documentary components: Parallax, PaperCutout, PaperWipe (torn paper), Print (halftone, photocopy, duotone), Newspaper, ArticleHighlight (text and scan), Board, Annotate, FreezeFrame, SplitScreen | Verified | each rendered and looked at in `docs/effects/documentary.jpg`; none has been used in a finished video yet |
| Depth planes for parallax (`director effects plate`: cut-out + painted-out background) | Verified | one photograph (a rover on open ground); needs macOS. Busy backgrounds will paint out less cleanly |
| Picture events: snap zoom, crash zoom, whip pan, RGB split, glitch, shake, frame skip | Verified | stills in `docs/effects/fast-cut.jpg`, and an 11.8 s draft video render of the whip, zoom and glitch passage |
| Mask transitions on layers: iris, diagonal, blinds, split | Verified | stills |
| Speed ramp on b-roll (`Video.ramp`) | Verified | the rendered frame matches the source frame the ramp maths predicts |
| Seamless loop (`meta.loop`) | Verified | last frame equals the first; picture only, sound does not loop |
| Film looks: film-35mm, super-8, vhs, bleach-bypass, monochrome, vintage-archival, teal-orange, dark-investigative, future-tech, selective colour | Verified | stills in `docs/effects/looks.jpg`; selective colour checked on a colour test card (keeps red, drops orange, skin and brown). Not compared against real film stock or tape |
| Passage looks (`grade.looks`, a look for part of the video) | Verified | used to render all ten looks in one preview |
| Type effects: Typewriter, Scramble, MaskReveal (plain and picture-filled), Headline | Verified | stills in `docs/effects/typography.jpg` |
| Effects restraint check (`director effects check`, also inside `qa`) | Verified | 8 planted faults caught (strobing, missing reason, clashing styles, clutter, small type, too many transitions); the four finished films pass |
| Measured strobing in the finished file (`qa` check `strobing`) | Verified | a 5 Hz test strobe fails, a single flash passes, the delivered UPI film passes |
| Deliberate silence in the mix (`audio.silence`) | Verified | music stem measured at silence inside the window, unchanged either side |
| Reversed effect as a downlifter (`sfx.reverse`) | Untested | one line of code; no downlifter recording was found on Mixkit |
| New sound kinds: ambience, paper, ui, projector, downlifter | Verified (lookup) | ambience, paper and ui find recordings already held; projector holds tape-reel sounds only; downlifter holds none |
| Preview tests for effects (`director effects preview`) | Verified | 60 stills in four sheets, rendered in about 30 s |
| Trend registry (`registry/trends.json`, `director trends list/add/stale`) | Verified | 19 dated entries from 7 of the 10 approved sources; refuses unapproved sources and wording that promises results |
| Trend sources: Motion Array, Behance, TikTok Creative Center trend pages | Not reached | they refuse automated readers or need sign-in; recorded as unreachable with the date |
| Choosing effects from a brief | Untested | the decision guide and profiles are written; no new video has been made with them yet |
| News source registry (`registry/news_sources.json`, `director news sources`) | Verified | 27 sources with route, reuse terms and status |
| News search: Google News, publisher feeds (The Hindu, Indian Express, Economic Times, Mint, Moneycontrol, TechCrunch, BBC), PIB | Verified | live searches returned dated results; feeds hold recent items only |
| News search: GDELT | Ran | returned articles once, then rate-limited repeated requests during testing |
| News search: Guardian, NewsAPI, Trove | Untested | written to their published interfaces; each needs a free key |
| Search queries from claims (`news queries`) | Verified | on the 7 UPI claims; a starting point that needs sharpening by hand |
| Authentic free film: Universal Newsreels, Prelinger, US government film (`assets search --providers newsreel,prelinger,usgov`) | Verified | one 1958 newsreel found, licence-checked, downloaded and classified |
| Evidence file, headline confirmation against the publisher's page (`news add/confirm`) | Verified | 3 web pages and 1 PDF confirmed; two wrong titles correctly refused. PDF reading needs macOS |
| Cross-verification (`news verify`) | Verified | on the UPI claims: flags one claim resting on a single secondary publisher |
| News graphics: HeadlineMontage, WordMatch, NewsCard (card, paper, band), DocumentReveal, Citation (tag, list), KeyFigures, MediaLabel | Verified | rendered with real, confirmed evidence and looked at (`docs/effects/news.jpg`); none used in a finished video yet |
| News integrity check (`news check`, also inside `qa`) | Verified | 16 planted faults caught: invented or reworded headline, wrong publisher or date, unconfirmed, missing evidence, unsupported quotation, unlabelled illustration |
| Evidence manifest (`news manifest`, also written by `export`) | Verified | one CSV written and read back |
| Licensed footage from BBC, Reuters, AP Archive, British Pathé; British Newspaper Archive | Not wired | paid; discovery and citation only unless the user authorises a licence |
| Library of Congress, Chronicling America, US National Archives catalogue | By hand | bot check or key; browsed in the browser, never bypassed |
| Television news excerpts | Not built | no free, reusable source was found; cited in a graphic instead |
| Named styles: Magazine, Cinema, Blockbuster | Verified | each used for a finished video |
| Named styles: Red Studio, Dark Stage, Beat Flash, Outline | Ran | rendered as sections of one finished video, never alone |
| Paper Collage without footage (photo cut-outs, charts, counters) | Ran | one finished 60 s video; `photo_cutout.swift` needs macOS and was run on 7 photos |
| Named style: Quiet Explainer | Ran | test stills only |
| Asking for the style before editing | Untested | written into the skill; no new footage has been through it yet |
| Film with no footage of its own (stock clips and text only) | Verified | one 60 s vertical film, QA passed |
| Person cut-out for styles (`skill/styles/cutout.py`) | Ran | one 3 s clip of one person; objects touching the body can come along |
| Custom per-project components | Verified | `examples/crippen/custom/MoonToMars.tsx` |
| True 3D (three.js / Blender) | Not built | 2D, SVG and CSS-perspective motion only |
| Captions: page mode with active-word highlight, emphasis, clause-aware breaks, safe zones | Verified | sync against re-transcribed audio: median 0 ms, 90% within 27 ms |
| Captions: `word` and `build` modes | Untested | |
| Devanagari captions and titles | Verified | conjuncts and matras shape correctly after a leading fix |
| Subtitle files: SRT, VTT, ASS | Ran | written; not loaded into a player |
| Dialogue chain: high-pass, denoise, EQ, compression, de-ess, limiter | Verified by measurement | re-transcription word error rate 2.0% on the final mix; never listened to |
| Filter latency compensation | Verified | flash-and-beep pattern: audio on the exact frame after the fix (was 29 ms late) |
| Music ducking and mix | Verified by measurement | speech 25 dB over music while talking |
| Loudness mastering | Verified | −14.0 LUFS, −1.0 dBTP on every render |
| Procedural sound effects (13 kinds) | Ran | 8 used in the reel; character not judged by ear |
| Recorded music: search and fetch from Mixkit, analysis, automatic choice (`library auto`) | Verified | 5 tracks fetched and analysed; all five cut to the test reel; ranking and reasons printed. Nobody has listened to the result |
| Beat-aligned music editing (lift on a chosen moment, bar-line splice into the real ending) | Verified by measurement | on 5 tracks: beat spacing across the splice within 12 ms of normal, level step under 1.5 dB, note match 0.88 to 0.98. Not judged by ear |
| Recorded sound effects (Mixkit), trimmed and level-matched | Verified | 22 effects held after discarding 3 poor matches; 7 used in the test reel |
| Pixabay / YouTube Audio Library via the inbox folder | Mechanism verified | `library scan` tested with a self-made file only; no real Pixabay or YouTube file has been through it. No automatic download exists for either |
| Mix for recorded tracks: loudness matching, speech-band ducking, fader riding | Verified by measurement | three balances. Default on the documentary reel: music 10.6 dB under speech, WER 2.0%. Trailer: 6.2 dB, WER 1.0%. `subtle` not rendered since the change |
| Cinematic trailer (title cards, camera shake, opening frame, music stops and drops) | Verified on one video | 48.9 s trailer from the same interview; QA passes apart from a softness warning for the enlarged webcam picture. Not judged by ear |
| Lucide icons: search by meaning, `Icon`, `IconRow`, `List` icons, name checking | Verified | rendered in 9:16 and 16:9 and viewed; a misspelled name is rejected with suggestions |
| Lottie playback, recolouring, looping, speed | Verified by measurement | a 60 fps test animation in a 30 fps video: position within 0.5 of 1000 units of the expected place at 10 moments |
| Lottie import (.json, .lottie), embedded code and outside links removed | Verified on a self-made file | an invalid file is refused. No real LottieFiles download has been through it |
| Google animated emoji: search, fetch, credit | Verified | 2 fetched and rendered; the required credit appears in the credits text |
| Music-free export for in-app trending audio | Ran | file produced and plays; not posted to any platform |
| Beat anchors and `snap: beat` | Verified in the planner | a b-roll cut-in moved 200 ms onto the beat (5 ms off), one left alone because the nearest beat was beyond the limit, a layer placed on beat 6. No full render has used them |
| Vocal detection on music | Ran | all 5 instrumental tracks correctly passed; no vocal track has been tested |
| Generative music beds (7 moods) | Fallback only | synthetic-sounding; QA warns when used |
| Beat detection | Verified | click tracks at 9 tempos: within 8 ms after calibration (tempo may read as half or double); 5 recorded tracks re-tracked after editing |
| Colour grade | Verified | highlight roll-off fixed after first test; no LUT support |
| Person matte (Apple Vision), text behind subject, background replacement | Verified | 16 s of the interview, viewed in stills; soft edges on low-resolution source; macOS only |
| Rotoscoping of arbitrary objects, object tracking | Not built | |
| Stabilisation (vid.stab) | Ran | on a static synthetic clip only; not validated on shaky footage |
| Asset search: NASA, Wikimedia, Openverse, ccMixter, Internet Archive | Verified | licence classification shown per result |
| Asset fetch with ledger entry | Verified for NASA, Wikimedia, the Met, Cleveland Museum, Wellcome, Europeana | one image each, looked at; Openverse and Internet Archive fetch: untested |
| Image search by topic across several libraries, ranked, with fallback when one fails | Verified | history and art topics; Wikimedia search down and Openverse over quota were both survived in the test |
| Image libraries: the Met, Cleveland Museum, Wellcome Collection | Verified | keyless |
| Europeana | Verified with Europeana's public demo key | needs the user's own free key |
| Smithsonian, NYPL, BHL, Rawpixel, StockSnap through Openverse | Ran | filter checked by a direct call; Openverse allows 10 anonymous searches a day and the quota ended the test |
| Unsplash, Flickr Commons | Untested | need free keys; parsing checked against sample replies only |
| Asset manifest (`assets manifest`, copied into deliverables) | Verified | 6 assets |
| Libraries with no search service (Library of Congress, Art Institute of Chicago, Getty, NGA, ESO, CERN, USGS, NOAA, CDC, Burst, Kaboompics, Gratisography, Life of Pix, Storyblocks) | Not built | by hand, then `assets add`; see `skill/references/image-sourcing.md` |
| Pexels, Pixabay, Freesound | Untested | need free API keys in `.env` |
| Licence gate in QA and export, credits file | Verified | 9 assets, all on record |
| Research lookups: OpenAlex, Crossref DOI, Wikipedia, World Bank | Verified | each returned correct data |
| Claims ledger, fact gate in QA, citations file | Verified | 4 claims; the "false claim still spoken" path is untested |
| Reference analysis from a file and from a YouTube URL | Verified | cuts, dissolves, pacing curve, palette, loudness, tempo, sheets |
| Reference analysis from Instagram or TikTok links | Untested | depends on yt-dlp and on the link being public |
| Automated QA (27 checks) and contact sheets | Verified | caught real defects in the test production: black b-roll, shot changes inside clips, cuts inside words, hidden captions, over-enlargement |
| Cover / thumbnail | Verified | |
| Timeline export: OTIO, EDL, FCPXML, FCP7 XML | Ran | written and read back with OpenTimelineIO; not opened in Premiere, Resolve or Final Cut |
| Audio stems, manifest, post text, deliverables folder | Verified | |
| Lite renderer (ffmpeg only) | Verified | cuts, reframing, burned-in highlighted captions, mixed audio; no layers or grade |
| Creative profile memory | Verified (mechanics) | learn and show work; no real preference history yet |
| `director setup` | Untested | dependencies were installed by hand during the build |
| Generative AI media (Higgsfield etc.) | Not wired | documented as an asset source; would spend account credits |

## Known limits

- The news engine finds and records evidence and blocks graphics that do not match it. It cannot judge whether a summary is fair or whether footage truly shows the event: that stays a reading of the source.
- Most news is cite-only. Expect original citation graphics far more often than real clips or page scans.

- The new documentary, fast-cut and type effects have been seen in preview renders only. Their first use in a real video should be watched closely.
- Freeze-frame on reframed speaker footage may sit slightly differently from the live shot.
- Motion blur exists only inside the whip and crash-zoom effects. Blender and OpenCV-based effects beyond the parallax background are not built.
- Per-minute effect and sound limits are judgement calls calibrated on this skill's own four finished films.

- Remotion requires a paid company licence for organisations with more than 3 people.
- Stock b-roll is limited to NASA, Wikimedia, Internet Archive and Openverse until Pexels and Pixabay keys are added.
- Hindi and Hinglish need a human or agent pass over the transcript before captions are trustworthy.
- The agent cannot hear. Music choice and effect levels are conservative and measured, and deserve a human listen before publishing.
- Disk: models, node modules and the Python environment take about 4 GB; each project adds mezzanine and renders.
