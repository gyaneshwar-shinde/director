import React, {useEffect, useMemo, useRef, useState} from 'react';
import {AbsoluteFill, staticFile, useDelayRender} from 'remotion';
// the light build has no expression engine, so a downloaded animation can never run code
import lottie from 'lottie-web/build/player/lottie_light';
import iconNodes from 'lucide-static/icon-nodes.json';
import {easeInOut, lerp, spr} from '../lib/anim';
import {body, flex, heading, region, scrim, useG} from '../lib/ctx';

/** One Lucide icon as SVG. draw 0..1 strokes it on, line by line. */
export const Glyph: React.FC<{name: string; size: number; color: string; stroke?: number; draw?: number; fill?: string}> = ({name, size, color, stroke = 2, draw = 1, fill = 'none'}) => {
  const nodes = (iconNodes as any)[name];
  if (!nodes) throw new Error(`Unknown Lucide icon: ${name}`);
  const n = nodes.length;
  const span = 1 / (1 + (n - 1) * 0.35);          // each stroke overlaps the one before
  return (
    <svg width={size} height={size} viewBox="0 0 24 24" fill={fill} stroke={color} strokeWidth={stroke} strokeLinecap="round" strokeLinejoin="round" style={{display: 'block', overflow: 'visible'}}>
      {nodes.map(([tag, attrs]: [string, any], i: number) => {
        const k = Math.min(Math.max((draw - i * 0.35 * span) / span, 0), 1);
        const dash = k < 1 ? {pathLength: 1, strokeDasharray: '1 1', strokeDashoffset: 1 - easeInOut(k)} : {};
        return React.createElement(tag, {key: i, ...attrs, ...dash, opacity: k <= 0 ? 0 : 1});
      })}
    </svg>
  );
};

const plateStyle = (plate: string, size: number, theme: any, plateColor?: string): React.CSSProperties => {
  if (!plate || plate === 'none') return {};
  return {
    width: size * 1.75, height: size * 1.75, display: 'flex', alignItems: 'center', justifyContent: 'center', flexShrink: 0,
    borderRadius: plate === 'circle' ? '50%' : size * 0.42, background: plateColor ?? (plate === 'glass' ? theme.surface : theme.accent),
    ...(plate === 'glass' ? {backdropFilter: 'blur(18px)', WebkitBackdropFilter: 'blur(18px)', border: '1px solid rgba(255,255,255,0.16)'} : {}),
  };
};
const inkFor = (plate: string, theme: any, color?: string) => color ?? (plate === 'circle' || plate === 'rounded' ? '#000' : theme.accent);

/** A single icon that draws itself on. props: name, label, sub, size, color, stroke, plate(none|circle|rounded|glass), plateColor, draw, drawDur(sec), pulse, glow, pos, align, bg */
export const Icon: React.FC<any> = ({name, label, sub, size = 240, color, stroke = 2, plate = 'none', plateColor, draw = true, drawDur = 0.7, pulse = false, glow = false, pos = 'center', align = 'center', bg = 'none', labelSize = 60}) => {
  const g = useG();
  const {frame, fps, u, theme} = g;
  const pop = spr(frame, fps, 0, {damping: 13, stiffness: 160});
  const k = draw ? Math.min(frame / (drawDur * fps), 1) : 1;
  const text = spr(frame, fps, Math.round(drawDur * fps * 0.45), {damping: 16, stiffness: 150});
  const beat = pulse ? 1 + 0.045 * Math.sin((frame / fps) * Math.PI * 2 * 1.1) : 1;
  const ink = inkFor(plate, theme, color);
  return (
    <AbsoluteFill style={scrim(bg, theme)}>
      <div style={{...region(pos, g), ...flex(align), gap: 34 * u}}>
        <div style={{...plateStyle(plate, size * u, theme, plateColor), transform: `scale(${lerp(0.7, 1, pop) * beat})`, filter: glow ? `drop-shadow(0 0 ${26 * u}px ${ink})` : plate === 'none' ? `drop-shadow(0 ${6 * u}px ${22 * u}px rgba(0,0,0,0.45))` : undefined}}>
          <Glyph name={name} size={size * u} color={ink} stroke={stroke} draw={k} />
        </div>
        {label ? <div style={{...heading(theme, u, labelSize), opacity: Math.min(text, 1), transform: `translateY(${(1 - text) * 30 * u}px)`, textShadow: '0 4px 24px rgba(0,0,0,0.5)'}}>{label}</div> : null}
        {sub ? <div style={{...body(theme, u, labelSize * 0.58), color: theme.muted, opacity: Math.min(text, 1)}}>{sub}</div> : null}
      </div>
    </AbsoluteFill>
  );
};

