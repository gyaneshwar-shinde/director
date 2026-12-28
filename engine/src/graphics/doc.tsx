import React from 'react';
import {AbsoluteFill, Easing, Freeze, Img, OffthreadVideo, interpolate, staticFile} from 'remotion';
import {clamp, easeInOut, easeOut, easeOutBack, easeOutExpo, lerp, prog, rand, spr} from '../lib/anim';
import {body, region, useG} from '../lib/ctx';
import {fontStack} from '../lib/fonts';
import {EASE} from './fx';

// Documentary building blocks: depth from stills, paper, print treatments, newspapers, evidence boards, hand-drawn marks,
// frozen frames and split screens. Every one takes duration from its layer and intensity / easing / placement / colour from props.

const url = (s: string) => (/^(https?:|data:)/.test(s) ? s : staticFile(s));
const isVideo = (s: string) => /\.(mp4|mov|webm|m4v|mkv)$/i.test(s);
const box = (b: any, W: number, H: number): React.CSSProperties => ({position: 'absolute', left: (b?.x ?? 0) * W, top: (b?.y ?? 0) * H, width: (b?.w ?? 1) * W, height: (b?.h ?? 1) * H});
const HAND = '"Reenie Beanie", "Poppins", "Noto Sans Devanagari", cursive';
const SERIF = '"Playfair Display", Georgia, "Noto Sans Devanagari", serif';

const Credit: React.FC<{text?: string}> = ({text}) => {
  const {theme, u, safeBox: s, H, W} = useG();
  if (!text) return null;
  return <div style={{position: 'absolute', left: s.left, bottom: H - s.top - s.height, ...body(theme, u, 20), fontFamily: fontStack(theme.fontMono), color: 'rgba(255,255,255,0.8)',
    background: 'rgba(0,0,0,0.45)', padding: `${5 * u}px ${12 * u}px`, borderRadius: 8 * u, maxWidth: W * 0.8}}>{text}</div>;
};

/** Paper fibre and mottling, multiplied over whatever is under it. */
export const PaperTex: React.FC<{id: string; amount?: number; scale?: number}> = ({id, amount = 0.5, scale = 1}) => (
  <AbsoluteFill style={{mixBlendMode: 'multiply', opacity: amount, pointerEvents: 'none'}}>
    <svg width="100%" height="100%">
      <filter id={id} x="0" y="0" width="100%" height="100%">
        <feTurbulence type="fractalNoise" baseFrequency={`${0.012 / scale} ${0.9 / scale}`} numOctaves="3" seed="7" result="fibre" />
        <feTurbulence type="fractalNoise" baseFrequency={0.006 / scale} numOctaves="2" seed="3" result="blotch" />
        <feBlend in="fibre" in2="blotch" mode="multiply" />
        <feColorMatrix type="matrix" values="0 0 0 0 0.93  0 0 0 0 0.9  0 0 0 0 0.84  0.9 0.5 0 0 -0.35" />
      </filter>
      <rect width="100%" height="100%" fill="#fff" />
      <rect width="100%" height="100%" filter={`url(#${id})`} />
    </svg>
  </AbsoluteFill>
);

/**
 * 2.5D parallax: a still photograph split into depth planes that drift at different speeds, so a flat picture reads as a camera move.
 * The cut-out must be the same size as the photo (`director effects plate` makes both the cut-out and a background with the subject painted out).
 * props: bg (src), fg (cut-out PNG of the subject; without it this falls back to a plain Ken Burns move), layers[{src, depth 0..1}] (instead of bg/fg),
 * direction(left|right|up|down|in|out), intensity(0..1), easing, blurBg(px), dim, focus{x,y}, credit
 */
export const Parallax: React.FC<any> = ({bg, fg, layers, direction = 'in', intensity = 0.5, easing = 'inout', blurBg = 0, dim = 0, focus, credit, durationInFrames}) => {
  const {frame, u} = useG();
  const k = (EASE[easing] ?? easeInOut)(durationInFrames > 1 ? Math.min(frame / (durationInFrames - 1), 1) : 0);
  const planes: {src: string; depth: number}[] = layers ?? [bg && {src: bg, depth: 0}, fg && {src: fg, depth: 1}].filter(Boolean);
  const dx = direction === 'left' ? -1 : direction === 'right' ? 1 : 0, dy = direction === 'up' ? -1 : direction === 'down' ? 1 : 0, dz = direction === 'out' ? -1 : 1;
  const flat = planes.length < 2;
  return (
    <AbsoluteFill style={{background: '#000', overflow: 'hidden'}}>
      {planes.map((p, i) => {
        const d = flat ? 0.6 : p.depth;                                   // near planes travel further and grow faster
        const travel = (0.012 + 0.05 * d) * intensity * 100, grow = (0.05 + 0.13 * d) * intensity;
        const s0 = 1.06 + (dz < 0 ? grow : 0), s1 = 1.06 + (dz < 0 ? 0 : grow);
        const s = dx || dy ? 1.08 + 0.05 * d * intensity + (flat ? 0.04 : 0) : lerp(s0, s1, k);
        const t = (k - 0.5) * 2;
        return <Img key={i} src={url(p.src)} style={{position: 'absolute', inset: 0, width: '100%', height: '100%', objectFit: 'cover', objectPosition: focus ? `${focus.x * 100}% ${focus.y * 100}%` : undefined,
          transform: `translate(${dx * t * travel}%, ${dy * t * travel}%) scale(${s})`, filter: i === 0 && blurBg && !flat ? `blur(${blurBg * u}px)` : i > 0 ? `drop-shadow(0 ${14 * u}px ${30 * u}px rgba(0,0,0,0.45))` : undefined}} />;
      })}
      {dim ? <AbsoluteFill style={{background: `rgba(0,0,0,${dim})`}} /> : null}
      <Credit text={credit} />
    </AbsoluteFill>
  );
};

