# Reference analysis

The user may give a link (Reel, Short, YouTube, TikTok), a video file, or a written description of a style. The goal is to learn the **technique** well enough to apply a comparable treatment to different footage. Never reuse the reference's footage, music, on-screen text, logo or a distinctive sequence shot-for-shot, and never keep the downloaded file as an asset.

## From a link or file

```bash
$D reference "<url or path>" --project <slug> [--name ref1] [--max-seconds 90] [--no-transcribe]
```

Outputs in `projects/<slug>/reference/<name>/` (or `cache/reference/<name>/`): `report.json`, `style_brief.md`, and sheets: `sheet_hook_first3s.jpg` (dense frames of the opening), `sheet_shots_NN.jpg` (first frame of each shot), `sheet_transitions.jpg` (frames around each shot change).

Private, login-gated or region-blocked links will not download. Say so and ask for the file; do not try to get around access controls.

### Measured for you

- Format, frame rate, duration
- Rhythm: shot changes (hard cuts and dissolves), average and median shot length, cuts per minute, cuts in the first 3 s, a pacing curve across the video
- Colour: brightness, contrast, saturation, black and white points, dominant palette, look tags (warm, cool, saturated, muted, crushed, lifted)
- Audio: loudness, dynamic range, music tempo, how often cuts land on the beat
- Speech: rate, the opening line (when transcription is on)

### Judged by you, from the sheets

View every sheet and fill in the brief:

- **Hook:** what is on screen in the first second: a face, text, motion, a question?
- **Captions:** font character and weight, case, size relative to the frame, colours, stroke or box, position, words per page, how the active word is marked, entrance animation
- **Typography and layout:** title style, accent colour, grid, use of cards or full-bleed
- **B-roll:** how often it covers the speaker, typical insert length, full-frame or card or split
- **Framing:** shot size, headroom, punch-in size and frequency, camera movement
- **Transitions:** which categories (hard cut, whip, zoom, flash, dissolve, mask, paper), how often, and at what kind of moment (every cut, chapter changes, beat hits)
- **Composition:** where the subject sits, how much empty space, where text lives, how layers overlap
- **Motion curves:** how things move: snap in and settle, ease in and out, overshoot, constant drift; how long an entrance takes
- **Motion graphics:** kinds used, density, motion character (snappy or smooth, overshoot or linear)
- **Sound placement:** what gets a sound (cuts, graphics, text) and what does not, where the music drops out, whether sound leads or follows the picture
- **Sound:** music genre and energy, effects on cuts and graphics (you can measure tempo and loudness but cannot hear timbre; say so if it matters)

### Translate into the plan

Map what you saw to this skill's own effects (`effects.md`, `$D effects list`): the reference tells you the *category* and the *frequency* ("a whip about every 8 s, at changes of place"), and you build it from your own footage and licensed assets. The result is an original edit in the same manner, never a copy of the reference's shots, text, music or a distinctive sequence.

| observation | plan value |
|-------------|-----------|
| cuts per minute, shot length | number and length of spine entries, `edit.max_pause`, how often to punch in or cover with b-roll |
| cuts in the first 3 s | how the hook is built |
| caption observations | `captions.style` (font, weight, size, maxWords, position, highlight, stroke, uppercase) |
| palette, type | `theme` (accent colours, fonts) |
| look tags, levels | `grade` (contrast, saturation, temperature, fade) |
| tempo, cuts on beat | `$D music --bpm`, align cuts and graphics to `$D beats` |
| transition vocabulary | `transition` types on entries, `Flash` / `LightLeak` layers |

Then build with the user's own content: their words, new graphics, separately licensed b-roll and music.

What counts as technique (free to learn from): pacing, caption style, colour treatment, layout conventions, kinds of transitions, structure. What is not: the reference's actual clips, music, voice, text, characters, branded graphic packages, or a recognisable signature sequence recreated beat for beat.

## From a written description

Turn adjectives into numbers and say which you chose:

- "fast, punchy" → cuts every 1.5 to 2.5 s, `max_pause` 0.25, hard cuts, slam-mode type, music 120 bpm or more
- "cinematic, calm" → 4 to 6 s shots, slow pushes, letterbox, muted palette, gentle fades, ambient bed
- "clean, minimal" → one font, one accent, lots of space, few effects, fade and rise animations
- "documentary" → archival b-roll, lower thirds, dated titles, source tags, restrained music
- "MrBeast-style", "Hormozi-style" and similar: treat as a description of pacing and caption energy; build an original design with those properties rather than cloning the look.

## Several references

Analyse each, then tell the user what you took from which (for example: pacing from A, caption style from B). Where they conflict, prefer the one closest to the target platform and audience.

## Remember it

When the user approves a style derived from a reference, save the resulting values (not the reference's content) with `$D profile set` so future videos start there.
