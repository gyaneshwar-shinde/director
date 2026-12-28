import React from 'react';
import {AbsoluteFill, OffthreadVideo, Sequence, staticFile} from 'remotion';
import {easeOut, easeOutBack, easeOutExpo, lerp, prog, rand} from '../lib/anim';
import {useG} from '../lib/ctx';
import {fontStack} from '../lib/fonts';
import {GradeFilter} from '../lib/grade';

/** One editorial scene: a background, a virtual camera, and elements at different depths. Coordinates are px on a 1080x1920 canvas; times are seconds from the scene start. */
const FONT: any = {sans: ['Inter', 600, -0.045], bold: ['Inter', 900, -0.055], anton: ['Anton', 400, 0], mono: ['JetBrains Mono', 500, -0.02], script: ['Reenie Beanie', 400, 0], serif: ['Playfair Display', 700, -0.03]};
const C: any = {red: '#E0162B', deep: '#A80F20', white: '#FFFFFF', ink: '#15110F', yellow: '#FFD21F', cream: '#F3EADB'};
const col = (c: string) => C[c] ?? c;

const Defs: React.FC<{id: string}> = ({id}) => {
  const duo = (n: string, d: number[], l: number[]) => (
    <filter id={`${id}-${n}`} colorInterpolationFilters="sRGB" x="0" y="0" width="100%" height="100%">
      <feColorMatrix type="matrix" values="1.15 .35 .1 0 -.22 1.15 .35 .1 0 -.22 1.15 .35 .1 0 -.22 0 0 0 1 0" />
      <feComponentTransfer>
        <feFuncR type="table" tableValues={`${d[0]} ${l[0]}`} /><feFuncG type="table" tableValues={`${d[1]} ${l[1]}`} /><feFuncB type="table" tableValues={`${d[2]} ${l[2]}`} />
      </feComponentTransfer>
    </filter>);
  return (
    <svg width="0" height="0" style={{position: 'absolute'}}>
      {duo('blue', [0.02, 0.04, 0.3], [0.62, 0.74, 1])}
      {duo('red', [0.07, 0, 0.02], [1, 0.14, 0.2])}
      <filter id={`${id}-lift`} colorInterpolationFilters="sRGB" x="0" y="0" width="100%" height="100%">
        <feComponentTransfer>{['R', 'G', 'B'].map((k) => React.createElement(`feFunc${k}`, {key: k, type: 'gamma', exponent: 0.68, amplitude: 1.12, offset: -0.045}))}</feComponentTransfer>
        <feColorMatrix type="saturate" values="1.12" />
      </filter>
      <filter id={`${id}-print`} colorInterpolationFilters="sRGB" x="0" y="0" width="100%" height="100%">
        <feColorMatrix type="saturate" values="0" />
        <feComponentTransfer>{['R', 'G', 'B'].map((k) => React.createElement(`feFunc${k}`, {key: k, type: 'table', tableValues: '0.03 0.3 0.62 0.84 0.95 1'}))}</feComponentTransfer>
      </filter>
      <filter id={`${id}-white`} x="0" y="0" width="100%" height="100%"><feColorMatrix type="matrix" values="0 0 0 0 1 0 0 0 0 1 0 0 0 0 1 0 0 0 1 0" /></filter>
      <filter id={`${id}-black`} x="0" y="0" width="100%" height="100%"><feColorMatrix type="matrix" values="0 0 0 0 .04 0 0 0 0 .03 0 0 0 0 .03 0 0 0 1 0" /></filter>
      {[['oW', '#fff'], ['oR', C.red]].map(([n, c]) => (
        <filter key={n} id={`${id}-${n}`} x="0" y="0" width="100%" height="100%">
          <feMorphology in="SourceAlpha" operator="dilate" radius="5" result="d" /><feGaussianBlur in="d" stdDeviation="0.8" result="b" /><feFlood floodColor={c} /><feComposite in2="b" operator="in" result="o" />
          <feMerge><feMergeNode in="o" /><feMergeNode in="SourceGraphic" /></feMerge>
        </filter>))}
      <filter id={`${id}-paper`} x="0" y="0" width="100%" height="100%">
        <feTurbulence type="fractalNoise" baseFrequency="0.012 0.018" numOctaves="5" seed="7" result="n" /><feColorMatrix type="matrix" values="0 0 0 0 .32 0 0 0 0 .23 0 0 0 0 .14 0 0 0 1.5 -.62" />
      </filter>
    </svg>);
};

