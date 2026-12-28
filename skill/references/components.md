# Components

The machine-readable catalogue is `DIRECTOR_HOME/registry/components.json` (the resolver validates layer types against it). Source: `engine/src/graphics/`. All sizes are in units of a 1080-pixel-wide canvas and scale with the output. All colours and fonts default to `plan.theme`.

These are building blocks. Combine them, restyle them through the theme and props, and when an idea needs something else, write a custom component (below). Do not reduce a video to a fixed template.

## Text

| type | props | use |
|------|-------|-----|
| `Title` | `text`, `kicker`, `sub`, `mode` (rise, slam, type, blur), `align`, `pos`, `bg` (none, solid, dim, gradient, blur, or a colour), `size`, `highlight[]`, `rule` | hook title, chapter card, dated context |
| `KineticText` | `text` or `lines[]`, `mode`, `size`, `color`, `highlight[]`, `pos`, `bg`, `stagger`, `font`, `weight`, `stroke` | punctuate one spoken phrase with big type |
| `LowerThird` | `name`, `role`, `align`, `style` (bar, card), `pos` | introduce the speaker or a quoted person |
| `TrailerCard` | `lines[]`, `kicker`, `sub`, `size`, `font`, `tracking`, `bg`, `y`, `highlight[]`, `sweep` | film-trailer title card, 2 to 4 words, on a music hit |
| `Quote` | `text`, `author`, `role`, `pos`, `bg`, `size`, `serif` | verbatim quotations only, backed by a claim |
| `List` | `title`, `items[]`, `icons[]` (Lucide, one per item), `numbered`, `pos`, `bg`, `interval`, `size`, `card` | steps, reasons, takeaways, revealed as spoken |
| `Icon` | `name`, `label`, `sub`, `size`, `color`, `stroke`, `plate` (none, circle, rounded, glass), `plateColor`, `draw`, `drawDur`, `pulse`, `glow`, `pos`, `bg` | one idea as a line icon that draws itself on |
| `IconRow` | `items[{icon,label,sub}]`, `layout` (row, column, grid), `columns`, `interval`, `size`, `plate`, `title`, `pos`, `bg` | 2 to 6 parallel things, each arriving on its word |
| `Lottie` | `src`, `size` (fraction of the shorter side), `pos`, `loop`, `speed`, `startFrom`, `fit` (natural, stretch), `colors{from:to}`, `tint`, `label`, `bg` | a ready-made vector animation: a reaction, a celebration, an illustrated idea |
| `SourceTag` | `text`, `corner`, `prefix` | on-screen citation for a researched fact |
| `CTA` | `text`, `handle`, `sub`, `bg`, `pos` | end card |

`highlight` matches whole words in any script (Latin, Devanagari). Hindi text gets looser leading automatically so matras are not clipped.

## Data

| type | props | use |
|------|-------|-----|
| `Stat` | `value`, `from`, `prefix`, `suffix`, `decimals`, `label`, `sub`, `source`, `pos`, `bg`, `size`, `color`, `countDur`, `text` | one number that matters, counted up |
| `BarChart` | `title`, `data[{label, value, color?, highlight?}]`, `unit`, `prefix`, `decimals`, `horizontal`, `max`, `source`, `pos`, `bg` | compare a few categories |
| `LineChart` | `title`, `series[{name, color, points[[x, y]]}]`, `unit`, `annotate[{x, label}]`, `yMin`, `yMax`, `area`, `drawDur`, `source`, `pos`, `bg` | change over time |
| `Timeline` | `title`, `events[{date, label}]`, `interval`, `source`, `pos`, `bg` | historical sequence |
| `Comparison` | `title`, `left{title, value, sub, color}`, `right{…}`, `vs`, `source`, `pos`, `bg` | A versus B |
| `Diagram` | `title`, `nodes[{id, label, x, y, color?, highlight?}]`, `edges[{from, to, label?}]`, `interval`, `aspect`, `source`, `pos`, `bg` | process, cause and effect, system |
| `Map` | `style` (globe, flat, mercator), `focus{lon, lat, scale}`, `from{…}`, `highlight[]` (country names), `pins[{lon, lat, label}]`, `arcs[{from, to}]`, `title`, `source`, `detail`, `pos`, `bg`, `moveDur` | where something is, routes, regions (Natural Earth data, public domain) |

Every data component must carry `claims: [...]` on its layer and normally a `source` prop. Do not round a number into something the source does not say. Do not draw a chart from numbers you estimated.

## Media and atmosphere

