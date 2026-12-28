# Effects: choosing them, calling them, keeping them in check

**Standing rule (user instruction, 2026-12-28).** Work as a documentary filmmaker, editor, motion designer, colourist, sound designer and short-form strategist at once. Effects are chosen for a reason from `registry/effects.json`; they are never applied at random and never all used in one video. This file is how to decide. The registry is the list.

```bash
$D effects list [--family documentary|fast-cut|filter|typography|sound] [--status verified]
$D effects show <id-or-look>          # purpose, when to avoid, parameters, clashes, fallback
$D effects kit [profile]              # a shortlist for a kind of video, with its limits
$D effects check <slug>               # the restraint rules, on a resolved plan (also runs inside qa)
$D effects plate <slug> --file assets/images/photo.jpg    # cut-out + painted-out background for Parallax
$D effects preview fxpreview          # re-render every effect into docs/effects/*.jpg
```

Believe each effect's `status` in the registry: `verified` (built and seen working in `docs/effects/`), `existing` (in the skill before, used in finished videos), `technique` (an editing decision, not a component), `partial` (limited; read its fallback). Do not tell the user an effect is available unless its status says so.

## 1. Decide before you decorate

Read these, in this order, before touching the storyboard:

1. **Script and narration.** What is the one idea? Where are the turning points (the reveal, the number, the reversal, the close)? Effects belong at turning points.
2. **Footage.** Talking head, b-roll, stills, screen recordings, archive? Resolution and steadiness decide what it can take (no snap zooms on 720p, no glitch on a shaky hand-held shot).
3. **Emotional arc.** Mark each passage: calm, building, tense, release, warm. Motion intensity follows the arc; it does not stay at one level.
4. **Audience and platform.** A phone in a feed needs a hook in the first seconds and large type. A documentary viewer on a television needs room to look.
5. **Reference**, if given (`references/reference-analysis.md`): its measured rhythm sets shot length and cut frequency.
6. **Length.** Sixty seconds carries one look, one family of transition and three or four strong moments. Ten minutes can carry chapters, each with its own passage look.

Then write down, in the storyboard `meta`:

```jsonc
"meta": {"profile": "documentary"}     // documentary | investigative | explainer | fast-cut | trailer | calm | collage
```

A named style (`styles.md`) already fixes the look and the transition habit; its usual profile is: Paper Collage → `collage`, Beat Flash → `fast-cut`, Blockbuster → `trailer`, Quiet Explainer → `calm`, Cinema → `documentary`, the others → `explainer`.

`$D effects kit <profile>` prints that profile's shot length, motion level, transition habit, limits and a shortlist. The shortlist is where to look first, not a checklist.

| Decision | How to set it |
|---|---|
| Pacing | Shot length from the profile, tightened or loosened by the arc. Faster into a reveal, slower after it |
| Transition frequency | Most cuts are plain cuts. One family of designed transition, used at chapter changes |
| Visual hierarchy | One thing to look at per moment. If a graphic is up, the picture under it is calm |
| Typography | One heading face, one body face. Size by reading distance: nothing under 30 px on a 1080-wide frame |
| Colour | One look for the video (`grade.look`), or a passage look for a flashback or archive section (`grade.looks`) |
| Sound | Effects mark what moves or lands. Silence before the most important line |
| Motion intensity | Low, medium or high per passage, from the arc. High is earned by the passages around it being lower |

## 2. The test every effect must pass

Before adding an effect, finish this sentence: **"This is here so the viewer …"** (understands where this is, feels the jolt of the reveal, reads the exact sentence, knows time has passed). If the sentence will not finish, leave the effect out.

Timed picture effects and heavy transitions carry that sentence in the plan as `"why"`. `resolve` warns when it is missing and `effects check` lists them.

## 3. Calling effects

### Looks (colour and film character)

```jsonc
"grade": {"look": "film-35mm", "lookAmount": 0.8},                 // whole video; amount 0..1.5
"grade": {"looks": [{"look": "super-8", "at": {"seg": "memory"}, "until": {"seg": "memory", "edge": "end"}, "amount": 1}]}   // one passage only
```

Looks: `film-35mm`, `super-8`, `vhs`, `bleach-bypass`, `monochrome`, `vintage-archival`, `teal-orange`, `dark-investigative`, `future-tech`, `selective-red`. A look grades everything except captions. Single ingredients can be set or overridden in `grade.fx`: `grain, vignette, halation, bloom, weave, chroma, scanlines, noise, dust, flicker, gate` (each 0..1) and `selective: {keep: red|green|blue|yellow|orange|teal, amount}`. Footage-only correction stays in `grade` and per-layer `grade` as before.

### Timed picture effects

```jsonc
"fx": [
  {"type": "snapzoom",  "at": {"word": 41}, "dur": 0.6, "intensity": 0.6, "x": 0.5, "y": 0.4, "easing": "expo", "why": "the number is the point of the sentence"},
  {"type": "whip",      "at": {"seg": "part2"}, "dur": 0.4, "direction": "left", "why": "we jump from Delhi to Mumbai"},
  {"type": "crashzoom", "at": {"seg": "reveal"}, "why": "..."},     // whip and crashzoom are centred on `at`: name the cut itself
  {"type": "rgbsplit",  "at": {"beat": 32}, "why": "..."},
  {"type": "glitch",    "at": 12.4, "dur": 0.3, "why": "the system fails here"},
  {"type": "shake",     "at": {"seg": "hit"}, "intensity": 0.7, "why": "..."},
  {"type": "frameskip", "at": 20, "dur": 0.8, "why": "..."}
]
```

