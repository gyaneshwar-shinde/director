import React from 'react';
import {AbsoluteFill, OffthreadVideo, interpolate, staticFile, useCurrentFrame, useVideoConfig} from 'remotion';
import {clamp, easeInOut, easeOut, lerp, prog} from './lib/anim';
import {Grade, GradeFilter, isNeutral} from './lib/grade';

const sample = (focus: number[][] | null | undefined, t: number): [number, number, number] | null => {
  if (!focus || focus.length === 0) return null;
  if (t <= focus[0][0]) return [focus[0][1], focus[0][2], focus[0][3]];
  for (let i = 1; i < focus.length; i++) {
    if (t <= focus[i][0]) {
      const a = focus[i - 1], b = focus[i];
      const k = (t - a[0]) / Math.max(b[0] - a[0], 1e-6);
      return [lerp(a[1], b[1], k), lerp(a[2], b[2], k), lerp(a[3], b[3], k)];
    }
  }
  const l = focus[focus.length - 1];
  return [l[1], l[2], l[3]];
};

type Tr = {type: string; frames: number} | undefined;

/** One a-roll segment: source trim, speed, cover/fit framing, face-following reframe, zoom move, grade,
 *  and its half of any transition into / out of it. Rendered inside a <Sequence>, so frame is local. */