/**
 * A picture cut out of paper: white cut edge, soft shadow, and (optionally) the stepped jitter of stop-motion. Several of these make a collage.
 * props: src, x, y (centre, 0..1), w (width as a fraction of frame width), rotate(deg), edge(px white border; follows the alpha of a cut-out PNG), shadow(0..1),
 * stopmotion(steps per second, 0 = smooth), enter(drop|slide|pop|none), from(left|right|top|bottom), delay(sec), tape(bool), label, labelAt{x,y}, labelColor, treatment(none|mono), color (edge)
 */
export const PaperCutout: React.FC<any> = ({src, x = 0.5, y = 0.5, w = 0.5, rotate = -3, edge = 10, shadow = 0.5, stopmotion = 8, enter = 'drop', from = 'bottom', delay = 0, tape = false, label, labelAt, labelColor = '#1b1917', treatment = 'none', color = '#fff', layerId}) => {
  const {frame, fps, W, H, u, theme} = useG();
  const f = stopmotion ? Math.floor((frame * stopmotion) / fps) * (fps / stopmotion) : frame;      // hold each pose for several frames
  const k = enter === 'none' ? 1 : spr(f, fps, delay * fps, {damping: 13, stiffness: 150});
  const step = Math.floor((frame * (stopmotion || 0)) / fps);
  const jx = stopmotion ? (rand(step * 3.1 + x * 9) - 0.5) * 5 * u : 0, jy = stopmotion ? (rand(step * 5.7 + y * 7) - 0.5) * 5 * u : 0, jr = stopmotion ? (rand(step * 2.3) - 0.5) * 0.9 : 0;
  const off = {left: [-1, 0], right: [1, 0], top: [0, -1], bottom: [0, 1]}[from as string] ?? [0, 1];
  const tx = enter === 'slide' || enter === 'drop' ? (1 - k) * off[0] * W * 0.7 : 0, ty = enter === 'slide' || enter === 'drop' ? (1 - k) * off[1] * H * 0.5 : 0;
  const e = edge * u, ring = edge ? [[e, 0], [-e, 0], [0, e], [0, -e], [e * 0.7, e * 0.7], [-e * 0.7, e * 0.7], [e * 0.7, -e * 0.7], [-e * 0.7, -e * 0.7]].map(([a, b]) => `drop-shadow(${a}px ${b}px 0 ${color})`).join(' ') : '';
  return (
    <AbsoluteFill>
      <div style={{position: 'absolute', left: x * W, top: y * H, width: w * W, transform: `translate(-50%, -50%) translate(${tx + jx}px, ${ty + jy}px) rotate(${rotate + jr + (enter === 'drop' ? (1 - k) * 14 : 0)}deg) scale(${enter === 'pop' ? lerp(0.2, 1, k) : 1})`,
        opacity: enter === 'pop' ? Math.min(1, k * 3) : 1, filter: `${ring} drop-shadow(${10 * u}px ${16 * u}px ${14 * u}px rgba(0,0,0,${shadow}))`}}>
        <Img src={url(src)} style={{display: 'block', width: '100%', filter: treatment === 'mono' ? 'grayscale(1) contrast(1.15)' : undefined}} />
        {tape ? <div style={{position: 'absolute', left: '36%', top: -16 * u, width: '28%', height: 38 * u, background: 'rgba(238,226,170,0.82)', transform: 'rotate(-4deg)', boxShadow: '0 2px 5px rgba(0,0,0,0.25)'}} /> : null}
      </div>
      {label ? <div style={{position: 'absolute', left: (labelAt?.x ?? x) * W, top: (labelAt?.y ?? Math.min(y + 0.3, 0.9)) * H, transform: `translate(-50%, -50%) rotate(-3deg) scale(${k})`, fontFamily: HAND, fontSize: 70 * u, color: labelColor, lineHeight: 1, whiteSpace: 'pre', textAlign: 'center'}}>{label}</div> : null}
    </AbsoluteFill>
  );
};

/**
 * Torn-paper transition: a sheet with ripped edges sweeps across and hides the frame for a few frames. Put the cut at this layer's midpoint.
 * props: direction(left|right|up|down), color (paper), tooth (size of the rip, 0..1), easing, shadow(0..1), seed
 */
export const PaperWipe: React.FC<any> = ({direction = 'left', color = '#efe7d6', tooth = 0.5, easing, shadow = 0.5, seed = 4, durationInFrames, layerId}) => {
  const {frame, W, H, u} = useG();
  const horiz = direction === 'left' || direction === 'right';
  const L = horiz ? W : H, C = horiz ? H : W, amp = (26 + 60 * tooth) * u, len = L * 2.4;
  const p = (EASE[easing] ?? Easing.inOut(Easing.quad))(Math.min(frame / Math.max(durationInFrames - 1, 1), 1));
  const lead = direction === 'left' || direction === 'up' ? lerp(L + amp, -(len + amp), p) : lerp(-(len + amp), L + amp, p);
  const jag = (c: number, s: number) => (rand(c * 0.37 + s) - 0.5) * amp * 1.5 + (rand(Math.floor(c / 9) * 1.9 + s * 3) - 0.5) * amp;
  const n = Math.ceil(C / (16 * u));
  const pt = (a: number, c: number) => (horiz ? `${a.toFixed(1)},${c.toFixed(1)}` : `${c.toFixed(1)},${a.toFixed(1)}`);
  const edgeA = Array.from({length: n + 1}, (_, i) => pt(lead + jag(i, seed), (i / n) * C));
  const edgeB = Array.from({length: n + 1}, (_, i) => pt(lead + len + jag(n - i, seed + 50), ((n - i) / n) * C));
  const d = `M${edgeA.join(' L')} L${edgeB.join(' L')} Z`;
  const id = `pw-${String(layerId).replace(/[^a-zA-Z0-9]/g, '_')}`;
  return (
    <AbsoluteFill>
      <svg width={W} height={H} style={{position: 'absolute', inset: 0, overflow: 'visible'}}>
        <defs>
          <filter id={`${id}-s`} x="-20%" y="-20%" width="140%" height="140%"><feDropShadow dx="0" dy="0" stdDeviation={18 * u} floodColor="#000" floodOpacity={shadow} /></filter>
          <filter id={`${id}-t`} x="0" y="0" width="100%" height="100%">
            <feTurbulence type="fractalNoise" baseFrequency="0.02 0.8" numOctaves="3" seed="5" />
            <feColorMatrix type="matrix" values="0 0 0 0 0.35  0 0 0 0 0.3  0 0 0 0 0.22  0.5 0.4 0 0 -0.32" />
            <feComposite in2="SourceGraphic" operator="in" />
          </filter>
        </defs>
        <g filter={`url(#${id}-s)`}><path d={d} fill="#fbf8f0" stroke="#fbf8f0" strokeWidth={14 * u} strokeLinejoin="round" /></g>
        <path d={d} fill={color} />
        <path d={d} fill="#000" filter={`url(#${id}-t)`} opacity={0.5} />
      </svg>
    </AbsoluteFill>
  );
};