const GOLD = {exposure: -0.2, contrast: 1.3, saturation: 1.14, temperature: 0.05};
const modeFilter = (m: string | undefined, id: string) => ({neg: 'invert(1) grayscale(1) contrast(1.35)', bw: 'grayscale(1) contrast(1.4) brightness(.95)', gold: `url(#${id}-gold)`, blue: `url(#${id}-blue)`, red: `url(#${id}-red)`,
  lift: `url(#${id}-lift)`, print: `url(#${id}-print)`, white: `url(#${id}-white)`, black: `url(#${id}-black)`} as any)[m ?? ''];

/** Video cropped by a window: cx, cy = centre (0..1 of the source), z = zoom over cover. ar = source aspect. */
const Clip: React.FC<any> = ({src, from = 0, rate = 1, c = [0.5, 0.5, 1], c2, w, h, mode, id, dur}) => {
  const {frame, fps} = useG();
  const k = Math.min(frame / Math.max(dur - 1, 1), 1);
  const d = c2 ?? [c[0], c[1], c[2] * 1.06];
  const [x, y, z] = [0, 1, 2].map((i) => lerp(c[i], d[i], k));
  const ar = /wide/.test(src) ? 16 / 9 : 9 / 16;
  const H = Math.max(h, w / ar) * z, W = H * ar;
  const L = Math.min(0, Math.max(w - W, w / 2 - x * W)), T = Math.min(0, Math.max(h - H, h / 2 - y * H));
  return <OffthreadVideo muted src={staticFile(src)} trimBefore={Math.round(from * fps)} playbackRate={rate} style={{position: 'absolute', left: L, top: T, width: W, height: H, maxWidth: 'none', filter: modeFilter(mode, id)}} />;
};

const Txt: React.FC<any> = ({e, dur}) => {
  const {frame} = useG();
  const [ff, fw, tr] = FONT[e.font ?? 'sans'];
  const m = e.mode ?? 'blur', p = prog(frame, 0, m === 'slam' ? 6 : 5, easeOutExpo), out = e.out ? 1 - prog(frame, dur - 5, 4) : 1;
  const st: React.CSSProperties = {fontFamily: fontStack(ff), fontWeight: fw, fontSize: e.size, letterSpacing: `${e.ls ?? tr}em`, lineHeight: e.lh ?? 0.98, color: col(e.color ?? 'white'), whiteSpace: 'pre', fontStyle: e.font === 'serif' ? 'italic' : undefined,
    textShadow: e.glow ? `0 0 ${e.glow}px ${col(e.color ?? 'white')}, 0 0 ${e.glow * 2.4}px ${col(e.color ?? 'white')}88` : e.sh ? '0 3px 18px rgba(0,0,0,.55)' : undefined, WebkitTextStroke: e.stroke ? `${e.stroke}px ${col(e.color ?? 'white')}` : undefined};
  if (e.stroke) st.color = 'transparent';
  if (e.chip) Object.assign(st, {background: 'rgba(20,18,17,.72)', padding: '10px 20px 12px', borderRadius: 10});
  if (e.upright) st.fontStyle = 'normal';
  let inner: any = e.t, op = 1, tf = '', fl = '';
  if (m === 'blur') { op = p; fl = `blur(${(1 - p) * 16}px)`; tf = `translateY(${(1 - p) * 14}px)`; }
  if (m === 'slam') { op = Math.min(1, p * 1.4); fl = `blur(${(1 - p) * 26}px)`; tf = `scale(${lerp(1.55, 1, p)})`; }
  if (m === 'type') { const n = Math.floor(frame * (e.cps ?? 1)) + 1; inner = <>{e.t.slice(0, n)}<span style={{opacity: 0}}>{e.t.slice(n)}</span></>; }
  if (m === 'box' && frame < 4) { st.background = col(e.color ?? 'white'); st.clipPath = `inset(6% ${100 - (frame + 1) * 25}% 6% 0)`; st.textShadow = undefined; }
  if (m === 'rise') tf = `translateY(${(1 - p) * 105}%)`;
  const ax = e.align === 'l' ? '0' : e.align === 'r' ? '-100%' : '-50%';
  const grow = e.grow ? lerp(1, e.grow, frame / Math.max(dur, 1)) : 1;
  return <div style={{position: 'absolute', left: e.x, top: e.y, transform: `translate(${ax}, -50%) rotate(${e.rot ?? 0}deg) scale(${grow})`, overflow: m === 'rise' ? 'hidden' : undefined, opacity: out * op}}>
    <div style={{...st, transform: tf, filter: fl || undefined}}>{inner}</div></div>;
};

