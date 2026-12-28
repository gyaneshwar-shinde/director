import React from 'react';
import {AbsoluteFill, Easing, Freeze, useCurrentFrame, useVideoConfig} from 'remotion';
import {easeOut, easeOutBack, easeOutExpo, rand} from '../lib/anim';
import {Grade, GradeFilter, isNeutral} from '../lib/grade';

/** Easing names an effect may ask for (registry/effects.json: "easing"). */
export const EASE: Record<string, (t: number) => number> = {linear: (t) => t, cubic: easeOut, expo: easeOutExpo, back: easeOutBack, in: Easing.in(Easing.cubic), inout: Easing.inOut(Easing.cubic)};
const easeIn = Easing.in(Easing.cubic);

// selective colour: how strongly a pixel belongs to the colour that is kept (weights on R, G, B)
const KEEP: Record<string, number[]> = {red: [5, -10, -1, -0.1], green: [-3.5, 5, -3, -0.05], blue: [-3, -3, 5, -0.05], yellow: [2.5, 2.5, -6, -0.6], orange: [4, -1.2, -4.5, -0.35], teal: [-5, 2.5, 2.5, -0.1]};

const Glow: React.FC<{id: string; amount: number; radius: number; tint: number[]; threshold: number}> = ({id, amount, radius, tint, threshold}) => {
  const k = 4 * amount, row = (c: number) => `${0.3 * k * c} ${0.59 * k * c} ${0.11 * k * c} 0 ${-k * threshold * c}`;
  return (
    <filter id={id} colorInterpolationFilters="sRGB" x="0" y="0" width="100%" height="100%">
      <feColorMatrix in="SourceGraphic" type="matrix" values={`${row(tint[0])} ${row(tint[1])} ${row(tint[2])} 0 0 0 1 0`} result="hi" />
      <feGaussianBlur in="hi" stdDeviation={radius} result="glow" />
      <feBlend in="glow" in2="SourceGraphic" mode="screen" />
    </filter>);
};

/**
 * Everything that treats the whole picture (not the captions): the film look that runs for the entire video, and timed effects around cuts.
 * fx: grade (the look's colour), halation, bloom, weave, chroma, selective{keep,amount}, scanlines, noise, dust, flicker, gate — all 0..1.
 * events: [{type, from, frames, intensity 0..1, direction, easing, x, y}] with type snapzoom | crashzoom | whip | rgbsplit | glitch | shake | frameskip.
 */
