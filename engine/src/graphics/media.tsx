import React from 'react';
import {AbsoluteFill, Freeze, Img, OffthreadVideo, interpolate, staticFile} from 'remotion';
import {clamp, easeInOut, easeOut, easeOutExpo, lerp, prog, rand, spr} from '../lib/anim';
import {body, region, useG} from '../lib/ctx';
import {fontStack} from '../lib/fonts';
import {Grade, GradeFilter, isNeutral} from '../lib/grade';

const url = (s: string) => (/^(https?:|data:)/.test(s) ? s : staticFile(s));

const Credit: React.FC<{text?: string}> = ({text}) => {
  const {theme, u, safeBox: s, H, W} = useG();
  if (!text) return null;
  return (
    <div style={{position: 'absolute', left: s.left, bottom: H - s.top - s.height, ...body(theme, u, 20), fontFamily: fontStack(theme.fontMono), color: 'rgba(255,255,255,0.8)',
      background: 'rgba(0,0,0,0.45)', padding: `${5 * u}px ${12 * u}px`, borderRadius: 8 * u, maxWidth: W * 0.8}}>{text}</div>
  );
};

/** Where a piece of media sits: full frame, a floating card, picture-in-picture, or half of a split. */
const frameBox = (frameKind: any, g: any): {outer: React.CSSProperties; rounded: boolean} => {
  const {W, H, u, safeBox: s} = g;
  if (frameKind && typeof frameKind === 'object') {
    return {outer: {position: 'absolute', left: frameKind.x * W, top: frameKind.y * H, width: frameKind.w * W, height: frameKind.h * H}, rounded: frameKind.radius !== 0};
  }
  switch (frameKind) {
    case 'card': return {outer: {position: 'absolute', left: s.left, width: s.width, top: s.top + s.height * 0.06, height: s.height * 0.5}, rounded: true};
    case 'card-low': return {outer: {position: 'absolute', left: s.left, width: s.width, top: s.top + s.height * 0.42, height: s.height * 0.46}, rounded: true};
    case 'pip': return {outer: {position: 'absolute', right: W - s.left - s.width, top: s.top, width: s.width * 0.42, height: s.width * 0.42 * (H > W ? 1.25 : 0.5625)}, rounded: true};
    case 'top-half': return {outer: {position: 'absolute', left: 0, top: 0, width: W, height: H / 2}, rounded: false};
    case 'bottom-half': return {outer: {position: 'absolute', left: 0, top: H / 2, width: W, height: H / 2}, rounded: false};
    case 'left-half': return {outer: {position: 'absolute', left: 0, top: 0, width: W / 2, height: H}, rounded: false};
    case 'right-half': return {outer: {position: 'absolute', left: W / 2, top: 0, width: W / 2, height: H}, rounded: false};
    default: return {outer: {position: 'absolute', left: 0, top: 0, width: W, height: H}, rounded: false};
  }
};

const move = (frame: number, dur: number, kb: any) => {
  const k = easeInOut(dur > 1 ? Math.min(frame / (dur - 1), 1) : 0);
  const a = {scale: 1.06, x: 0, y: 0, ...(kb?.from ?? {})};
  const b = {scale: 1.16, x: 0, y: 0, ...(kb?.to ?? {})};
  if (kb === false) return 'none';
  return `scale(${lerp(a.scale, b.scale, k)}) translate(${lerp(a.x, b.x, k) * 100}%, ${lerp(a.y, b.y, k) * 100}%)`;
};

/** Speed ramp: source time for an output frame when the speed changes along the clip. ramp = [{t: 0..1 of the layer, speed}], eased between points. */
export const rampFrame = (frame: number, dur: number, ramp: {t: number; speed: number}[]) => {
  const pts = [...ramp].sort((a, b) => a.t - b.t);
  const at = (x: number) => {
    if (x <= pts[0].t) return pts[0].speed;
    for (let i = 1; i < pts.length; i++) if (x <= pts[i].t) { const k = easeInOut((x - pts[i - 1].t) / Math.max(pts[i].t - pts[i - 1].t, 1e-6)); return lerp(pts[i - 1].speed, pts[i].speed, k); }
    return pts[pts.length - 1].speed;
  };
  let src = 0;
  for (let f = 0; f < frame; f++) src += at(f / Math.max(dur - 1, 1));
  return src;
};