const Cut: React.FC<any> = ({e, id, dur}) => {
  const {frame, fps} = useG();
  const mode = frame < (e.fill ?? 0) ? 'white' : e.mode;
  const s = lerp(e.s ?? 1, e.s2 ?? e.s ?? 1, frame / Math.max(dur, 1));
  const reveal = e.reveal ? prog(frame, 0, 6, easeOutExpo) : 1;
  return <div style={{position: 'absolute', left: e.x ?? 0, top: e.y ?? 0, width: 1080, height: 1920, transform: `scale(${s})`, transformOrigin: e.o ?? '50% 60%', filter: e.outline ? `url(#${id}-${e.outline === 'red' ? 'oR' : 'oW'})` : undefined, clipPath: reveal < 1 ? `inset(${(1 - reveal) * 100}% 0 0 0)` : undefined}}>
    <OffthreadVideo transparent muted src={staticFile(e.src)} trimBefore={Math.round((e.from ?? 0) * fps)} playbackRate={e.rate ?? 1} style={{width: 1080, height: 1920, filter: modeFilter(mode, id)}} /></div>;
};

const Card: React.FC<any> = ({e, id, dur}) => {
  const {frame} = useG();
  const p = prog(frame, 0, 9, easeOutBack), k = frame / Math.max(dur, 1), pad = e.pol ? 22 : 0, foot = e.pol ? 96 : 0;
  const [dx, dy] = e.dir ?? [0, 500];
  return <div style={{position: 'absolute', left: e.x - e.w / 2, top: e.y - e.h / 2, width: e.w, height: e.h, transform: `translate(${(1 - p) * dx}px, ${(1 - p) * dy}px) rotate(${lerp((e.rot?.[0] ?? 0) + (1 - p) * 9, e.rot?.[1] ?? 0, k)}deg)`, filter: p < 0.9 ? `blur(${(1 - p) * 10}px)` : undefined,
    background: e.pol ? '#F6F2EA' : undefined, boxShadow: '0 26px 60px rgba(20,0,0,.42)', opacity: Math.min(1, p * 3)}}>
    <div style={{position: 'absolute', left: pad, top: pad, width: e.w - 2 * pad, height: e.h - 2 * pad - foot, overflow: 'hidden', background: '#000'}}><Clip {...e} w={e.w - 2 * pad} h={e.h - 2 * pad - foot} id={id} dur={dur} /></div>
    {e.cap ? <div style={{position: 'absolute', left: 0, right: 0, bottom: 14, textAlign: 'center', fontFamily: fontStack('Reenie Beanie'), fontSize: 74, lineHeight: 1, color: '#2A2320'}}>{e.cap}</div> : null}
    {e.tape ? <div style={{position: 'absolute', left: '50%', top: -26, width: 170, height: 52, marginLeft: -85, background: 'rgba(238,222,184,.86)', transform: 'rotate(-3deg)', boxShadow: '0 2px 6px rgba(0,0,0,.2)'}} /> : null}
  </div>;
};

const jag = (seed: number, n = 14, d = 9) => {
  const t = Array.from({length: n + 1}, (_, i) => `${(i / n) * 100}% ${rand(seed + i) * d}%`), b = Array.from({length: n + 1}, (_, i) => `${100 - (i / n) * 100}% ${100 - rand(seed + 50 + i) * d}%`);
  return `polygon(${[...t, ...b].join(',')})`;
};
const Label: React.FC<any> = ({e, dur}) => {
  const {frame} = useG();
  const p = prog(frame, 0, 5, easeOutExpo), n = Math.floor(frame * 1.4) + 1, [ff, fw, tr] = FONT[e.font ?? 'serif'];
  return <div style={{position: 'absolute', left: e.x, top: e.y, transform: `translate(-50%,-50%) rotate(${e.rot ?? 0}deg)`, filter: 'drop-shadow(0 10px 14px rgba(30,15,0,.4))'}}>
    <div style={{clipPath: jag(e.seed ?? 3), background: col(e.bg ?? 'yellow'), padding: `${e.size * 0.2}px ${e.size * 0.42}px`, transform: `scaleX(${p})`, transformOrigin: '0 50%'}}>
      <div style={{fontFamily: fontStack(ff), fontWeight: fw === 700 ? 900 : fw, fontSize: e.size, letterSpacing: `${tr}em`, lineHeight: 1.05, color: col(e.color ?? 'ink'), whiteSpace: 'pre', textTransform: 'uppercase'}}>{e.t.slice(0, n)}<span style={{opacity: 0}}>{e.t.slice(n)}</span></div></div></div>;
};