/**
 * Print treatments for a photograph: newspaper halftone dots, photocopy, or a two-ink duotone.
 * props: src, mode(halftone|photocopy|duotone), dot(px at 1080 wide), ink, paper, intensity(0..1), frame{x,y,w,h}, fit, focus{x,y}, kenburns{from,to}|false, rotate, credit
 */
export const Print: React.FC<any> = ({src, mode = 'halftone', dot = 9, ink = '#141210', paper = '#efe7d6', intensity = 1, frame: fr, fit = 'cover', focus, kenburns, rotate = 0, credit, durationInFrames, layerId}) => {
  const {frame, W, H, u} = useG();
  const k = easeInOut(durationInFrames > 1 ? Math.min(frame / (durationInFrames - 1), 1) : 0);
  const a = {scale: 1.04, x: 0, y: 0, ...(kenburns?.from ?? {})}, b = {scale: 1.12, x: 0, y: 0, ...(kenburns?.to ?? {})};
  const move = kenburns === false ? undefined : `scale(${lerp(a.scale, b.scale, k)}) translate(${lerp(a.x, b.x, k) * 100}%, ${lerp(a.y, b.y, k) * 100}%)`;
  const id = `pr-${String(layerId).replace(/[^a-zA-Z0-9]/g, '_')}`;
  const hex = (h: string) => [1, 3, 5].map((i) => parseInt(h.slice(i, i + 2), 16) / 255);
  const [i0, p0] = [hex(ink), hex(paper)];
  const d = dot * u;
  const pic: React.CSSProperties = {position: 'absolute', inset: 0, width: '100%', height: '100%', objectFit: fit, objectPosition: focus ? `${focus.x * 100}% ${focus.y * 100}%` : undefined, transform: move};
  return (
    <AbsoluteFill>
      <svg width="0" height="0" style={{position: 'absolute'}}>
        <filter id={`${id}-ink`} colorInterpolationFilters="sRGB" x="0" y="0" width="100%" height="100%">
          <feColorMatrix type="matrix" values="0.3 0.59 0.11 0 0  0.3 0.59 0.11 0 0  0.3 0.59 0.11 0 0  0 0 0 1 0" />
          <feComponentTransfer><feFuncR type="table" tableValues={`${i0[0]} ${p0[0]}`} /><feFuncG type="table" tableValues={`${i0[1]} ${p0[1]}`} /><feFuncB type="table" tableValues={`${i0[2]} ${p0[2]}`} /></feComponentTransfer>
        </filter>
        <filter id={`${id}-toner`} x="0" y="0" width="100%" height="100%">
          <feTurbulence type="fractalNoise" baseFrequency="0.9" numOctaves="2" seed={Math.floor(frame / 4) % 9} />
          <feColorMatrix type="matrix" values="0 0 0 0 0  0 0 0 0 0  0 0 0 0 0  1.6 0 0 0 -0.72" />
        </filter>
      </svg>
      <div style={{...box(fr, W, H), overflow: 'hidden', background: paper, transform: rotate ? `rotate(${rotate}deg)` : undefined, boxShadow: fr ? `0 ${18 * u}px ${50 * u}px rgba(0,0,0,0.45)` : undefined}}>
        {mode === 'halftone' ? (
          // dots grow where the picture is dark: the photo and a dot screen are averaged, then pushed to pure ink / pure paper
          <div style={{position: 'absolute', inset: 0, filter: `url(#${id}-ink)`}}>
            <div style={{position: 'absolute', inset: 0, background: '#fff', filter: 'contrast(18)'}}>
              <Img src={url(src)} style={{...pic, filter: `grayscale(1) contrast(${0.85 + 0.3 * intensity}) blur(${d * 0.12}px)`}} />
              <div style={{position: 'absolute', inset: -d, opacity: 0.5, backgroundImage: 'radial-gradient(circle at center, #000 0%, #fff 78%)', backgroundSize: `${d}px ${d}px`, transform: 'rotate(22deg) scale(1.5)'}} />
            </div>
          </div>
        ) : mode === 'photocopy' ? (
          <div style={{position: 'absolute', inset: 0, filter: `url(#${id}-ink)`}}>
            <Img src={url(src)} style={{...pic, filter: `grayscale(1) contrast(${1.6 + 1.6 * intensity}) brightness(${1.05 + 0.2 * intensity})`}} />
            <svg width="100%" height="100%" style={{position: 'absolute', inset: 0, mixBlendMode: 'multiply', opacity: 0.55 * intensity}}><rect width="100%" height="100%" filter={`url(#${id}-toner)`} /></svg>
            <div style={{position: 'absolute', inset: 0, background: `linear-gradient(90deg, rgba(0,0,0,0) 0 ${18 + 40 * rand(3)}%, rgba(0,0,0,${0.16 * intensity}) ${19 + 40 * rand(3)}%, rgba(0,0,0,0) ${21 + 40 * rand(3)}%)`, mixBlendMode: 'multiply'}} />
          </div>
        ) : (
          <Img src={url(src)} style={{...pic, filter: `url(#${id}-ink) contrast(${1 + 0.25 * intensity})`}} />
        )}
        <PaperTex id={`${id}-p`} amount={0.35} />
      </div>
      <Credit text={credit} />
    </AbsoluteFill>
  );
};

