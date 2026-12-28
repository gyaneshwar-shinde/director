# Storyboard schema

File: `projects/<slug>/plan/storyboard.json`. `$D resolve <slug>` validates it and writes the frame-exact `plan/resolved.json` that the renderer, mixer, captions, exporters and QA all share. Errors stop the resolve; warnings are printed. A working example: `examples/crippen/storyboard.json`.

## meta

| key | meaning |
|-----|---------|
| `title` | working title |
| `platform` | preset from `registry/platforms.json`: `reels`, `shorts`, `tiktok`, `youtube`, `youtube4k`, `linkedin`, `square`, `ad_vertical`, `ad_horizontal` |
| `target_duration` | seconds; QA compares the result against it |
| `width`, `height`, `fps` | override the preset (rarely needed) |
| `background` | colour behind everything (default theme bg) |
| `profile` | the kind of video, which sets the restraint limits `effects check` applies: `documentary`, `investigative`, `explainer` (default), `fast-cut`, `trailer`, `calm`, `collage` |
| `loop` | seconds (0.3 to 0.6): the ending dissolves into the first frame so the video restarts without a seam. Picture only |

## theme

`fontHeading`, `fontBody`, `fontMono` (Inter, Montserrat, Poppins, Anton, Bebas Neue, Playfair Display, JetBrains Mono, Noto Sans Devanagari; Poppins also covers Devanagari), `headingWeight`, `headingCase`, `headingTracking`, `accent`, `accent2`, `fg`, `bg`, `surface`, `muted`, `radius`. Every built-in component reads these, so one theme change restyles the whole video.

## edit

| key | default | meaning |
|-----|---------|---------|
| `max_pause` | 0.32 | silences longer than this inside a word range are cut |
| `pad_in`, `pad_out` | 0.05, 0.09 | handles kept before the first and after the last word of each run |
| `snap_cuts` | true | move each cut to the quietest point between the two words |
| `min_seg` | 0.3 | shorter runs are merged into a neighbour |
| `drop_fillers` | true | remove hard fillers (um, uh, मतलब-style tics flagged in the transcript) |
| `jumpcut_zoom` | 0 | e.g. 0.06 alternates a 6% punch-in on every other sub-cut to hide jump cuts |
| `audio_fade` | 0.012 | micro-fade at each audio cut |
| `drop_words` | {} | `{"A": [12, 13]}` words to remove everywhere |

## framing (global default; any a-roll entry can override keys)

| key | meaning |
|-----|---------|
| `mode` | `face` (cover the frame, follow the tracked face), `fill` (cover, fixed `x`,`y` focus), `fit` (whole picture visible over a blurred fill) |
| `zoom`, `zoomTo` | scale at segment start and end (a slow push is `1.0 → 1.06`) |
| `targetX`, `targetY` | where the face sits in the frame or card, 0..1 |
| `rect` | `{x, y, w, h}` in 0..1 of the output: show the speaker in a card instead of full frame |
| `backdrop` | with `rect`: `"blur"` fills behind the card with a blurred, darkened copy |
| `radius`, `shadow`, `border` | card styling |

## aroll (the spine, in output order)

Each entry is one of:

```jsonc
{"id": "hook", "src": "A", "words": [92, 108]}     // word range (inclusive), pauses and fillers removed
{"id": "raw",  "src": "A", "in": 12.5, "out": 18.0} // raw source seconds, nothing removed
{"id": "end",  "gap": 2.0, "bg": "#000"}            // no a-roll for N seconds
```

Optional keys: `speed` (audio is time-stretched at constant pitch), `framing` (overrides), `drop` / `keep` (word indexes), `keep_pauses`, `lead` / `tail` (extra seconds before the first or after the last word), `transition` `{type, dur}` applied at the entry's start, `grade` (override), `note`.

Transitions: omit for a hard cut (the default and usually the right choice). `flash`, `dip`, `zoom`, `whip`, `whip-up`, `push`, `slide`, `fade`, `blur`, `glitch`, `punch`.

Two entries with contiguous word ranges and different `zoom` make a punch-in on continuous audio.

## Anchors

Any `at` / `until` accepts:

- `12.4`: output seconds. Negative counts from the end. `"end"` is the end.
- `{"word": 133, "src": "A", "edge": "start"|"end", "offset": -0.15}`: when that word is spoken in the output.
- `{"seg": "hook", "edge": "start"|"end", "offset": 0.2}`: a spine entry.
- `{"src": "A", "time": 57.2}`: a source time, mapped to the output.

Prefer word and segment anchors. They survive re-edits; seconds do not. Anchoring to a word that was cut is an error.

## layers

```jsonc
{"id": "s1", "type": "Stat", "at": <anchor>, "dur": 2.5 | "until": <anchor>,
 "track": 10, "props": {...}, "claims": ["c3"], "covers": false,
 "enter": {"type": "fade", "dur": 0.25}, "exit": {...},
 "behindSubject": false}
```