const Scrib: React.FC<any> = ({e}) => {
  const {frame} = useG();
  const p = prog(frame, 0, e.d ?? 9, easeOut), w = e.w, h = e.h;
  const d = e.kind === 'under' ? `M4 ${h * 0.6} C ${w * 0.3} ${h * 0.1}, ${w * 0.6} ${h}, ${w - 4} ${h * 0.35}` : e.kind === 'x' ? `M6 6 L ${w - 6} ${h - 6} M ${w - 8} 10 L 10 ${h - 8}`
    : `M ${w * 0.72} ${h * 0.06} C ${w * 0.2} ${-h * 0.06}, ${-w * 0.06} ${h * 0.35}, ${w * 0.08} ${h * 0.7} C ${w * 0.25} ${h * 1.08}, ${w * 0.95} ${h * 1.02}, ${w * 0.97} ${h * 0.45} C ${w * 0.97} ${h * 0.1}, ${w * 0.5} ${-h * 0.04}, ${w * 0.24} ${h * 0.12}`;
  return <svg style={{position: 'absolute', left: e.x - w / 2, top: e.y - h / 2, overflow: 'visible', transform: `rotate(${e.rot ?? 0}deg)`}} width={w} height={h}><path d={d} pathLength={1} fill="none" stroke={col(e.color ?? 'red')} strokeWidth={e.sw ?? 9} strokeLinecap="round" strokeDasharray="1 1" strokeDashoffset={1 - p} /></svg>;
};

/** Tracking marks: points measured from the person's own outline, one row per 2 clip frames. */
const Hud: React.FC<any> = ({e}) => {
  const {frame, fps} = useG();
  const i = Math.min(Math.floor(((e.from ?? 0) * fps + frame * (e.rate ?? 1)) / 2), e.pts.length - 1), s = e.s ?? 1, c = col(e.color ?? 'white');
  const P: number[][] = e.pts[i].map(([x, y]: number[]) => [540 + (x - 540) * s + (e.x ?? 0), 1152 + (y - 1152) * s + (e.y ?? 0)]);
  const far = [[P[0][0] + 240, P[0][1] - 130], [P[3][0] + 130, P[3][1] - 220], [P[4][0] - 150, P[4][1] - 120]];
  const L = [[P[0], far[0]], [far[0], P[2]], [P[1], far[2]], [far[2], P[4]], [P[3], far[1]], [P[2], far[1]]];
  return <svg style={{position: 'absolute', inset: 0}} width={1080} height={1920}>
    {L.map(([a, b], n) => { const p = prog(frame, 2 + n * 3, 6); return <line key={n} x1={a[0]} y1={a[1]} x2={lerp(a[0], b[0], p)} y2={lerp(a[1], b[1], p)} stroke={c} strokeOpacity={0.6} strokeWidth={1.6} strokeDasharray="5 7" />; })}
    {[...P, ...far].map(([x, y], n) => frame > 2 + n * 2 ? <g key={n}><rect x={x - 5} y={y - 5} width={10} height={10} fill="none" stroke={n < 5 ? col('red') : c} strokeWidth={2.4} /><text x={x + 13} y={y - 9} fill={c} fillOpacity={0.8} fontSize={21} fontFamily="JetBrains Mono">{`x:${Math.round(x)} y:${Math.round(y)}`}</text></g> : null)}
  </svg>;
};

/** Thin-line grid that draws itself, with one highlighted cell: for comparing sizes or spans. Only show numbers that are verified claims. */
const Grid: React.FC<any> = ({e}) => {
  const {frame} = useG();
  const n = e.n ?? 10, p = prog(frame, 0, 16, easeOutExpo), c = e.w / n, [cx, cy] = e.cell ?? [n - 1, n - 1];
  return <svg style={{position: 'absolute', left: e.x - e.w / 2, top: e.y - e.w / 2, overflow: 'visible'}} width={e.w} height={e.w}>
    {Array.from({length: n - 1}, (_, i) => <g key={i} stroke="#fff" strokeOpacity={0.3} strokeWidth={1.5}><line x1={(i + 1) * c} x2={(i + 1) * c} y1={0} y2={e.w * p} /><line y1={(i + 1) * c} y2={(i + 1) * c} x1={0} x2={e.w * p} /></g>)}
    <rect width={e.w} height={e.w} fill="none" stroke="#fff" strokeWidth={3} pathLength={1} strokeDasharray="1 1" strokeDashoffset={1 - p} />
    {frame > 14 ? <rect x={cx * c} y={cy * c} width={c} height={c} fill={col(e.color ?? 'yellow')} /> : null}
  </svg>;
};