const mark = (text: string, words: string[]) => {
  // A highlight entry may be one word or a phrase; a phrase marks only where its words appear together. Inner punctuation is kept, so "24.72" matches.
  const key = (w: string) => w.toLowerCase().replace(/^[^\p{L}\p{M}\p{N}]+|[^\p{L}\p{M}\p{N}%]+$/gu, '');
  const toks = text.split(' ');
  const keys = toks.map(key);
  const on = toks.map(() => false);
  for (const h of words) {
    const ph = String(h).split(/\s+/).map(key).filter(Boolean);
    if (!ph.length) continue;
    for (let i = 0; i + ph.length <= keys.length; i++) {
      if (ph.every((p, j) => keys[i + j] === p)) for (let j = 0; j < ph.length; j++) on[i + j] = true;
    }
  }
  return toks.map((w, i) => ({w, on: on[i]}));
};
/** Words with a marker-pen stroke that draws itself across the chosen ones. */
export const Marked: React.FC<{text: string; highlight: string[]; at: number; color: string; per?: number}> = ({text, highlight, at, color, per = 4}) => {
  const {frame} = useG();
  let n = 0;
  return <>{mark(text, highlight).map((m, i) => {
    const k = m.on ? prog(frame, at + n++ * per, 9, easeOut) : 0;
    return <span key={i} style={{backgroundImage: m.on ? `linear-gradient(${color}, ${color})` : undefined, backgroundRepeat: 'no-repeat', backgroundSize: `${k * 100}% 82%`, backgroundPosition: '0 60%', padding: m.on ? '0 0.08em' : undefined, margin: m.on ? '0 -0.08em' : undefined}}>{m.w}{' '}</span>;
  })}</>;
};
/** Grey bars that stand in for body text, so no article text is ever invented. */
export const Greek: React.FC<{lines: number; seed: number; h: number}> = ({lines, seed, h}) => (
  <div>{Array.from({length: lines}, (_, i) => <div key={i} style={{height: h, margin: `${h * 0.95}px 0`, width: `${i === lines - 1 ? 45 + rand(seed + i) * 30 : 93 + rand(seed + i * 3) * 7}%`, background: 'rgba(20,18,16,0.42)', borderRadius: h / 2}} />)}</div>
);

/**
 * A newspaper front page that drops in, with the headline marked up. Text you pass is shown as written, so pass only real, sourced wording
 * (link a claim id on the layer); body copy is drawn as grey bars unless you supply `body`.
 * props: masthead, date, headline, deck, highlight[words], image (src, printed as halftone), imageCaption, columns, body[paragraphs], pull, rotate, zoom(to), paper, ink, marker, source, enter(drop|spin|slide|none)
 */
export const Newspaper: React.FC<any> = ({masthead = '', date, headline = '', deck, highlight = [], image, imageCaption, columns = 3, body: paras, pull, rotate = -2.5, zoom = 1.08, paper = '#ece4d2', ink = '#161412', marker = 'rgba(255,214,0,0.72)', source, enter = 'drop', durationInFrames, layerId}) => {
  const {frame, fps, W, H, u} = useG();
  const k = enter === 'none' ? 1 : spr(frame, fps, 0, {damping: 15, stiffness: 110});
  const z = lerp(1, zoom, easeInOut(Math.min(frame / Math.max(durationInFrames - 1, 1), 1)));
  const id = `np-${String(layerId).replace(/[^a-zA-Z0-9]/g, '_')}`;
  const start = enter === 'spin' ? {r: rotate - 40, s: 0.25, y: 0} : enter === 'slide' ? {r: rotate, s: 1, y: H * 0.9} : {r: rotate + 9, s: 1.5, y: -H * 0.2};
  const w = W * 0.9;
  return (
    <AbsoluteFill style={{alignItems: 'center', justifyContent: 'center'}}>
      <div style={{width: w, position: 'relative', background: paper, color: ink, padding: `${34 * u}px ${38 * u}px ${44 * u}px`, boxShadow: `0 ${30 * u}px ${90 * u}px rgba(0,0,0,0.6)`, opacity: Math.min(1, k * 2.5),
        transform: `translateY(${(1 - k) * start.y}px) rotate(${lerp(start.r, rotate, k)}deg) scale(${lerp(start.s, 1, k) * z})`, fontFamily: SERIF, overflow: 'hidden'}}>
        <div style={{textAlign: 'center', fontWeight: 900, fontSize: 74 * u, letterSpacing: '0.01em', lineHeight: 1}}>{masthead}</div>
        <div style={{display: 'flex', justifyContent: 'space-between', borderTop: `${4 * u}px double ${ink}`, borderBottom: `${2 * u}px solid ${ink}`, margin: `${12 * u}px 0 ${22 * u}px`, padding: `${6 * u}px 0`, fontFamily: fontStack('Inter'), fontSize: 19 * u, fontWeight: 600, letterSpacing: '0.12em', textTransform: 'uppercase'}}>
          <span>{date ?? ''}</span><span>{source ?? ''}</span>
        </div>
        <div style={{fontWeight: 900, fontSize: (headline.length > 70 ? 66 : headline.length > 44 ? 82 : 100) * u, lineHeight: 1.03, letterSpacing: '-0.015em'}}><Marked text={headline} highlight={highlight} at={Math.round(fps * 0.7)} color={marker} /></div>
        {deck ? <div style={{fontStyle: 'italic', fontWeight: 500, fontSize: 36 * u, lineHeight: 1.22, marginTop: 16 * u}}><Marked text={deck} highlight={highlight} at={Math.round(fps * 1.2)} color={marker} /></div> : null}
        <div style={{height: 2 * u, background: ink, margin: `${20 * u}px 0`}} />
        {image ? (
          <div style={{position: 'relative', height: w * 0.5, marginBottom: 10 * u, overflow: 'hidden', background: '#fff', filter: 'contrast(18)'}}>
            <Img src={url(image)} style={{position: 'absolute', inset: 0, width: '100%', height: '100%', objectFit: 'cover', filter: 'grayscale(1) contrast(1) blur(0.8px)'}} />
            <div style={{position: 'absolute', inset: -10, opacity: 0.5, backgroundImage: 'radial-gradient(circle at center, #000 0%, #fff 78%)', backgroundSize: `${7 * u}px ${7 * u}px`, transform: 'rotate(22deg) scale(1.5)'}} />
          </div>) : null}
        {imageCaption ? <div style={{fontFamily: fontStack('Inter'), fontSize: 19 * u, fontWeight: 500, marginBottom: 18 * u, opacity: 0.8}}>{imageCaption}</div> : null}
        <div style={{display: 'grid', gridTemplateColumns: `repeat(${columns}, 1fr)`, gap: 26 * u}}>
          {Array.from({length: columns}, (_, c) => (
            <div key={c} style={{fontSize: 22 * u, lineHeight: 1.32, textAlign: 'justify'}}>
              {paras?.[c] ? paras[c] : <Greek lines={pull && c === 1 ? 4 : 9} seed={c * 17 + 1} h={7 * u} />}
              {pull && c === 1 ? <div style={{borderTop: `${3 * u}px solid ${ink}`, borderBottom: `${3 * u}px solid ${ink}`, padding: `${10 * u}px 0`, margin: `${10 * u}px 0`, fontWeight: 700, fontStyle: 'italic', fontSize: 28 * u, lineHeight: 1.15, textAlign: 'left'}}><Marked text={pull} highlight={highlight} at={Math.round(fps * 1.6)} color={marker} /></div> : null}
            </div>))}
        </div>
        <PaperTex id={`${id}-p`} amount={0.45} />
      </div>
    </AbsoluteFill>
  );
};