/** Several icons with labels, arriving one after another. props: items[{icon,label,sub}], layout(row|column|grid), columns, interval(sec), size, plate, title, pos, bg */
export const IconRow: React.FC<any> = ({items = [], layout, columns, interval = 0.35, size = 110, color, stroke = 2, plate = 'glass', plateColor, title, pos = 'center', bg = 'none', labelSize = 42}) => {
  const g = useG();
  const {frame, fps, u, theme, vertical} = g;
  const mode = layout ?? (vertical && items.length > 3 ? 'grid' : vertical && items.length === 3 ? 'column' : 'row');
  const cols = mode === 'column' ? 1 : mode === 'grid' ? columns ?? 2 : items.length;
  const side = mode === 'column';
  const ink = inkFor(plate, theme, color);
  return (
    <AbsoluteFill style={scrim(bg, theme)}>
      <div style={{...region(pos, g), ...flex('center'), gap: 46 * u}}>
        {title ? <div style={{...heading(theme, u, labelSize * 1.6), opacity: Math.min(spr(frame, fps, 0), 1)}}>{title}</div> : null}
        <div style={{display: 'grid', gridTemplateColumns: side ? 'auto' : `repeat(${cols}, minmax(0, 1fr))`, gap: `${(side ? 34 : 52) * u}px ${36 * u}px`, width: side ? undefined : '100%'}}>
          {items.map((it: any, i: number) => {
            const d = Math.round((title ? 0.25 : 0) * fps + i * interval * fps);
            const k = spr(frame, fps, d, {damping: 14, stiffness: 160});
            return (
              <div key={i} style={{display: 'flex', flexDirection: side ? 'row' : 'column', alignItems: 'center', gap: (side ? 34 : 24) * u, textAlign: side ? 'left' : 'center', minWidth: 0,
                opacity: Math.min(Math.max((frame - d) / 5, 0), 1), transform: `translateY(${(1 - k) * 44 * u}px)`}}>
                <div style={plateStyle(plate, size * u, theme, plateColor)}>
                  <Glyph name={it.icon} size={size * u} color={it.color ?? ink} stroke={stroke} draw={Math.min(Math.max((frame - d - 3) / (0.6 * fps), 0), 1)} />
                </div>
                <div style={{minWidth: 0}}>
                  <div style={{...body(theme, u, labelSize), fontWeight: 700, textShadow: '0 3px 18px rgba(0,0,0,0.5)'}}>{it.label}</div>
                  {it.sub ? <div style={{...body(theme, u, labelSize * 0.68), color: theme.muted, marginTop: 6 * u}}>{it.sub}</div> : null}
                </div>
              </div>
            );
          })}
        </div>
      </div>
    </AbsoluteFill>
  );
};

const toHex = (c: number[]) => '#' + c.slice(0, 3).map((v) => Math.round(Math.min(Math.max(v, 0), 1) * 255).toString(16).padStart(2, '0')).join('').toUpperCase();
const toRgb = (h: string) => [1, 3, 5].map((i) => parseInt(h.slice(i, i + 2), 16) / 255);