- `track`: z-order. Negative renders behind the a-roll (use with `gap` entries or a card layout). Default is list order.
- `covers`: the layer hides the speaker (full-frame b-roll, full-screen cards). Used by QA pacing and by `captions.hide_under_covers`.
- `claims`: ids from `research/claims.json` that this layer states. QA fails a fact graphic without a verified claim.
- `behindSubject`: draw between the footage and a cut-out of the speaker (needs `$D matte <slug>` first).
- `enter` / `exit` types: `fade` (default), `slide-up`, `slide-down`, `slide-left`, `slide-right`, `scale`, `zoom`, `blur`, `wipe`, `wipe-up`, `none`.
- `props.pos`: most components take `pos` as a named region (`center`, `full`, `safe`, `top`, `upper`, `lower`, `bottom`, `lower-third`, `top-half`, `bottom-half`) or `{x, y, w, h}` in 0..1.

Props for every component: `components.md`.

A layer that shows news, a document or a citation must carry `"evidence": ["e1", …]` (ids from `research/evidence.json`, see `news-and-archive.md`). A layer may carry `"why"` (the reason it is there). Heavy transitions such as `PaperWipe` are expected to.

## captions

```jsonc
"captions": {
  "enabled": true,
  "style": {"mode": "page|word|build", "font": "Montserrat", "weight": 800, "size": 70, "color": "#fff", "highlight": "#FFC53D",
            "stroke": {"color": "#000", "width": 9}, "shadow": "...", "bg": null, "activeBg": null, "activeScale": 1.0,
            "emphColor": null, "emphScale": 1.0, "italicEmph": false, "dimUpcoming": false, "animation": "pop",
            "letterSpacing": 0, "lineHeight": 1.2, "maxWidth": 0.86, "rotate": 0, "uppercase": false, "punctuation": false,
            "maxWords": 4, "maxChars": 18, "lines": 2, "position": 0.72 | "bottom|lower|center|upper|top",
            "gapBreak": 0.45, "linger": 0.25, "minDur": 0.28, "sentenceBreak": true, "clauseBreak": true},
  "emphasis": [133, "never"],          // word indexes or literal words drawn in the highlight colour
  "auto_emphasis_numbers": true,
  "hide_during": ["layerId"],          // no captions while these layers are up (only if the layer carries the words)
  "hide_under_covers": false,
  "lines": [{"from": 0, "frames": 60, "text": "…"}]   // fully manual captions instead of word timing
}
```

`position` as a number is the vertical centre, 0..1. Keep the band inside the platform safe zone (QA checks). In a card layout, place captions in the space under the card.

## fx (timed whole-picture effects)

```jsonc
"fx": [{"type": "snapzoom|crashzoom|whip|rgbsplit|glitch|shake|frameskip", "at": <anchor>, "dur": 0.4,
        "intensity": 0.6, "easing": "expo", "direction": "left", "x": 0.5, "y": 0.45, "why": "what this tells the viewer"}]
```

Applies to the whole picture except captions. `whip` and `crashzoom` are centred on `at` (name the cut). `why` is required in practice: `resolve` warns without it. Details and limits: `effects.md`.

## audio

```jsonc
"audio": {
  "dialogue": {"denoise": "auto|off|light|strong", "eq": true, "compress": true, "deess": true},
  "music": [{"path": "assets/music/bed.wav", "at": 0, "offset": 0, "gain_db": -19, "fade_in": 0.8, "fade_out": 2.0, "loop": true, "duck": true, "duck_db": -10}],
  "sfx":   [{"path": "assets/sfx/whoosh.wav", "at": <anchor>, "gain_db": -12, "align": "start|peak|end", "reverse": false}],
  "silence": [{"at": <anchor>, "dur": 0.5, "fade": 0.06, "keep_sfx": false, "why": "..."}],     // music (and effects) drop out for a beat
  "mix":   {"lufs": -14, "true_peak": -1, "dialogue_lufs": -16, "music_gain_db": -19, "sfx_gain_db": -8, "duck_db": -10}
}
```

`align: "peak"` puts the loudest instant of the effect on the anchor (whooshes on cuts); `"end"` finishes the effect on the anchor (risers into a reveal). Music ducks under speech automatically with look-ahead. The master is normalised to the platform target.

## grade

`exposure` (stops), `contrast`, `saturation`, `temperature` (− cool, + warm), `tint`, `gamma`, `lift`, `fade`, `shadows`, `highlights`, `fx: {vignette, grain, halation, bloom, weave, chroma, scanlines, noise, dust, flicker, gate, selective{keep,amount}}`. `look` names a whole film look from `registry/effects.json` (`film-35mm`, `super-8`, `vhs`, `bleach-bypass`, `monochrome`, `vintage-archival`, `teal-orange`, `dark-investigative`, `future-tech`, `selective-red`) with `lookAmount` 0 to 1.5; `looks: [{look, at, until|dur, amount}]` applies one to a passage only. A look grades everything except captions; the plain keys grade the a-roll. Start from the picture notes in the transcript; move in small steps (exposure ±0.3, contrast 1.05 to 1.15, saturation 1.05 to 1.15) and check a still. B-roll layers take their own `props.grade` so mixed sources can be matched.

## cover

`title`, `kicker`, `highlight[]`, `src` + `time` (a frame from any project video) or `image`, `focus {x, y}`, `zoom`, `size`, `align` (`top|center|bottom`), `uppercase`, `width`, `height`. Choose the sharpest, most legible frame; a low-resolution webcam face makes a poor cover.

## post

`title`, `description`, `hashtags[]`. Written to `deliverables/post.txt` with the credits that must accompany the upload. Everything stated here follows the same no-fabrication rule as the video.