/**
 * Highlight the lines that matter in a real document: either a scan / screenshot (src + boxes) or a passage of text (text + highlight words).
 * props: src, boxes[{x,y,w,h}] (fractions of the picture), text, highlight[words], cite, interval(sec), push(zoom toward the first mark), marker, paper, ink, rotate, width(0..1), dimRest(bool)
 */
export const ArticleHighlight: React.FC<any> = ({src, boxes = [], text, highlight = [], cite, interval = 0.5, push = 1.12, marker = 'rgba(255,214,0,0.6)', paper = '#f3eee2', ink = '#1b1917', rotate = -1.5, width = 0.86, dimRest = false, durationInFrames, layerId}) => {
  const {frame, fps, W, H, u} = useG();
  const k = spr(frame, fps, 0, {damping: 16, stiffness: 120});
  const z = lerp(1, push, easeInOut(Math.min(frame / Math.max(durationInFrames - 1, 1), 1)));
  const b0 = boxes[0], ox = b0 ? (b0.x + b0.w / 2) * 100 : 50, oy = b0 ? (b0.y + b0.h / 2) * 100 : 45;
  const id = `ah-${String(layerId).replace(/[^a-zA-Z0-9]/g, '_')}`;
  const done = boxes.length ? prog(frame, fps * (0.5 + interval * boxes.length), 10) : 0;
  return (
    <AbsoluteFill style={{alignItems: 'center', justifyContent: 'center'}}>
      <div style={{width: W * width, position: 'relative', background: paper, boxShadow: `0 ${26 * u}px ${80 * u}px rgba(0,0,0,0.55)`, opacity: Math.min(1, k * 2.5), overflow: 'hidden',
        transform: `translateY(${(1 - k) * 80 * u}px) rotate(${rotate}deg) scale(${z})`, transformOrigin: `${ox}% ${oy}%`}}>
        {src ? (
          <div style={{position: 'relative'}}>
            <Img src={url(src)} style={{display: 'block', width: '100%'}} />
            {dimRest ? <div style={{position: 'absolute', inset: 0, background: `rgba(243,238,226,${0.5 * done})`}} /> : null}
            {boxes.map((b: any, i: number) => {
              const p = prog(frame, fps * (0.5 + i * interval), 11, easeOut);
              return <div key={i} style={{position: 'absolute', left: `${b.x * 100}%`, top: `${b.y * 100}%`, width: `${b.w * p * 100}%`, height: `${b.h * 100}%`, background: marker, mixBlendMode: 'multiply', borderRadius: 4 * u}} />;
            })}
          </div>
        ) : (
          <div style={{padding: `${48 * u}px ${46 * u}px`, fontFamily: SERIF, color: ink, fontSize: 46 * u, lineHeight: 1.42, fontWeight: 500}}>
            <Marked text={text ?? ''} highlight={highlight} at={Math.round(fps * 0.5)} color={marker} per={Math.max(2, Math.round(interval * fps * 0.3))} />
            {cite ? <div style={{fontFamily: fontStack('Inter'), fontSize: 22 * u, fontWeight: 600, letterSpacing: '0.1em', textTransform: 'uppercase', marginTop: 26 * u, opacity: 0.7}}>{cite}</div> : null}
            <PaperTex id={`${id}-p`} amount={0.4} />
          </div>
        )}
      </div>
    </AbsoluteFill>
  );
};

/**
 * Investigation board: photographs and notes pinned up one by one, joined by string as the connections are made.
 * props: items[{id, src | text, x, y (centre 0..1), w (fraction of width), rotate, label, kind(photo|note|clip)}], links[[idA, idB] | {from,to,label}], interval(sec), surface(dark|cork|paper), string, drift(0..1), title
 */