| type | props | use |
|------|-------|-----|
| `Video` | `src`, `startFrom` (s), `playbackRate`, `frame` (full, card, card-low, pip, top-half, bottom-half, left-half, right-half, `{x,y,w,h}`), `fit`, `focus{x,y}`, `kenburns`, `grade{}`, `dim`, `credit`, `shake`, `vignette`, `flashIn` | b-roll. Set `covers: false` on the layer for card, pip and half frames |
| `Image` | `src`, `frame`, `fit`, `focus`, `kenburns{from{scale,x,y}, to{…}}`, `grade`, `dim`, `caption`, `credit`, `blurFill` | photographs, documents, archival stills, generated art |
| `Backdrop` | `color` or `gradient[]`, `angle`, `radial`, `opacity`, `blur`, `pos` | plate under text, tint, full-colour beat |
| `Particles` | `count`, `color`, `speed`, `size`, `direction`, `glow`, `seed`, `opacity`, `twinkle` | dust, stars, data atmosphere |
| `ProgressBar` | `color`, `height`, `position` | retention device for lists and countdowns |
| `Callout` | `text`, `target{x,y}`, `label{x,y}`, `ring`, `color` | point at something in frame |
| `LightLeak`, `Flash`, `Letterbox` | see catalogue | accents on a cut, a beat hit, a cinematic passage |

## Custom components

For anything not listed: an animated explainer, a bespoke diagram, a 2.5D scene, a logo sting, a data story. Write `projects/<slug>/custom/<Name>.tsx`:

```tsx
import React from 'react';
import {AbsoluteFill, interpolate, spring} from 'remotion';
import {useG} from '../lib/ctx';          // frame, fps, W, H, u (1px at 1080 wide), theme, safe, t (seconds)
import {fontStack} from '../lib/fonts';

const Orbit: React.FC<any> = ({label = 'EARTH', durationInFrames}) => {
  const {frame, fps, W, H, u, theme} = useG();
  const k = spring({frame, fps, config: {damping: 14}});
  return (
    <AbsoluteFill style={{background: '#070A14'}}>
      <svg width={W} height={H}>
        <circle cx={W / 2} cy={H / 2} r={120 * u * k} fill={theme.accent2} />
      </svg>
      <div style={{position: 'absolute', left: 0, right: 0, top: H * 0.62, textAlign: 'center',
        fontFamily: fontStack(theme.fontHeading), fontSize: 64 * u, color: theme.fg, opacity: k}}>{label}</div>
    </AbsoluteFill>
  );
};
export default Orbit;
```

Then `{"type": "Orbit", "at": …, "props": {…}}`. Rules: default export; everything derives from `frame` (no timers, no randomness without a seed, no network); size with `u` so it works at every resolution; read colours and fonts from `theme`; keep text inside `safe`. A working example with an animated path, labels and star field: `examples/crippen/custom/MoonToMars.tsx`.

SVG, CSS transforms (including 3D perspective transforms), canvas and any pure-JS library all work. Real 3D with three.js is possible in Remotion (`@remotion/three`) but is not installed or tested here; see `extending.md`.

## Behind the subject

`$D matte <slug> [--src A] [--range 50-66] [--quality fast|balanced|accurate]` builds a cut-out of the speaker with Apple's Vision person segmentation (macOS). Then any layer with `"behindSubject": true` is drawn between the original picture and the cut-out:

- big type behind the speaker: a `KineticText` or `Title` layer with `behindSubject`
- background replacement: a `Backdrop`, `Image` or `Video` layer with `behindSubject`
- treat the room, not the person: a dim or colour `Backdrop` with `behindSubject`

The cut-out is only drawn while such a layer is on screen. Edge quality depends on the source: clean, well-lit, high-resolution footage mattes well; fine hair and fast hands are soft. Always check stills before committing to this look. `--range` limits the work (and disk) to the seconds that need it.

## Stabilisation

`$D stabilize <slug> [--src A] [--smoothing 12]` runs two-pass vid.stab and replaces the mezzanine (the original is kept). Re-run `$D faces <slug>` afterwards. Use for hand-held footage; do not use on a locked-off shot.

## Icons and Lottie

**Icons** are Lucide (2,212 line icons, ISC licence, no credit needed). Never guess a name; look it up by meaning:

```bash
$D icons --q "heartbeat" "money" "security"
```

If nothing fits, search a more concrete word for the idea. `resolve` rejects unknown names and suggests near ones. Keep one plate style and stroke per video.

**Lottie** files live in `assets/lottie/` and play at their true speed whatever their own frame rate.

- *Google animated emoji* (881, CC BY 4.0, automatic): `$D assets search <slug> --kind lottie --q "party" --sheet`, then `assets fetch`. The credit is required and lands in `deliverables/credits.txt`; it must go in the post description.
- *LottieFiles*: the site's terms forbid automated access, so never script or scrape it. Ask the user to download a free animation (Lottie JSON or dotLottie), then `$D assets add <slug> --file ~/Downloads/x.lottie --licence LOTTIE --title "…" --author "…" --source <its page>`. If the user has connected LottieFiles' own MCP server, search there instead.
- The importer removes embedded code and links to outside files, and prints size, length, colours and warnings. Use the printed colours with `colors` to match the brand. Gradients are not recoloured.
- Emoji and cartoon animations set a playful tone. Leave them out of serious, documentary or trailer edits; an icon is usually the better choice.
