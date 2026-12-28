# Architecture

## Principle

Two parts with a hard boundary between them.

- **The agent (Claude, following `skill/SKILL.md`)** makes every creative and editorial decision: what the video is about, what to cut, what to show, what is true, what it should feel like.
- **The toolchain (`director` CLI + render engine)** does everything that must be exact and repeatable: timing, assembly, mixing, rendering, measuring.

They meet at one file. The agent writes a **storyboard** in terms of meaning (word ranges, "when this word is spoken", "this segment"). The toolchain resolves it into a **frame-exact plan** that every downstream stage reads.

```
footage ─► ingest ─► transcribe ─► analyse ─► transcript.md ─┐
                         faces ─► faces.json                 │   agent reads
reference ─► reference analysis ─► style brief ──────────────┤
web / APIs ─► research ─► claims.json ───────────────────────┤
providers ─► assets ─► ledger.json ──────────────────────────┤
creative profile ────────────────────────────────────────────┘
                                                             ▼
                                              storyboard.json   (agent writes)
                                                             ▼ resolve
                                              resolved.json     (frame-exact contract)
                 ┌───────────────┬───────────────┬───────────┴───┬──────────────┐
                 ▼               ▼               ▼               ▼              ▼
           audio mixer     Remotion engine    captions       exporters         QA
           (numpy+ffmpeg)  (or lite ffmpeg)   SRT/VTT/ASS    OTIO/EDL/XML   checks+sheets
                 └──── mux ──────┘                                              │
                         ▼                                                      ▼
                    renders/vN.mp4 ◄────────────── revise storyboard ◄──── report.md
                         ▼
                    deliverables/
```

## Why these choices

**Word-indexed editing.** The agent edits text, which it is good at, and the tool turns word ranges into frames. Pauses, fillers and cut padding are handled by rule, so the agent does not do arithmetic on timestamps.

**One resolved plan.** Audio, video, captions, timeline export and QA cannot drift apart, because none of them computes timing independently. Source in-points are quantised to output frames and audio is assembled sample-accurately from the same numbers.

**Audio outside the renderer.** Dialogue is cut in numpy, processed with ffmpeg filters, mixed with ducking, and mastered with two-pass loudness normalisation. The renderer produces silent video and the two are muxed. This gives exact loudness, stems for free, and the same audio for either render engine.

**React for graphics (Remotion).** Motion graphics are code, so the agent can write a new animated component for a specific video instead of choosing from a fixed set. Fonts are bundled; media is symlinked into the bundle, never copied.

**A second, dependency-light renderer.** `--engine lite` uses only ffmpeg. It proves the plan is engine-independent and keeps basic delivery possible when Remotion is unavailable or its licence does not fit.

**Ledgers as gates.** Facts (`research/claims.json`) and media rights (`assets/ledger.json`) are files that QA and export read. A fact graphic without verified evidence, or a clip without a cleared licence, fails the render rather than relying on the agent remembering the rule.

**QA as a loop.** The system inspects its own output: measurements on the file and stems, re-transcription of the final mix, and contact sheets the agent must look at. Defects found by hand are turned into checks.

**Persistent memory.** `profile/creative_profile.json` holds stated preferences and approved decisions; `feedback.jsonl` is the history. The agent reads it at the start of every job.

## Provider layers

Each of these has a selection order reported by `director doctor`, so no single dependency is essential:

| layer | primary | alternatives |
|-------|---------|--------------|
| transcription | mlx-whisper (Apple Silicon) | whisper.cpp with any GGML model, ffmpeg whisper filter |
| compositing | Remotion | lite ffmpeg renderer; HyperFrames evaluated as a future option |
| face tracking | OpenCV YuNet | fixed framing |
| person matte | Apple Vision | any matting model that writes a matte video |
| denoise | afftdn | arnndn with a model file |
| music | generative bed | ccMixter (CC BY), user-supplied licensed tracks, AI generation |
| icons, vector animation | Lucide, lottie-web (light build, cannot run code), Google animated emoji | LottieFiles downloads via `assets add` |
| stock media | NASA, Wikimedia, Internet Archive, Openverse | Pexels, Pixabay, Freesound with free keys |
| research | agent web search | OpenAlex, Crossref, World Bank, Wikipedia (leads) |

## Data formats

- `work/<K>.words.json`: `{words: [{i, w, s, e, p, w_asr?}], silences: [[s, e]]}`
- `work/analysis.json`, `work/transcript.md`: sentence table and flags
- `work/faces.json`: per source, `[[t, cx, cy, h], …]` normalised
- `plan/storyboard.json`: see `skill/references/plan-schema.md`
- `plan/resolved.json`: `meta`, `spine[]` (frame-exact segments with source in-frame, speed, framing, focus track, transition), `wordmap[]` (every kept word with its output time), `layers[]`, `captions.pages[]`, `audio`, `grade`, `theme`
- `research/claims.json`, `assets/ledger.json`: the two ledgers
- `qa/<render>/report.json`: machine-readable verdict and checks

## Tests

- `tests/footage/sync_pattern.mp4` + `examples/selftest/synctest.storyboard.json`: flash-and-beep A/V sync, horizontal format, speed change, transitions, every component.
- `tests/footage/hindi_tts.mp4` + `examples/selftest/hinditest.storyboard.json`: Hindi transcription and Devanagari rendering.
- `tests/footage/crippen_sts1.mp4` + `examples/crippen`: the full production.
- `tests/footage/nasa_black_hole.mp4` (+ `.srt`): transcription accuracy against reference subtitles; reference-analysis input.