export const Board: React.FC<any> = ({items = [], links = [], interval = 0.55, surface = 'dark', string = '#c1121f', drift = 0.4, title, durationInFrames, layerId}) => {
  const {frame, fps, W, H, u, theme} = useG();
  const id = `bd-${String(layerId).replace(/[^a-zA-Z0-9]/g, '_')}`;
  const k = easeInOut(Math.min(frame / Math.max(durationInFrames - 1, 1), 1));
  const bg = surface === 'cork' ? '#8d6b45' : surface === 'paper' ? '#e9e1cf' : '#191816';
  const at = (i: number) => Math.round(fps * (0.25 + i * interval));
  const idx = (n: string) => items.findIndex((it: any) => it.id === n);
  return (
    <AbsoluteFill style={{background: bg, overflow: 'hidden'}}>
      {surface !== 'dark' ? <PaperTex id={`${id}-p`} amount={0.6} scale={surface === 'cork' ? 0.35 : 1} /> : <AbsoluteFill style={{background: 'radial-gradient(ellipse at 50% 40%, rgba(255,240,210,0.09), rgba(0,0,0,0.5) 85%)'}} />}
      <AbsoluteFill style={{transform: `scale(${1 + 0.06 * drift * k}) translate(${(k - 0.5) * -1.6 * drift}%, ${(k - 0.5) * -1.2 * drift}%)`}}>
        {title ? <div style={{position: 'absolute', left: W * 0.07, top: H * 0.085, fontFamily: fontStack(theme.fontMono), fontSize: 30 * u, fontWeight: 700, letterSpacing: '0.16em', textTransform: 'uppercase', color: surface === 'dark' ? 'rgba(255,255,255,0.75)' : 'rgba(20,18,16,0.8)'}}>{title}</div> : null}
        <svg width={W} height={H} style={{position: 'absolute', inset: 0}}>
          {links.map((l: any, i: number) => {
            const [a, b] = Array.isArray(l) ? l : [l.from, l.to];
            const ia = idx(a), ib = idx(b);
            if (ia < 0 || ib < 0) return null;
            const A = items[ia], B = items[ib], p = prog(frame, Math.max(at(ia), at(ib)) + 5, 12, easeOut);
            const x1 = A.x * W, y1 = (A.y - (A.w ?? 0.3) * 0.32 * (W / H)) * H, x2 = B.x * W, y2 = (B.y - (B.w ?? 0.3) * 0.32 * (W / H)) * H;
            const sag = Math.hypot(x2 - x1, y2 - y1) * 0.08;
            return <path key={i} d={`M${x1} ${y1} Q ${(x1 + x2) / 2} ${(y1 + y2) / 2 + sag} ${x2} ${y2}`} fill="none" stroke={string} strokeWidth={5 * u} strokeLinecap="round" pathLength={1} strokeDasharray={1} strokeDashoffset={1 - p} style={{filter: `drop-shadow(0 ${3 * u}px ${3 * u}px rgba(0,0,0,0.5))`}} />;
          })}
        </svg>
        {items.map((it: any, i: number) => {
          const s = spr(frame, fps, at(i), {damping: 12, stiffness: 190});
          const w = (it.w ?? 0.3) * W, note = it.kind === 'note' || (!it.src && it.kind !== 'clip');
          return (
            <div key={i} style={{position: 'absolute', left: it.x * W, top: it.y * H, width: w, transform: `translate(-50%, -50%) rotate(${(it.rotate ?? (rand(i * 3.3) - 0.5) * 9)}deg) scale(${lerp(1.5, 1, s)})`, opacity: Math.min(1, s * 3),
              background: note ? (it.color ?? '#f6e58d') : '#f4f1ea', padding: note ? `${22 * u}px ${18 * u}px` : `${10 * u}px ${10 * u}px ${it.label ? 8 * u : 10 * u}px`, boxShadow: `0 ${12 * u}px ${26 * u}px rgba(0,0,0,0.5)`}}>
              {it.src ? <Img src={url(it.src)} style={{display: 'block', width: '100%', aspectRatio: String(it.aspect ?? 1), objectFit: 'cover', filter: it.kind === 'clip' ? 'grayscale(1) contrast(1.3)' : 'grayscale(0.25) contrast(1.05)'}} /> : null}
              {it.text ? <div style={{fontFamily: HAND, fontSize: (it.size ?? 50) * u, lineHeight: 1, color: '#1b1917'}}>{it.text}</div> : null}
              {it.label ? <div style={{fontFamily: HAND, fontSize: 40 * u, lineHeight: 1, color: '#1b1917', textAlign: 'center', paddingTop: 6 * u}}>{it.label}</div> : null}
              <div style={{position: 'absolute', left: '50%', top: -8 * u, width: 22 * u, height: 22 * u, marginLeft: -11 * u, borderRadius: '50%', background: `radial-gradient(circle at 35% 30%, #ff8a8a, ${string} 60%, #5a0a10)`, boxShadow: `0 ${4 * u}px ${5 * u}px rgba(0,0,0,0.5)`}} />
            </div>);
        })}
      </AbsoluteFill>
    </AbsoluteFill>
  );
};

/**
 * Hand-drawn marks that draw themselves over the picture: circle, arrow, underline, bracket, box, cross, scribble. With boil the line re-wobbles like cel animation.
 * props: kind, target{x,y,w,h} (0..1 of the frame), from{x,y} (arrow tail), label, labelAt{x,y}, color, width(px), drawDur(sec), delay(sec), easing, boil(redraws per second, 0 = still), size(label px), seed
 */