export const PictureFx: React.FC<{fx: any; events: any[]; children: React.ReactNode}> = ({fx = {}, events = [], children}) => {
  const frame = useCurrentFrame();
  const {width: W, height: H, fps} = useVideoConfig();
  const u = Math.min(W, H) / 1080;
  const live = events.filter((e) => frame >= e.from && frame < e.from + e.frames);
  const look = ['halation', 'bloom', 'weave', 'chroma', 'selective', 'scanlines', 'noise', 'dust', 'flicker', 'gate'].some((k) => fx[k]) || !isNeutral(fx.grade);
  if (!look && !live.length) return <>{children}</>;

  let tx = 0, ty = 0, rot = 0, scale = 1, blur = 0, bx = 0, by = 0, chroma = (fx.chroma ?? 0) * 5 * u, glitch = 0, step = 1, origin = '50% 45%';
  if (fx.weave) {
    tx += (rand(frame * 1.3) - 0.5) * 3 * fx.weave * u; ty += (rand(frame * 2.1 + 9) - 0.5) * 2.2 * fx.weave * u;
    rot += (rand(frame * 0.7 + 3) - 0.5) * 0.06 * fx.weave; scale *= 1 + 0.006 * fx.weave;
  }
  for (const e of live) {
    const n = frame - e.from, p = n / Math.max(e.frames, 1), I = e.intensity ?? 0.5, ez = EASE[e.easing] ?? easeOutExpo;
    const through = p < 0.5 ? easeIn(p * 2) : 1 - easeOutExpo(p * 2 - 1);          // rises into the cut at the midpoint, settles after it
    if (e.type === 'snapzoom') { scale *= 1 + 0.3 * I * ez(Math.min(n / Math.max(e.attack ?? 4, 1), 1)); origin = `${(e.x ?? 0.5) * 100}% ${(e.y ?? 0.45) * 100}%`; }
    if (e.type === 'crashzoom') { scale *= 1 + 0.9 * I * through; blur += 14 * I * through * u; origin = `${(e.x ?? 0.5) * 100}% ${(e.y ?? 0.45) * 100}%`; }
    if (e.type === 'whip') {
      const d = e.direction ?? 'left', s = (d === 'left' || d === 'up' ? -1 : 1) * (p < 0.5 ? 1 : -1) * through;
      scale *= 1 + 0.9 * I * through;
      if (d === 'up' || d === 'down') { ty += s * H * 0.4 * I; by += 150 * I * through * u; } else { tx += s * W * 0.4 * I; bx += 150 * I * through * u; }
    }
    if (e.type === 'rgbsplit') chroma += 26 * I * (1 - ez(p)) * u;
    if (e.type === 'glitch') { const on = rand(Math.floor(frame / 2) * 7.3 + (e.seed ?? 1)) > 0.3; glitch = Math.max(glitch, on ? I * (0.45 + 0.55 * rand(frame * 3.1)) : 0); chroma += (on ? 12 : 3) * I * u; }
    if (e.type === 'shake') { const a = 26 * I * u * Math.exp(-n / (fps * 0.2)); tx += a * Math.sin(frame * 2.9); ty += a * Math.cos(frame * 3.7); scale *= 1 + a * 0.002; }
    if (e.type === 'frameskip') step = Math.max(step, Math.round(2 + 4 * I));
  }
  if (chroma) scale *= 1 + (2 * chroma) / W;                                         // hide the fringe that the channel shift leaves at the frame edge

  const gseed = Math.floor(frame / 2), sel = fx.selective ? KEEP[fx.selective.keep ?? 'red'] ?? KEEP.red : null, sa = fx.selective?.amount ?? 1;
  const chain = [!isNeutral(fx.grade) && 'url(#fx-look)', sel && 'url(#fx-sel)', chroma > 0.05 && 'url(#fx-chroma)', fx.halation && 'url(#fx-hal)', fx.bloom && 'url(#fx-bloom)',
    glitch > 0 && 'url(#fx-glitch)', (bx || by) && 'url(#fx-mblur)', blur > 0.2 && `blur(${blur}px)`].filter(Boolean).join(' ');
  const moved = tx || ty || rot || scale !== 1;
  const body = step > 1 ? <Freeze frame={Math.floor(frame / step) * step}>{children}</Freeze> : children;
  const speck = (i: number) => ({x: rand(frame * 1.7 + i * 13) * W, y: rand(frame * 2.3 + i * 7) * H, r: (1 + rand(frame + i) * 3.5) * u});

  return (
    <AbsoluteFill>
      {!isNeutral(fx.grade) ? <GradeFilter id="fx-look" grade={fx.grade as Grade} /> : null}
      <svg width="0" height="0" style={{position: 'absolute'}}>
        {sel ? (
          <filter id="fx-sel" colorInterpolationFilters="sRGB" x="0" y="0" width="100%" height="100%">
            <feColorMatrix in="SourceGraphic" type="saturate" values={String(1 - sa)} result="g" />
            <feColorMatrix in="SourceGraphic" type="matrix" values={`1 0 0 0 0 0 1 0 0 0 0 0 1 0 0 ${sel[0]} ${sel[1]} ${sel[2]} 0 ${sel[3]}`} result="k" />
            <feComposite in="k" in2="g" operator="over" />
          </filter>) : null}
        {chroma > 0.05 ? (
          <filter id="fx-chroma" colorInterpolationFilters="sRGB" x="0" y="0" width="100%" height="100%">
            <feColorMatrix in="SourceGraphic" type="matrix" values="1 0 0 0 0 0 0 0 0 0 0 0 0 0 0 0 0 0 1 0" result="r" /><feOffset in="r" dx={chroma} result="r2" />
            <feColorMatrix in="SourceGraphic" type="matrix" values="0 0 0 0 0 0 1 0 0 0 0 0 0 0 0 0 0 0 1 0" result="g" />
            <feColorMatrix in="SourceGraphic" type="matrix" values="0 0 0 0 0 0 0 0 0 0 0 0 1 0 0 0 0 0 1 0" result="b" /><feOffset in="b" dx={-chroma} result="b2" />
            <feBlend in="r2" in2="g" mode="screen" result="rg" /><feBlend in="rg" in2="b2" mode="screen" />
          </filter>) : null}
        {fx.halation ? <Glow id="fx-hal" amount={fx.halation} radius={14 * u} tint={[1, 0.26, 0.1]} threshold={0.7} /> : null}
        {fx.bloom ? <Glow id="fx-bloom" amount={fx.bloom * 0.8} radius={34 * u} tint={[1, 0.97, 0.92]} threshold={0.72} /> : null}
        {glitch > 0 ? (
          <filter id="fx-glitch" colorInterpolationFilters="sRGB" x="0" y="0" width="100%" height="100%">
            <feTurbulence type="fractalNoise" baseFrequency={`0.00001 ${0.012 + 0.03 * rand(gseed)}`} numOctaves="1" seed={gseed % 97} result="n" />
            <feComponentTransfer in="n" result="n2"><feFuncR type="discrete" tableValues="0.5 0.5 0.5 0.5 0.2 0.5 0.84 0.5 0.34 0.5 0.5 0.5" /><feFuncG type="discrete" tableValues="0.5" /></feComponentTransfer>
            <feDisplacementMap in="SourceGraphic" in2="n2" scale={glitch * 240 * u} xChannelSelector="R" yChannelSelector="G" result="torn" />
            <feMerge><feMergeNode in="SourceGraphic" /><feMergeNode in="torn" /></feMerge>
          </filter>) : null}
        {bx || by ? <filter id="fx-mblur" x="-10%" y="-10%" width="120%" height="120%"><feGaussianBlur stdDeviation={`${bx} ${by}`} /></filter> : null}
      </svg>
      <AbsoluteFill style={{transform: moved ? `translate(${tx}px, ${ty}px) rotate(${rot}deg) scale(${scale})` : undefined, transformOrigin: origin, filter: chain || undefined}}>{body}</AbsoluteFill>
      {fx.scanlines ? (
        <AbsoluteFill style={{pointerEvents: 'none'}}>
          <AbsoluteFill style={{backgroundImage: `repeating-linear-gradient(rgba(0,0,0,0) 0 ${2 * u}px, rgba(0,0,0,${0.32 * fx.scanlines}) ${2 * u}px ${4 * u}px)`}} />
          <div style={{position: 'absolute', left: 0, right: 0, top: ((frame * 7 * u) % (H * 1.25)) - H * 0.12, height: 46 * u, background: `linear-gradient(rgba(255,255,255,0), rgba(255,255,255,${0.13 * fx.scanlines}), rgba(255,255,255,0))`, filter: `blur(${2 * u}px)`}} />
        </AbsoluteFill>) : null}
      {fx.noise ? (
        <AbsoluteFill style={{opacity: 0.5 * fx.noise, mixBlendMode: 'overlay', pointerEvents: 'none'}}>
          <svg width="100%" height="100%"><filter id="fx-noise"><feTurbulence type="fractalNoise" baseFrequency="0.55 0.9" numOctaves="2" seed={frame % 11} /></filter><rect width="100%" height="100%" filter="url(#fx-noise)" /></svg>
        </AbsoluteFill>) : null}
      {fx.dust ? (
        <svg width={W} height={H} style={{position: 'absolute', inset: 0, pointerEvents: 'none', opacity: 0.75 * fx.dust}}>
          {Array.from({length: 5}, (_, i) => rand(frame * 0.9 + i * 31) < 0.45 ? <circle key={i} cx={speck(i).x} cy={speck(i).y} r={speck(i).r} fill="#1a120a" /> : null)}
          {rand(Math.floor(frame / 3) * 5.1) < 0.4 ? <line x1={rand(Math.floor(frame / 3)) * W} x2={rand(Math.floor(frame / 3)) * W + 3 * u} y1={0} y2={H} stroke="#f4ead8" strokeOpacity={0.35} strokeWidth={1.2 * u} /> : null}
        </svg>) : null}
      {fx.flicker ? <AbsoluteFill style={{background: '#000', opacity: 0.05 * fx.flicker * rand(frame * 1.9), pointerEvents: 'none'}} /> : null}
      {fx.gate ? <AbsoluteFill style={{boxShadow: `inset 0 0 ${70 * u * fx.gate}px ${26 * u * fx.gate}px rgba(8,5,2,0.92)`, borderRadius: 46 * u * fx.gate, pointerEvents: 'none'}} /> : null}
    </AbsoluteFill>
  );
};