const Bg: React.FC<any> = ({bg, id, dur}) => {
  if (bg === 'red') return <AbsoluteFill style={{background: 'radial-gradient(ellipse 85% 62% at 50% 46%, #E9203A 0%, #CF162D 45%, #8E0C1D 100%)'}} />;
  if (bg === 'white') return <AbsoluteFill style={{background: '#F4F1EC'}} />;
  if (bg === 'stage') return <AbsoluteFill style={{background: 'radial-gradient(ellipse 90% 16% at 50% 82%, #4a4a4c 0%, rgba(20,20,21,0) 70%), radial-gradient(ellipse 80% 45% at 50% 52%, #29292b 0%, #050505 80%)'}} />;
  if (bg === 'paper') return <AbsoluteFill style={{background: 'radial-gradient(ellipse at 50% 40%, #DCC7A2 0%, #C3A87D 62%, #94774F 100%)'}}>
    <div style={{position: 'absolute', inset: 0, filter: `url(#${id}-paper)`, background: '#000', opacity: 0.55}} />
    <div style={{position: 'absolute', inset: 0, opacity: 0.2, backgroundImage: 'linear-gradient(#4a3520 1.6px, transparent 1.6px), linear-gradient(90deg, #4a3520 1.6px, transparent 1.6px)', backgroundSize: '90px 90px'}} />
    <div style={{position: 'absolute', left: 0, right: 0, top: 640, height: 5, background: 'linear-gradient(rgba(60,35,10,.35), rgba(255,245,220,.45))'}} /></AbsoluteFill>;
  if (bg && typeof bg === 'object') return <Clip {...bg} w={1080} h={1920} id={id} dur={dur} />;
  return <AbsoluteFill style={{background: '#050505'}} />;
};

const Scene: React.FC<any> = ({bg, cam = {}, els = [], bgz = 1, whip, shake = 0, durationInFrames, layerId}) => {
  const {frame, fps, u, W, H} = useG();
  const id = `sc${String(layerId).replace(/[^a-zA-Z0-9]/g, '')}`;
  const k = frame / Math.max(durationInFrames - 1, 1), a = cam.from ?? [1, 0, 0, 0], b = cam.to ?? [1.06, 0, 0, 0];
  const q = cam.ease === 'out' ? easeOutExpo(k) : k, c = [0, 1, 2, 3].map((i) => lerp(a[i], b[i], q));
  const wp = whip ? prog(frame, 0, 8, easeOutExpo) : 1, sh = shake * Math.exp(-frame / 5);
  const depth = (z: number): React.CSSProperties => ({position: 'absolute', inset: 0, transform: `translate(${c[1] * z + Math.sin(frame * 2.7) * sh}px, ${c[2] * z + Math.cos(frame * 3.3) * sh}px) rotate(${c[3] * z}deg) scale(${(1 + (c[0] - 1) * z) * (1 + sh * 0.0024)})`});
  return (
    <AbsoluteFill style={{background: '#050505', overflow: 'hidden'}}>
      <div style={{position: 'absolute', left: (W - 1080 * u) / 2, top: (H - 1920 * u) / 2, width: 1080, height: 1920, transform: `scale(${u})`, transformOrigin: '0 0'}}>
        <Defs id={id} /><GradeFilter id={`${id}-gold`} grade={GOLD as any} />
        <div style={{position: 'absolute', inset: 0, transform: wp < 1 ? `scale(${lerp(whip, 1, wp)})` : undefined, filter: wp < 0.97 ? `blur(${(1 - wp) * 24}px)` : undefined}}>
          <div style={{...depth(bgz), inset: typeof bg === 'object' ? 0 : -90}}><Bg bg={bg} id={id} dur={durationInFrames} /></div>
          {els.map((e: any, i: number) => {
            const f = Math.round((e.at ?? 0) * fps), d = Math.max(Math.min(e.until != null ? Math.round(e.until * fps) : durationInFrames, durationInFrames) - f, 1);
            const El: any = {t: Txt, c: Cut, card: Card, label: Label, scrib: Scrib, grid: Grid, hud: Hud}[e.k as string];
            return <Sequence key={i} from={f} durationInFrames={d} layout="none"><div style={depth(e.z ?? 1)}><El e={e} id={id} dur={d} /></div></Sequence>;
          })}
        </div>
      </div>
    </AbsoluteFill>
  );
};
export default Scene;