export const Annotate: React.FC<any> = ({kind = 'circle', target = {x: 0.3, y: 0.4, w: 0.4, h: 0.12}, from, label, labelAt, color, width = 9, drawDur = 0.45, delay = 0, easing = 'cubic', boil = 6, size = 64, seed = 1}) => {
  const {frame, fps, W, H, u, theme} = useG();
  const c = color ?? theme.accent, sw = width * u;
  const s = seed + (boil ? Math.floor((frame * boil) / fps) : 0) * 1.7;
  const w = (i: number, a = 1) => (rand(s + i * 7.3) - 0.5) * 7 * u * a;                    // the wobble of a hand
  const X = target.x * W, Y = target.y * H, Tw = (target.w ?? 0) * W, Th = (target.h ?? 0) * H, cx = X + Tw / 2, cy = Y + Th / 2;
  const p = prog(frame, delay * fps, drawDur * fps, EASE[easing] ?? easeOut);
  const paths: string[] = [];
  if (kind === 'circle') {
    const rx = Tw / 2 + 18 * u, ry = Th / 2 + 16 * u, n = 26;
    paths.push('M' + Array.from({length: n + 4}, (_, i) => { const a = -2.3 + (i / n) * Math.PI * 2, g = 1 + (i / n) * 0.06; return `${(cx + Math.cos(a) * rx * g + w(i)).toFixed(1)} ${(cy + Math.sin(a) * ry * g + w(i + 40)).toFixed(1)}`; }).join(' L'));
  } else if (kind === 'underline') {
    paths.push(`M${X + w(1)} ${Y + Th + 10 * u + w(2)} Q ${cx} ${Y + Th + 26 * u + w(3, 2)} ${X + Tw + w(4)} ${Y + Th + 8 * u + w(5)}`);
    paths.push(`M${X + Tw * 0.12 + w(6)} ${Y + Th + 30 * u + w(7)} Q ${cx} ${Y + Th + 40 * u + w(8, 2)} ${X + Tw * 0.92 + w(9)} ${Y + Th + 26 * u + w(10)}`);
  } else if (kind === 'box') {
    const m = 12 * u;
    paths.push(`M${X - m + w(1)} ${Y - m + w(2)} L${X + Tw + m + w(3)} ${Y - m + w(4)} L${X + Tw + m + w(5)} ${Y + Th + m + w(6)} L${X - m + w(7)} ${Y + Th + m + w(8)} L${X - m + w(9)} ${Y - m * 1.6 + w(10)}`);
  } else if (kind === 'bracket') {
    const m = 22 * u;
    paths.push(`M${X + w(1)} ${Y - m} L${X - m + w(2)} ${Y - m + w(3)} L${X - m + w(4)} ${Y + Th + m + w(5)} L${X + w(6)} ${Y + Th + m}`);
    paths.push(`M${X + Tw + w(7)} ${Y - m} L${X + Tw + m + w(8)} ${Y - m + w(9)} L${X + Tw + m + w(10)} ${Y + Th + m + w(11)} L${X + Tw + w(12)} ${Y + Th + m}`);
  } else if (kind === 'cross') {
    paths.push(`M${X + w(1)} ${Y + w(2)} L${X + Tw + w(3)} ${Y + Th + w(4)}`, `M${X + Tw + w(5)} ${Y + w(6)} L${X + w(7)} ${Y + Th + w(8)}`);
  } else if (kind === 'scribble') {
    const n = Math.max(4, Math.round(Tw / (26 * u)));
    paths.push('M' + Array.from({length: n * 2 + 1}, (_, i) => `${(X + (i / (n * 2)) * Tw + w(i)).toFixed(1)} ${(i % 2 ? Y + w(i + 30) : Y + Th + w(i + 60)).toFixed(1)}`).join(' L'));
  } else {                                                                                   // arrow
    const fx = (from?.x ?? target.x - 0.22) * W, fy = (from?.y ?? target.y - 0.16) * H;
    const ang = Math.atan2(cy - fy, cx - fx), rr = Math.min(Tw, Th) / 2 + 22 * u, ex = cx - Math.cos(ang) * rr, ey = cy - Math.sin(ang) * rr;
    const mx = (fx + ex) / 2 - Math.sin(ang) * 70 * u + w(1, 2), my = (fy + ey) / 2 + Math.cos(ang) * 70 * u + w(2, 2);
    const ta = Math.atan2(ey - my, ex - mx), hl = 46 * u;
    paths.push(`M${fx + w(3)} ${fy + w(4)} Q ${mx} ${my} ${ex} ${ey}`);
    paths.push(`M${ex - Math.cos(ta - 0.5) * hl + w(5)} ${ey - Math.sin(ta - 0.5) * hl + w(6)} L${ex} ${ey} L${ex - Math.cos(ta + 0.5) * hl + w(7)} ${ey - Math.sin(ta + 0.5) * hl + w(8)}`);
  }
  const each = 1 / paths.length;
  const la = labelAt ?? (kind === 'arrow' ? {x: (from?.x ?? target.x - 0.22), y: (from?.y ?? target.y - 0.16) - 0.045} : {x: target.x + (target.w ?? 0) / 2, y: target.y + (target.h ?? 0) + 0.05});
  const lk = prog(frame, (delay + drawDur * 0.7) * fps, 8, easeOutBack);
  return (
    <AbsoluteFill>
      <svg width={W} height={H} style={{position: 'absolute', inset: 0, filter: `drop-shadow(0 ${3 * u}px ${4 * u}px rgba(0,0,0,0.45))`}}>
        {paths.map((d, i) => { const q = Math.min(1, Math.max(0, (p - i * each) / each)); return <path key={i} d={d} fill="none" stroke={c} strokeWidth={sw} strokeLinecap="round" strokeLinejoin="round" pathLength={1} strokeDasharray={1} strokeDashoffset={1 - q} opacity={q > 0 ? 1 : 0} />; })}
      </svg>
      {label ? <div style={{position: 'absolute', left: la.x * W, top: la.y * H, transform: `translate(-50%, -50%) rotate(-3deg) scale(${lk})`, opacity: Math.min(1, lk), fontFamily: HAND, fontSize: size * u, lineHeight: 0.95, color: c, textAlign: 'center', whiteSpace: 'pre', textShadow: `0 ${3 * u}px ${8 * u}px rgba(0,0,0,0.6)`}}>{label}</div> : null}
    </AbsoluteFill>
  );
};