/** B-roll video. props: src, startFrom(sec), playbackRate, frame, fit, kenburns, credit, grade, dim, focus{x,y}, shake(px), vignette(0..1), flashIn(0..1) */
export const Video: React.FC<any> = ({src, startFrom = 0, playbackRate = 1, frame: frameKind = 'full', fit = 'cover', kenburns, credit, grade, dim = 0, focus, durationInFrames, layerId, loop, ramp, shake = 0, vignette = 0, flashIn = 0}) => {
  const g = useG();
  const {frame, fps, u, theme} = g;
  // camera shake: a hit that settles in about half a second, over a faint constant rumble
  const amp = shake * u * (Math.exp(-frame / (fps * 0.22)) + 0.14);
  const sx = shake ? amp * (Math.sin(frame * 2.9) + 0.6 * Math.sin(frame * 5.3 + 1)) : 0;
  const sy = shake ? amp * (Math.cos(frame * 3.7) + 0.6 * Math.sin(frame * 6.1 + 2)) : 0;
  const {outer, rounded} = frameBox(frameKind, g);
  const gid = `vg-${String(layerId).replace(/[^a-zA-Z0-9]/g, '_')}`;
  const card = rounded ? spr(frame, fps, 0, {damping: 16, stiffness: 130}) : 1;
  return (
    <AbsoluteFill>
      {!isNeutral(grade) ? <GradeFilter id={gid} grade={grade as Grade} /> : null}
      <div style={{...outer, overflow: 'hidden', borderRadius: rounded ? theme.radius * 1.3 * u : 0, boxShadow: rounded ? '0 30px 90px rgba(0,0,0,0.6)' : undefined,
        transform: rounded ? `scale(${lerp(0.9, 1, card)})` : undefined, border: rounded ? `${2 * u}px solid rgba(255,255,255,0.14)` : undefined}}>
        {(() => {
          const v = (
            <OffthreadVideo
          src={url(src)} trimBefore={Math.round(startFrom * fps)} playbackRate={ramp ? 1 : playbackRate} muted
          style={{width: '100%', height: '100%', objectFit: fit, objectPosition: focus ? `${focus.x * 100}% ${focus.y * 100}%` : undefined,
            transform: `${shake ? `translate(${sx}px, ${sy}px) scale(${1 + shake * 0.0035}) ` : ''}${move(frame, durationInFrames, kenburns ?? {from: {scale: 1.0}, to: {scale: 1.06}})}`.replace(/ none$/, ''), filter: !isNeutral(grade) ? `url(#${gid})` : undefined}}
        />
          );
          return ramp ? <Freeze frame={rampFrame(frame, durationInFrames, ramp)}>{v}</Freeze> : v;
        })()}
        {dim ? <AbsoluteFill style={{background: `rgba(0,0,0,${dim})`}} /> : null}
        {vignette ? <AbsoluteFill style={{background: `radial-gradient(ellipse at center, rgba(0,0,0,0) 38%, rgba(0,0,0,${vignette}) 112%)`}} /> : null}
        {flashIn ? <AbsoluteFill style={{background: '#FFF3DC', mixBlendMode: 'screen', opacity: interpolate(frame, [0, 1, 9], [flashIn, flashIn * 0.75, 0], clamp)}} /> : null}
      </div>
      <Credit text={credit} />
    </AbsoluteFill>
  );
};