They act on the whole picture (a-roll, b-roll and graphics; not captions). `intensity` 0..1, `easing` linear|cubic|expo|back|in|inout.

### Components (layer types)

Parallax, PaperCutout, PaperWipe, Print, Newspaper, ArticleHighlight, Board, Annotate, FreezeFrame, SplitScreen, Typewriter, Scramble, MaskReveal, Headline: props in `references/components.md` and `registry/components.json`. Layer `enter` / `exit` also take the mask shapes `iris`, `diagonal`, `split`, `blinds`, `wipe-left`, `wipe-down`. `Video` takes `ramp` for a speed ramp. `meta.loop` makes the ending dissolve into the first frame.

### Sound

Kinds for `$D library sfx --kind`: whoosh, impact, sub_drop, riser, swell, downlifter, ambience, camera, paper, ui, click, pop, ding, projector, typing, glitch, shimmer, tick, cash. Deliberate silence:

```jsonc
"audio": {"silence": [{"at": {"seg": "reveal", "offset": -0.5}, "dur": 0.5, "fade": 0.06, "keep_sfx": false, "why": "let the number land"}],
          "sfx": [{"path": "assets/sfx/riser.wav", "at": {"seg": "calm"}, "reverse": true}]}      // a riser played backwards is a downlifter
```

## 4. Purpose table (short form; the registry has every entry)

| When the story needs… | Reach for | Not |
|---|---|---|
| A still photograph to feel alive | Ken Burns; Parallax when there is a clear subject | Moving toward nothing |
| Proof that something was written or reported | ArticleHighlight on the real document; Newspaper with real, sourced wording | Invented headlines, real mastheads on made-up pages |
| How people and things connect | Board, each string backed by a claim | Strings the research does not support |
| A place, a route, a distance | Map | A map as wallpaper |
| To point at part of the picture | Annotate, one or two marks | Marks over a face |
| To name someone or stop on a moment | FreezeFrame with a label | More than twice a video |
| Past versus present, or two things at once | SplitScreen | Four panes that each need reading |
| A chapter change | PaperWipe, a mask shape, a dip, or a Headline card: one family per video | A different transition at every cut |
| A jolt | Snap zoom, crash zoom, RGB split, glitch, impact | Three of them on the same beat |
| A memory or an earlier time | A passage look (super-8, vintage-archival) | Ageing modern or generated pictures to pass as archive |
| Weight before a key line | Silence, then the line | Silence with nothing after it |
| Energy across a change of place | Whip pan with a whoosh | Whips back to back |

## 5. Compatibility

- One look per video; passage looks are for clearly separate passages.
- Paper, collage and archive styles do not mix with digital artefacts (glitch, RGB split, scrambled text). The registry's `clashes` list says which, and `effects check` reports them.
- Film looks soften small text: check captions at their real size (`$D frames`).
- Glitch, flashes and frame skips count toward the flash limit (below).
- An effect that is unavailable or wrong for the footage has a `fallback` in the registry. Use it and say so in the report.

## 6. Restraint rules (checked by `effects check` and by `qa`)

| Check | Rule |
|---|---|
| Strobing | Never more than three flashes in any second. Counted in the plan and measured in the finished file. A failure blocks delivery |
| Strong effects | Per-minute ceiling from the profile (documentary 4, calm 2, explainer 8, fast-cut 14) |
| Pile-ups | Two strong effects within half a second of each other need a reason |
| Kinds of transition | Two for most profiles, three for fast-cut, one for calm |
| Clashing styles | From the registry's `clashes` |
| Clutter | No more than the profile's number of graphics on screen at once (usually 3) |
| Reasons | Every timed picture effect and heavy transition states its `why` |
| Sound | Sound-effect moments per minute within the profile's ceiling; silences rare and under 1.5 s |
| Readable type | No text under 30 px (1080-wide frame); captions at least 44 px |
| Authenticity | Generated pictures are never presented, or aged, as records of real events |

The ceilings are guidance set just above what this skill's finished videos use. A warning is a prompt to look again, not an order; a failure (strobing) is an order.

## 7. Building depth from a still

```bash
$D effects plate <slug> --file assets/images/photo.jpg
# -> photo_fg.png (subject, same frame as the photo) and photo_plate.jpg (subject painted out); both keep the photo's licence
```

```jsonc
{"type": "Parallax", "at": 4, "dur": 5, "props": {"bg": "assets/images/photo_plate.jpg", "fg": "assets/images/photo_fg.png", "direction": "in", "intensity": 0.6}}
```

The painted-out area has no real detail, so keep `intensity` at or below about 0.7 on wide moves. The tool uses Apple Vision and needs macOS; elsewhere, supply a cut-out the same size as the photo.

## 8. Adding or changing an effect

1. Build it as a component in `engine/src/graphics/` (or a picture event in `fx.tsx`), driven by props: duration from the layer, plus intensity, easing, placement, colour, direction where they apply.
2. Register it in `engine/src/graphics/index.ts` and `registry/components.json`.
3. Add its entry to `registry/effects.json` (purpose, avoid, weight, clashes, fallback) with status `built`.
4. Add a slot to `_preview_plan` in `director/effects.py`, run `$D effects preview fxpreview`, look at the sheet, and only then set the status to `verified`.

## News and evidence graphics

The `news` family (headline montage, word-match cut, news card, band, document reveal, research highlight, citation, key figures, media label) follows one extra rule: each layer lists `evidence` ids and shows only what the evidence file holds. See `news-and-archive.md`; previews in `docs/effects/news.jpg`.