/** Swap flat fill and stroke colours. colors: {"#FROM": "#TO"}; tint: every flat colour becomes this one. */
const recolour = (data: any, colors?: Record<string, string>, tint?: string) => {
  if (!colors && !tint) return data;
  const map = Object.fromEntries(Object.entries(colors ?? {}).map(([a, b]) => [a.toUpperCase(), toRgb(b)]));
  const swap = (c: number[]) => {
    const to = tint ? toRgb(tint) : map[toHex(c)];
    return to ? [...to, ...c.slice(3)] : c;
  };
  const walk = (o: any) => {
    if (Array.isArray(o)) return o.forEach(walk);
    if (!o || typeof o !== 'object') return;
    if ((o.ty === 'fl' || o.ty === 'st') && o.c?.k) {
      if (typeof o.c.k[0] === 'number') o.c.k = swap(o.c.k);
      else for (const kf of o.c.k) for (const key of ['s', 'e']) if (Array.isArray(kf[key])) kf[key] = swap(kf[key]);
    }
    Object.values(o).forEach(walk);
  };
  walk(data);
  return data;
};

/** A Lottie animation, kept in time with the video whatever its own frame rate.
 *  props: src(assets/lottie/*.json), size(width as a fraction of the frame's shorter side), pos, align, loop, speed, startFrom(sec), fit(natural|stretch), colors{from:to}, tint, opacity, label, bg */
export const Lottie: React.FC<any> = ({src, size = 0.6, pos = 'center', align = 'center', loop = true, speed = 1, startFrom = 0, fit = 'natural', colors, tint, opacity = 1, label, labelSize = 56, bg = 'none', durationInFrames}) => {
  const g = useG();
  const {frame, fps, u, W, H, theme} = g;
  const {delayRender, continueRender, cancelRender} = useDelayRender();
  const [handle] = useState(() => delayRender(`Lottie ${src}`));
  const [raw, setRaw] = useState<any>(null);
  const box = useRef<HTMLDivElement>(null);
  const anim = useRef<any>(null);
  const look = JSON.stringify([colors, tint]);

  useEffect(() => {
    let live = true;
    fetch(staticFile(src)).then((r) => {
      if (!r.ok) throw new Error(`${src}: HTTP ${r.status}`);
      return r.json();
    }).then((d) => live && setRaw(d)).catch((e) => cancelRender(e));
    return () => {live = false;};
  }, [src]);

  const meta = useMemo(() => (raw ? {fr: raw.fr || 30, total: Math.max((raw.op ?? 0) - (raw.ip ?? 0), 1), ratio: (raw.h || 1) / (raw.w || 1)} : null), [raw]);

  const seek = () => {
    if (!anim.current || !meta) return;
    const {fr, total} = meta;
    const last = total - 0.001;
    let f = fit === 'stretch' ? (frame / Math.max(durationInFrames - 1, 1)) * last : (startFrom + (frame / fps) * speed) * fr;
    f = loop && fit !== 'stretch' ? f % total : Math.min(f, last);
    anim.current.goToAndStop(f, true);
  };

  useEffect(() => {
    if (!raw || !box.current) return;
    const a = lottie.loadAnimation({container: box.current, renderer: 'svg', autoplay: false, loop: false, animationData: recolour(JSON.parse(JSON.stringify(raw)), colors, tint)});
    a.setSubframe(true);
    anim.current = a;
    const ready = () => {
      a.goToAndStop(0, true);          // lottie-web draws the first seek wrongly unless it has been seeked before
      seek();
      Promise.all(Array.from(box.current?.querySelectorAll('image') ?? []).map((im: any) => {
        const i = new Image();
        i.src = im.href.baseVal;
        return i.decode().catch(() => undefined);
      })).then(() => continueRender(handle));
    };
    if (a.isLoaded) ready(); else a.addEventListener('DOMLoaded', ready);
    return () => {anim.current = null; a.destroy();};
  }, [raw, look]);

  React.useLayoutEffect(seek);

  const w = size * Math.min(W, H);
  return (
    <AbsoluteFill style={{...scrim(bg, theme), opacity}}>
      <div style={{...region(pos, g), ...flex(align), gap: 20 * u}}>
        <div ref={box} style={{width: w, height: w * (meta?.ratio ?? 1), flexShrink: 0}} />
        {label ? <div style={{...heading(theme, u, labelSize), textShadow: '0 4px 24px rgba(0,0,0,0.5)'}}>{label}</div> : null}
      </div>
    </AbsoluteFill>
  );
};
