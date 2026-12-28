# Named editing styles

The user picks a style by name ("edit this in Red Studio"). Match names loosely (case, spacing, number, close spellings). If a name is given, do not ask what it means: use this file. Names can be mixed: "Dark Stage with a Paper Collage ending". If footage arrives and no style is named, ask which one before editing ("Ask for the style first" in `SKILL.md`); choose yourself only when the user says to, or when there is no footage.

These are techniques. Always use the user's own footage, new words and new layouts; never rebuild a reference reel shot for shot.

| # | Name | One line | Cuts/min | Best for | Built and rendered? |
|---|------|----------|----------|----------|---------------------|
| 1 | **Red Studio** | Red backgrounds, tilting polaroids, typewriter + handwriting | about 42 | founder stories, biographies, "how X did Y" | as a section of a finished video |
| 2 | **Dark Stage** | Near-black set, one glowing red word per sentence | about 55 | podcast clips, strong opinions | as a section of a finished video |
| 3 | **Paper Collage** | Kraft paper, B/W cutouts, yellow torn labels, camera through layers | about 29 | history, explainers, essays | full video |
| 4 | **Quiet Explainer** | Calm headline, small captions, photos on white, thin-line diagrams | about 25 | teaching, facts, talking to camera | test stills only |
| 5 | **Beat Flash** | Title behind the scene, white silhouette flashes, cut on every half-beat | about 85 | travel, recaps, b-roll without speech | as a section of a finished video |
| 6 | **Outline** | White-outlined person on black, giant word behind the head, tracking lines | about 9 | one powerful quote, 8 to 15 s | as a section of a finished video |
| 7 | **Magazine** | Styles 1, 2, 3, 5 and 6 mixed: the look changes every few seconds | about 65 | high-energy trailers and promos | full video |
| 8 | **Cinema** | Full-screen slow motion, dark text in the sky, silence before the drop | about 48 | mood films, landscapes | full video |
| 9 | **Blockbuster** | Letterbox, metal title cards, drums, riser and big hits | see `trailer.md` | real stories told as a movie trailer | full video |

Cut rates for 1 to 6 are what the reference reels measured; let the speech set the real pace. Update the last column when a style is used for a whole video.

## Building blocks

Styles 1 to 7 use `skill/styles/Scene.tsx`; copy it to `projects/<slug>/custom/` and use `"type": "Scene"`. Style 8 uses `SkyTitle.tsx` and `Squeeze.tsx` from the same folder. Cut people out with `skill/styles/cutout.py` (transparent clip + matching plate + tracking points).

`Scene` props: `bg` (`red`, `black`, `stage`, `paper`, `white`, or a clip `{src, from, rate, c:[cx,cy,zoom], mode}`), `cam` `{from,to:[scale,x,y,rotation], ease}`, `whip` (1.3 to 1.7), `shake` (10 to 26), and `els`, drawn in order. Coordinates are px on 1080x1920, times are seconds from the scene start, `z` is depth. The clip crop maths reads 16:9 only when the file name contains `wide`, otherwise 9:16.

| `k` | element | main props |
|---|---|---|
| `t` | text | `t,x,y,size,font` (sans, bold, anton, mono, script, serif) `color,mode` (blur, slam, box, type, rise, none) `glow,rot,align,chip,upright` |
| `c` | cutout | `src,from,rate,s,y,fill` (white frames at the start) `outline` (white, red) `mode` (lift, print, white, black, gold) |
| `card` | photo card | `src,c,w,h,x,y,rot:[from,to],dir,pol,tape,cap` |
| `label` | torn label | `t,x,y,size,bg,color,rot,seed` |
| `scrib` | drawn mark | `kind` (circle, under, x) `x,y,w,h,color` |
| `hud` | tracking lines | `pts` from the cutout JSON, `color` |
| `grid` | thin-line diagram | `x,y,w,n,cell,color` |

Clip modes: `gold` (warm grade), `neg`, `bw`, `blue`, `red`.

## Recipes

**1 Red Studio.** `bg: red`. Connecting words in mono with `mode: box`, the key word in white script overlapping it. Cards with `pol` and `tape` swing 5 to 8 degrees. Cut away to full-screen footage between red scenes; one 0.2 to 0.4 s `neg` flash per section. Sounds: shutter, paper slide.

**2 Dark Stage.** `bg: stage`, a small cutout standing in the light. Sentence in small sans, word by word; one word in red serif with `glow` 30 or more. For speech, intercut the speaker with 0.5 s `bw` and `blue` inserts. Sounds: low hit on the red word, room tone under the rest.

**3 Paper Collage.** `bg: paper`, cutout in `print`, a huge faded word at `z: .5`, labels at `z: 1.5`. Enter with `whip: 1.6` and a camera that settles (`ease: out`). Draw circles and underlines on. Sounds: page turn, pencil, typewriter.
Works without footage: openly licensed photos cut out with `swift skill/styles/photo_cutout.swift IN.jpg OUT.png`. Extra `els`: `img` (cut-out PNG: `src,x,y,w,rot,in:up|left|right|pop|none,mode,tint,tm:plain,go`), `photo` (print on a card), `count` (rolling number), `bar`, `pie`, `slip` (receipt), `notes` (drawn paper notes), `qr`. Keep bars to scale, and if a value is too small to draw, say so on screen. Label width is about 0.55 to 0.7 of its size per letter: check that long labels stay inside 1000 px. Do not put a stranger's face beside a claim about their money, health or beliefs.

**4 Quiet Explainer.** Headline in upright serif, pale yellow, held about 3 s over the face. Captions of 1 to 3 words with `chip`. Photos on `white` with nothing else. Diagrams with `grid` on black, one yellow highlight. No shake, no whip. Numbers only from verified claims. Sounds: soft pops, quiet music.

**5 Beat Flash.** Open 2 to 3 s on a wide shot with a giant title between the plate and the cutout. Then cut on every half-beat; new scenes start with `fill: 3` to 5 or a whip. Rich colour (`gold`). Needs many different shots: ask for at least 12. Sounds: whoosh and shutter on the cuts.

**6 Outline.** `bg: black`, cutout `lift` + `outline: white` + `fill: 5`, `hud` on. Giant `anton` word behind the head, small words around it as they are spoken; swap red and white on the stress. One shot, almost no cuts. Sounds: hit per giant word, glitch on the swap.

**7 Magazine.** Structure that worked: Outline hook, fast mixed section, silence, Beat Flash drop, Red Studio, Paper Collage, half-beat montage, Dark Stage pause, title on red opening onto the real shot. A trap or hip-hop track with a clear drop; lay cuts on its real grid. Keep to black, white and one red, with yellow as the accent.

**8 Cinema.** Real footage only, slowed, warm, no cutouts. Text dark on bright sky (`SkyTitle`) or white on dark. Act 1 uses `Squeeze` bars closing in; then black; then full frame on the drop. Orchestral music, wind, heartbeat.

**9 Blockbuster.** Follow `references/trailer.md`.