/** Still image with camera move. props: src, frame, fit, kenburns{from{scale,x,y},to{...}}, credit, caption, grade, dim, parallax */
export const Image: React.FC<any> = ({src, frame: frameKind = 'full', fit = 'cover', kenburns, credit, caption, grade, dim = 0, focus, durationInFrames, layerId, blurFill = true}) => {
  const g = useG();
  const {frame, fps, u, theme} = g;
  const {outer, rounded} = frameBox(frameKind, g);
  const gid = `ig-${String(layerId).replace(/[^a-zA-Z0-9]/g, '_')}`;
  const card = rounded ? spr(frame, fps, 0, {damping: 16, stiffness: 130}) : 1;
  const filter = !isNeutral(grade) ? `url(#${gid})` : undefined;
  return (
    <AbsoluteFill>
      {!isNeutral(grade) ? <GradeFilter id={gid} grade={grade as Grade} /> : null}
      <div style={{...outer, overflow: 'hidden', borderRadius: rounded ? theme.radius * 1.3 * u : 0, boxShadow: rounded ? '0 30px 90px rgba(0,0,0,0.6)' : undefined,
        transform: rounded ? `scale(${lerp(0.9, 1, card)})` : undefined, border: rounded ? `${2 * u}px solid rgba(255,255,255,0.14)` : undefined, background: '#000'}}>
        {fit === 'contain' && blurFill ? <Img src={url(src)} style={{position: 'absolute', inset: -40, width: 'calc(100% + 80px)', height: 'calc(100% + 80px)', objectFit: 'cover', filter: 'blur(40px) brightness(0.45)'}} /> : null}
        <Img src={url(src)} style={{position: 'absolute', inset: 0, width: '100%', height: '100%', objectFit: fit, objectPosition: focus ? `${focus.x * 100}% ${focus.y * 100}%` : undefined, transform: move(frame, durationInFrames, kenburns), filter}} />
        {dim ? <AbsoluteFill style={{background: `rgba(0,0,0,${dim})`}} /> : null}
        {caption ? (
          <div style={{position: 'absolute', left: 0, right: 0, bottom: 0, padding: `${60 * u}px ${28 * u}px ${22 * u}px`, background: 'linear-gradient(180deg, rgba(0,0,0,0), rgba(0,0,0,0.8))', ...body(theme, u, 30), fontWeight: 600}}>{caption}</div>
        ) : null}
      </div>
      <Credit text={credit} />
    </AbsoluteFill>
  );
};

/** Colour / gradient / blur plate to sit under text or tint footage. props: color, gradient[], angle, opacity, blur, pos */
export const Backdrop: React.FC<any> = ({color, gradient, angle = 180, opacity = 1, blur = 0, pos = 'full', radial = false}) => {
  const g = useG();
  const bg = gradient ? (radial ? `radial-gradient(circle at 50% 45%, ${gradient.join(', ')})` : `linear-gradient(${angle}deg, ${gradient.join(', ')})`) : color ?? g.theme.bg;
  return <div style={{...region(pos, g), background: bg, opacity, backdropFilter: blur ? `blur(${blur}px)` : undefined, WebkitBackdropFilter: blur ? `blur(${blur}px)` : undefined}} />;
};

/** Drifting particle field (dust, stars, data points). props: count, color, speed, size, direction, glow, seed */
export const Particles: React.FC<any> = ({count = 90, color, speed = 1, size = 5, direction = 'up', glow = true, seed = 1, opacity = 0.8, twinkle = true}) => {
  const {frame, fps, W, H, u, theme} = useG();
  const t = frame / fps;
  const c = color ?? theme.fg;
  return (
    <AbsoluteFill style={{opacity}}>
      <svg width={W} height={H}>
        {Array.from({length: count}).map((_, i) => {
          const r0 = rand(seed * 100 + i), r1 = rand(seed * 200 + i), r2 = rand(seed * 300 + i), r3 = rand(seed * 400 + i);
          const depth = 0.3 + r2 * 0.7;
          const v = speed * depth * 60 * u;
          let x = r0 * W, y = r1 * H;
          if (direction === 'up') y = ((r1 * H - v * t) % H + H) % H;
          else if (direction === 'down') y = (r1 * H + v * t) % H;
          else if (direction === 'left') x = ((r0 * W - v * t) % W + W) % W;
          else if (direction === 'right') x = (r0 * W + v * t) % W;
          else if (direction === 'out') {
            const ang = r0 * Math.PI * 2, d = ((r1 + t * speed * 0.12 * depth) % 1);
            x = W / 2 + Math.cos(ang) * d * W * 0.8; y = H / 2 + Math.sin(ang) * d * H * 0.8;
          }
          x += Math.sin(t * 0.6 + r3 * 20) * 14 * u;
          const tw = twinkle ? 0.55 + 0.45 * Math.sin(t * (1 + r3 * 3) + r0 * 30) : 1;
          return <circle key={i} cx={x} cy={y} r={size * depth * u * 0.5} fill={c} opacity={depth * tw} style={glow ? {filter: `drop-shadow(0 0 ${6 * u}px ${c})`} : undefined} />;
        })}
      </svg>
    </AbsoluteFill>
  );
};

/** Retention progress bar across the whole video. props: color, height, position(top|bottom) */
export const ProgressBar: React.FC<any> = ({color, height = 8, position = 'top', durationInFrames}) => {
  const {frame, u, theme, W} = useG();
  return (
    <div style={{position: 'absolute', left: 0, [position]: 0, width: W, height: height * u, background: 'rgba(255,255,255,0.14)'} as any}>
      <div style={{height: '100%', width: `${(frame / Math.max(durationInFrames - 1, 1)) * 100}%`, background: color ?? theme.accent}} />
    </div>
  );
};