export const ARollSegment: React.FC<{seg: any; grade: Grade; inTr: Tr; outTr: Tr; hold: number; subject?: boolean; active?: number[][]}> = ({seg, grade, inTr, outTr, hold, subject, active}) => {
  const frame = useCurrentFrame();
  // subject pass: the speaker cut-out drawn again above "behindSubject" layers, only while one is on screen
  if (subject && !(active ?? []).some(([a, b]) => seg.from + frame >= a && seg.from + frame < b)) return null;
  const {fps, width: W, height: H} = useVideoConfig();
  const fr = seg.framing ?? {};
  const rect = fr.rect ? {x: fr.rect.x * W, y: fr.rect.y * H, w: fr.rect.w * W, h: fr.rect.h * H} : {x: 0, y: 0, w: W, h: H};
  const sw = seg.srcW, sh = seg.srcH;
  const mode = fr.mode ?? 'face';
  const tLocal = (frame / fps) * seg.speed;
  const k = seg.frames > 1 ? frame / (seg.frames - 1) : 0;
  const zoom = lerp(fr.zoom ?? 1, fr.zoomTo ?? fr.zoom ?? 1, fr.zoomEase === 'linear' ? Math.min(k, 1) : easeInOut(Math.min(k, 1)));

  // transition contributions
  let tScale = 1, tx = 0, ty = 0, blur = 0, opacity = 1, rgb = 0;
  const applyTr = (tr: Tr, p: number, incoming: boolean) => {
    if (!tr) return;
    const d = incoming ? 1 - p : p;          // 0 = settled, 1 = at the cut
    const e = easeInOut(d);
    switch (tr.type) {
      case 'zoom': tScale *= incoming ? 1 + 0.35 * e : 1 + 0.5 * e; blur += 10 * e; break;
      case 'whip': tx += (incoming ? 1 : -1) * W * 0.85 * e; blur += 22 * e; break;
      case 'whip-up': ty += (incoming ? 1 : -1) * H * 0.85 * e; blur += 22 * e; break;
      case 'push': tx += incoming ? W * (1 - easeOut(p)) : -W * easeOut(p) ; break;
      case 'slide': if (incoming) tx += W * (1 - easeOut(p)); break;
      case 'fade': case 'blur': if (incoming) opacity *= p; if (tr.type === 'blur') blur += 14 * d; break;
      case 'glitch': rgb = d; tx += Math.sin(frame * 12.9898) * 14 * d; break;
      case 'punch': if (incoming) tScale *= 1 + 0.06 * (1 - easeOut(p)); break;
      default: break;
    }
  };
  if (inTr && frame < inTr.frames) applyTr(inTr, prog(frame, 0, inTr.frames, (t) => t), true);
  const crossOut = outTr && ['fade', 'slide', 'blur'].includes(outTr.type);
  if (outTr && !crossOut) {
    const start = seg.frames - outTr.frames;
    if (frame >= start) applyTr(outTr, prog(frame, start, outTr.frames, (t) => t), false);
  }

  const gid = `grade-${subject ? 'fg-' : ''}${String(seg.id).replace(/[^a-zA-Z0-9]/g, '_')}`;
  const g: Grade = {...grade, ...(seg.grade ?? {})};
  const video = (style: React.CSSProperties) => (
    <OffthreadVideo
      src={staticFile(subject ? seg.fg.path : seg.path)}
      trimBefore={subject ? seg.fg.trim : seg.srcInFrame}
      playbackRate={seg.speed}
      transparent={subject ? true : undefined}
      muted
      style={style}
    />
  );

  let inner: React.ReactNode;
  if (mode === 'fit') {
    const s = Math.min(rect.w / sw, rect.h / sh) * zoom;
    const rw = sw * s, rh = sh * s;
    inner = (
      <>
        {!subject && fr.blurFill !== false ? (
          <div style={{position: 'absolute', inset: -60, filter: 'blur(44px) brightness(0.45) saturate(1.2)'}}>
            {video({width: '100%', height: '100%', objectFit: 'cover'})}
          </div>
        ) : null}
        {video({position: 'absolute', left: (rect.w - rw) / 2, top: (rect.h - rh) * (fr.y ?? 0.5), width: rw, height: rh})}
      </>
    );
  } else {
    const s = Math.max(rect.w / sw, rect.h / sh) * zoom;
    const rw = sw * s, rh = sh * s;
    let fx = fr.x ?? 0.5, fy = fr.y ?? 0.5;
    let targetX = fr.targetX ?? 0.5, targetY = fr.targetY ?? 0.5;
    if (mode === 'face') {
      const f = sample(seg.focus, tLocal);
      if (f) {
        fx = f[0]; fy = f[1];
        targetY = fr.targetY ?? (rect.h > rect.w ? 0.36 : 0.42);
      }
    }
    const left = Math.min(0, Math.max(rect.w - rw, targetX * rect.w - fx * rw));
    const top = Math.min(0, Math.max(rect.h - rh, targetY * rect.h - fy * rh));
    inner = video({position: 'absolute', left, top, width: rw, height: rh, maxWidth: 'none'});
  }

  const filter = [!isNeutral(g) ? `url(#${gid})` : '', blur > 0.3 ? `blur(${blur}px)` : ''].filter(Boolean).join(' ');
  return (
    <AbsoluteFill style={{opacity}}>
      {!isNeutral(g) ? <GradeFilter id={gid} grade={g} /> : null}
      {!subject && fr.rect && fr.backdrop === 'blur' ? (
        <AbsoluteFill style={{overflow: 'hidden'}}>
          <div style={{position: 'absolute', inset: -80, filter: `blur(${fr.backdropBlur ?? 46}px) brightness(${fr.backdropDim ?? 0.38}) saturate(1.25)`}}>
            {video({width: '100%', height: '100%', objectFit: 'cover'})}
          </div>
        </AbsoluteFill>
      ) : null}
      <div
        style={{
          position: 'absolute', left: rect.x, top: rect.y, width: rect.w, height: rect.h, overflow: 'hidden',
          borderRadius: fr.rect ? (fr.radius ?? 28) * (Math.min(W, H) / 1080) : 0,
          transform: `translate(${tx}px, ${ty}px) scale(${tScale})`, filter: filter || undefined,
          boxShadow: !subject && fr.rect && fr.shadow !== false ? '0 30px 80px rgba(0,0,0,0.55)' : undefined,
          outline: !subject && fr.rect && fr.border !== false ? `${2 * (Math.min(W, H) / 1080)}px solid rgba(255,255,255,0.14)` : undefined,
        }}
      >
        {inner}
        {rgb > 0.02 ? (
          <AbsoluteFill style={{mixBlendMode: 'screen', opacity: 0.6 * rgb, transform: `translateX(${18 * rgb}px)`, background: 'rgba(255,0,60,0.35)'}} />
        ) : null}
      </div>
    </AbsoluteFill>
  );
};

/** Full-frame overlays that belong to a cut (flash / dip), drawn above the a-roll. */
export const CutOverlay: React.FC<{type: string; frames: number}> = ({type, frames}) => {
  const frame = useCurrentFrame();
  const half = Math.max(Math.floor(frames / 2), 1);
  if (type === 'flash') {
    const o = interpolate(frame, [0, 1, frames], [0.85, 0.7, 0], clamp);
    return <AbsoluteFill style={{background: '#fff', opacity: o, mixBlendMode: 'screen'}} />;
  }
  if (type === 'dip') {
    const o = interpolate(frame, [0, half, half * 2], [0, 1, 0], clamp);
    return <AbsoluteFill style={{background: '#000', opacity: o}} />;
  }
  return null;
};
