import React from 'react';
import {AbsoluteFill, Img, OffthreadVideo, staticFile, useVideoConfig} from 'remotion';
import {PlanCtx, defaultTheme} from './lib/ctx';
import {fontStack, useFontsReady} from './lib/fonts';
import {GradeFilter} from './lib/grade';

/** Thumbnail / reel cover: a chosen frame of the footage (or an image) + a short, large title.
 *  plan.cover: {src, time, image, title, kicker, highlight[], align(top|center|bottom), focus{x,y}, zoom, width, height} */
export const Cover: React.FC<any> = (plan) => {
  useFontsReady();
  const {width: W, height: H} = useVideoConfig();
  const theme = {...defaultTheme, ...(plan.theme ?? {})};
  const c = plan.cover ?? {};
  const u = Math.min(W, H) / 1080;
  const hl = (c.highlight ?? []).map((x: string) => x.toLowerCase());
  const fx = c.focus?.x ?? 0.5, fy = c.focus?.y ?? 0.4;
  const zoom = c.zoom ?? 1;
  const media: React.CSSProperties = {width: '100%', height: '100%', objectFit: 'cover', objectPosition: `${fx * 100}% ${fy * 100}%`, transform: `scale(${zoom})`, transformOrigin: `${fx * 100}% ${fy * 100}%`, filter: 'url(#cover-grade)'};
  const align = c.align ?? 'bottom';
  const safe = plan.meta?.safe ?? {top: 0.1, bottom: 0.1, left: 0.06, right: 0.06};
  return (
    <PlanCtx.Provider value={{theme, safe, plan}}>
      <AbsoluteFill style={{background: theme.bg}}>
        <GradeFilter id="cover-grade" grade={{...(plan.grade ?? {}), contrast: (plan.grade?.contrast ?? 1) * 1.08, saturation: (plan.grade?.saturation ?? 1) * 1.1, ...(c.grade ?? {})}} />
        {c.image ? <Img src={staticFile(c.image)} style={media} /> : c.src ? <OffthreadVideo src={staticFile(c.src)} trimBefore={Math.round((c.time ?? 0) * 30)} muted style={media} /> : null}
        <AbsoluteFill style={{background: align === 'top' ? 'linear-gradient(180deg, rgba(0,0,0,0.85) 0%, rgba(0,0,0,0) 55%)' : align === 'center' ? 'rgba(0,0,0,0.45)' : 'linear-gradient(0deg, rgba(0,0,0,0.9) 0%, rgba(0,0,0,0) 60%)'}} />
        <div style={{position: 'absolute', left: W * 0.07, right: W * 0.07, top: align === 'top' ? H * (safe.top + 0.02) : align === 'center' ? H * 0.32 : undefined,
          bottom: align === 'bottom' ? H * (c.bottom ?? Math.max(safe.bottom, 0.16)) : undefined, textAlign: c.textAlign ?? 'left'}}>
          {c.kicker ? <div style={{fontFamily: fontStack(theme.fontMono), fontSize: 34 * u, letterSpacing: '0.16em', textTransform: 'uppercase', color: theme.accent, marginBottom: 14 * u, fontWeight: 700}}>{c.kicker}</div> : null}
          <div style={{fontFamily: fontStack(c.font ?? theme.fontHeading), fontWeight: c.weight ?? 900, fontSize: (c.size ?? 128) * u, lineHeight: 0.98, letterSpacing: `${c.tracking ?? -0.025}em`, color: '#fff', textShadow: '0 8px 40px rgba(0,0,0,0.7)', textWrap: 'balance' as any, textTransform: c.uppercase ? 'uppercase' : undefined}}>
            {String(c.title ?? plan.meta?.title ?? '').split(' ').map((w: string, i: number) => (
              <span key={i} style={{color: hl.includes(w.toLowerCase().replace(/[^\p{L}\p{M}\p{N}]/gu, '')) ? theme.accent : undefined}}>{w} </span>
            ))}
          </div>
        </div>
      </AbsoluteFill>
    </PlanCtx.Provider>
  );
};