/** Pointer annotation: label + line + ring on a target point. props: text, target{x,y}, label{x,y}, ring */
export const Callout: React.FC<any> = ({text = '', target = {x: 0.5, y: 0.5}, label = {x: 0.5, y: 0.25}, ring = 70, color}) => {
  const {frame, fps, W, H, u, theme} = useG();
  const c = color ?? theme.accent;
  const k = prog(frame, 0, 12, easeOutExpo);
  const k2 = prog(frame, 8, 12, easeOutExpo);
  const tx = target.x * W, ty = target.y * H, lx = label.x * W, ly = label.y * H;
  const pulse = 1 + 0.08 * Math.sin((frame / fps) * 5);
  return (
    <AbsoluteFill>
      <svg width={W} height={H} style={{position: 'absolute'}}>
        <circle cx={tx} cy={ty} r={ring * u * k * pulse} fill="none" stroke={c} strokeWidth={5 * u} />
        <line x1={tx + ((lx - tx) / Math.hypot(lx - tx, ly - ty)) * ring * u} y1={ty + ((ly - ty) / Math.hypot(lx - tx, ly - ty)) * ring * u} x2={lerp(tx, lx, k2)} y2={lerp(ty, ly, k2)} stroke={c} strokeWidth={4 * u} />
      </svg>
      <div style={{position: 'absolute', left: lx, top: ly, transform: `translate(-50%, -100%) scale(${lerp(0.8, 1, k2)})`, opacity: k2, background: c, color: '#000', padding: `${10 * u}px ${22 * u}px`,
        borderRadius: 14 * u, fontFamily: fontStack(theme.fontHeading), fontWeight: 800, fontSize: 38 * u, whiteSpace: 'nowrap'}}>{text}</div>
    </AbsoluteFill>
  );
};

/** Organic light leak / film burn overlay for transitions and mood. props: color, intensity, seed */
export const LightLeak: React.FC<any> = ({color = '#FF8A3D', color2 = '#FFD36E', intensity = 0.8, seed = 1, durationInFrames}) => {
  const {frame, W, H} = useG();
  const k = durationInFrames > 1 ? frame / (durationInFrames - 1) : 0;
  const env = Math.sin(Math.PI * k);
  const x = lerp(-30 + rand(seed) * 20, 110, easeInOut(k));
  return (
    <AbsoluteFill style={{mixBlendMode: 'screen', opacity: env * intensity, rawEnvelope: 1} as any}>
      <div style={{position: 'absolute', inset: 0, background: `radial-gradient(ellipse ${W * 0.7}px ${H * 0.9}px at ${x}% ${30 + rand(seed + 1) * 40}%, ${color} 0%, ${color2}88 30%, transparent 70%)`, filter: 'blur(50px)'}} />
      <div style={{position: 'absolute', inset: 0, background: `radial-gradient(ellipse ${W * 0.4}px ${H * 0.5}px at ${x - 25}% ${60 - rand(seed + 2) * 30}%, ${color2} 0%, transparent 65%)`, filter: 'blur(70px)'}} />
    </AbsoluteFill>
  );
};

/** One-frame-accurate flash for beat hits. props: color, intensity */
export const Flash: React.FC<any> = ({color = '#FFFFFF', intensity = 0.9, durationInFrames}) => {
  const {frame} = useG();
  return <AbsoluteFill style={{background: color, opacity: interpolate(frame, [0, 1, durationInFrames], [intensity, intensity * 0.7, 0], clamp), mixBlendMode: 'screen'}} />;
};

/** Letterbox bars for a cinematic beat. props: ratio (e.g. 2.39), color */
export const Letterbox: React.FC<any> = ({ratio = 2.39, color = '#000', durationInFrames}) => {
  const {frame, W, H} = useG();
  const bar = Math.max((H - W / ratio) / 2, 0);
  const k = Math.min(prog(frame, 0, 14, easeOut), 1 - prog(frame, durationInFrames - 14, 14, easeOut));
  return (
    <AbsoluteFill>
      <div style={{position: 'absolute', left: 0, right: 0, top: 0, height: bar * k, background: color}} />
      <div style={{position: 'absolute', left: 0, right: 0, bottom: 0, height: bar * k, background: color}} />
    </AbsoluteFill>
  );
};
