import React from 'react';
import {AbsoluteFill, useCurrentFrame, useVideoConfig} from 'remotion';
import {easeOut, easeOutBack, lerp, prog, spr} from './lib/anim';
import {useG} from './lib/ctx';
import {fontStack} from './lib/fonts';

const DEFAULTS = {
  font: 'Montserrat', weight: 800, size: 78, color: '#FFFFFF', highlight: '#FFD400', emphColor: null as string | null,
  stroke: {color: '#000000', width: 10}, shadow: '0 6px 24px rgba(0,0,0,0.55)', bg: null as any, activeBg: null as any,
  position: 'bottom' as string | number, animation: 'pop', mode: 'page', dimUpcoming: 1, activeScale: 1.0,
  letterSpacing: -0.01, lineHeight: 1.12, maxWidth: 0.86, emphScale: 1.0, italicEmph: false, rotate: 0, gap: 0.26,
};

/** Word-synced captions. One page is visible at a time; the spoken word is highlighted. Everything about
 *  the look comes from plan.captions.style, so a reference's caption style can be matched without new code. */
export const Captions: React.FC<{captions: any}> = ({captions}) => {
  const frame = useCurrentFrame();
  const {fps} = useVideoConfig();
  const g = useG();
  const {W, H, u, safe} = g;
  const st = {...DEFAULTS, ...(captions.style ?? {})};
  const size = st.size * u;
  const pos = st.position;
  const yFrac = typeof pos === 'number' ? pos : pos === 'top' ? safe.top + 0.07 : pos === 'center' ? 0.5 : pos === 'upper' ? 0.3 : pos === 'lower' ? 0.66 : 1 - safe.bottom - 0.07;
  const maxW = Math.min(W * st.maxWidth, W * (1 - safe.left - safe.right));

  const wrap = (children: React.ReactNode, anim: React.CSSProperties) => (
    <AbsoluteFill style={{pointerEvents: 'none'}}>
      <div style={{position: 'absolute', left: (W - maxW) / 2, width: maxW, top: yFrac * H, transform: 'translateY(-50%)', display: 'flex', justifyContent: 'center'}}>
        <div
          style={{
            fontFamily: fontStack(st.font), fontWeight: st.weight, fontSize: size, lineHeight: st.lineHeight,
            letterSpacing: `${st.letterSpacing}em`, color: st.color, textAlign: 'center', textWrap: 'balance' as any,
            textShadow: st.shadow || undefined, rotate: `${st.rotate}deg`,
            background: st.bg?.color, borderRadius: st.bg ? (st.bg.radius ?? 18) * u : undefined,
            padding: st.bg ? `${(st.bg.padY ?? 14) * u}px ${(st.bg.padX ?? 28) * u}px` : undefined,
            ...anim,
          }}
        >
          {children}
        </div>
      </div>
    </AbsoluteFill>
  );
  const strokeStyle = (): React.CSSProperties =>
    st.stroke && st.stroke.width > 0
      ? {WebkitTextStroke: `${st.stroke.width * u}px ${st.stroke.color}`, paintOrder: 'stroke fill'}
      : {};

  // sentence-level lines (translations / long-form subtitle look)
  const line = (captions.lines ?? []).find((l: any) => frame >= l.from && frame < l.from + l.frames);
  if (line) {
    const lf = frame - line.from;
    return wrap(<span style={strokeStyle()}>{line.text}</span>, {opacity: Math.min(prog(lf, 0, 5), 1 - prog(lf, line.frames - 4, 4))});
  }

  const page = (captions.pages ?? []).find((p: any) => frame >= p.from && frame < p.from + p.frames);
  if (!page) return null;
  const lf = frame - page.from;
  let anim: React.CSSProperties = {};
  if (st.animation === 'pop') {
    const s = spr(lf, fps, 0, {damping: 13, stiffness: 240, mass: 0.5});
    anim = {transform: `scale(${lerp(0.82, 1, s)})`, opacity: Math.min(1, lf / 2 + 0.4)};
  } else if (st.animation === 'slide') {
    const k = prog(lf, 0, 7, easeOut);
    anim = {transform: `translateY(${(1 - k) * 26 * u}px)`, opacity: k};
  } else if (st.animation === 'fade') {
    anim = {opacity: prog(lf, -2, 5)};
  }

  return wrap(
    page.words.map((w: any, i: number) => {
      const active = lf >= w.from && lf < (page.words[i + 1]?.from ?? page.frames);
      const spoken = lf >= w.from;
      const visible = st.mode === 'build' ? spoken : true;
      const since = lf - w.from;
      const pulse = active && st.activeScale !== 1 ? lerp(1, st.activeScale, prog(since, 0, 4, easeOutBack)) : 1;
      const baseColor = w.emph && st.emphColor ? st.emphColor : st.color;
      const color = active ? st.highlight : baseColor;
      const build = st.mode === 'build' ? {opacity: spoken ? 1 : 0, transform: `translateY(${spoken ? (1 - prog(since, 0, 5, easeOut)) * 14 * u : 0}px) scale(${pulse})`} : {transform: `scale(${pulse})`};
      return (
        <React.Fragment key={i}>
          <span
            style={{
              display: 'inline-block', color, opacity: visible ? (spoken ? 1 : st.dimUpcoming) : 0,
              fontSize: w.emph && st.emphScale !== 1 ? `${st.emphScale}em` : undefined,
              fontStyle: w.emph && st.italicEmph ? 'italic' : undefined,
              background: active && st.activeBg ? st.activeBg.color : undefined,
              borderRadius: st.activeBg ? (st.activeBg.radius ?? 12) * u : undefined,
              padding: st.activeBg ? `0 ${0.16}em` : undefined, margin: st.activeBg ? `0 -${0.16}em` : undefined,
              ...strokeStyle(), ...(active && st.activeBg ? {WebkitTextStroke: undefined, color: st.activeBg.text ?? st.color} : {}),
              ...build,
            }}
          >
            {w.text}
          </span>
          {i < page.words.length - 1 ? <span style={{display: 'inline-block', width: `${st.gap}em`}}> </span> : null}
        </React.Fragment>
      );
    }),
    anim,
  );
};