/**
 * Freeze-frame explanation: stop a video on one frame, give it a beat (flash, slow push, drained colour) and leave room for a label or Annotate layers.
 * props: src, time(sec in the source), fit, focus{x,y}, zoom(to), desaturate(0..1), dim, flash(0..1), tint, frame{x,y,w,h}, label, sub, labelPos(top|bottom), credit
 */
export const FreezeFrame: React.FC<any> = ({src, time = 0, fit = 'cover', focus, zoom = 1.1, desaturate = 0.7, dim = 0.15, flash = 0.7, tint, frame: fr, label, sub, labelPos = 'bottom', credit, durationInFrames}) => {
  const g = useG();
  const {frame, fps, W, H, u, theme} = g;
  const k = easeOutExpo(Math.min(frame / Math.max(durationInFrames - 1, 1), 1)), a = prog(frame, 0, 8, easeOut);
  const lk = spr(frame, fps, 6);
  return (
    <AbsoluteFill>
      <div style={{...box(fr, W, H), overflow: 'hidden', background: '#000'}}>
        <Freeze frame={Math.round(time * fps)}>
          <OffthreadVideo src={url(src)} muted style={{width: '100%', height: '100%', objectFit: fit, objectPosition: focus ? `${focus.x * 100}% ${focus.y * 100}%` : undefined, transform: `scale(${lerp(1, zoom, k)})`, transformOrigin: focus ? `${focus.x * 100}% ${focus.y * 100}%` : undefined,
            filter: `saturate(${1 - desaturate * a}) contrast(${1 + 0.12 * a})`}} />
        </Freeze>
        {tint ? <AbsoluteFill style={{background: tint, mixBlendMode: 'multiply', opacity: a}} /> : null}
        {dim ? <AbsoluteFill style={{background: `rgba(0,0,0,${dim * a})`}} /> : null}
        {flash ? <AbsoluteFill style={{background: '#fff', opacity: interpolate(frame, [0, 1, 7], [flash, flash * 0.6, 0], clamp)}} /> : null}
      </div>
      {label ? (
        <div style={{...region(labelPos === 'top' ? 'top' : 'lower-third', g), display: 'flex', flexDirection: 'column', alignItems: 'flex-start', justifyContent: 'center', transform: `translateY(${(1 - lk) * 40 * u}px)`, opacity: Math.min(1, lk * 2)}}>
          <div style={{background: theme.accent, color: '#111', fontFamily: fontStack(theme.fontHeading), fontWeight: 800, fontSize: 58 * u, lineHeight: 1.05, padding: `${8 * u}px ${20 * u}px`}}>{label}</div>
          {sub ? <div style={{background: 'rgba(0,0,0,0.78)', color: '#fff', fontFamily: fontStack(theme.fontBody), fontWeight: 500, fontSize: 34 * u, padding: `${8 * u}px ${20 * u}px`, marginTop: 6 * u}}>{sub}</div> : null}
        </div>) : null}
      <Credit text={credit} />
    </AbsoluteFill>
  );
};

/**
 * Split screen: two to four pictures or clips side by side to compare or to show things happening at once.
 * props: panes[{src, startFrom, playbackRate, focus{x,y}, label, dim}], layout(cols|rows|grid), gap(px), divider(colour), enter(slide|wipe|none), stagger(frames), labelSize
 */
export const SplitScreen: React.FC<any> = ({panes = [], layout, gap = 8, divider = '#000', enter = 'slide', stagger = 4, labelSize = 40}) => {
  const {frame, fps, W, H, u, theme} = useG();
  const n = panes.length, lay = layout ?? (n === 4 ? 'grid' : H > W ? 'rows' : 'cols');
  const cols = lay === 'grid' ? 2 : lay === 'cols' ? n : 1, rows = Math.ceil(n / cols), g = gap * u;
  return (
    <AbsoluteFill style={{background: divider}}>
      {panes.map((p: any, i: number) => {
        const c = i % cols, r = Math.floor(i / cols), k = enter === 'none' ? 1 : spr(frame, fps, i * stagger, {damping: 17, stiffness: 150});
        const w = (W - g * (cols - 1)) / cols, h = (H - g * (rows - 1)) / rows;
        const dir = lay === 'rows' ? (i % 2 ? 1 : -1) : 0, dirY = lay === 'rows' ? 0 : i % 2 ? 1 : -1;
        const style: React.CSSProperties = {position: 'absolute', inset: 0, width: '100%', height: '100%', objectFit: 'cover', objectPosition: p.focus ? `${p.focus.x * 100}% ${p.focus.y * 100}%` : undefined};
        return (
          <div key={i} style={{position: 'absolute', left: c * (w + g), top: r * (h + g), width: w, height: h, overflow: 'hidden', background: '#000',
            transform: enter === 'slide' ? `translate(${(1 - k) * dir * W}px, ${(1 - k) * dirY * H}px)` : undefined, clipPath: enter === 'wipe' ? `inset(0 ${(1 - k) * 100}% 0 0)` : undefined}}>
            {isVideo(p.src) ? <OffthreadVideo src={url(p.src)} muted trimBefore={Math.round((p.startFrom ?? 0) * fps)} playbackRate={p.playbackRate ?? 1} style={style} /> : <Img src={url(p.src)} style={{...style, transform: `scale(${1.03 + 0.05 * Math.min(frame / (fps * 4), 1)})`}} />}
            {p.dim ? <AbsoluteFill style={{background: `rgba(0,0,0,${p.dim})`}} /> : null}
            {p.label ? <div style={{position: 'absolute', left: 22 * u, bottom: 22 * u, background: 'rgba(0,0,0,0.72)', color: '#fff', fontFamily: fontStack(theme.fontHeading), fontWeight: 700, fontSize: labelSize * u, padding: `${6 * u}px ${16 * u}px`, borderLeft: `${6 * u}px solid ${theme.accent}`}}>{p.label}</div> : null}
          </div>);
      })}
    </AbsoluteFill>
  );
};
