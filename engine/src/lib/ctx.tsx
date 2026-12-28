import React, {createContext, useContext} from 'react';
import {useCurrentFrame, useVideoConfig} from 'remotion';
import {fontStack} from './fonts';

export type Theme = {
  fontHeading: string; fontBody: string; fontMono: string;
  bg: string; fg: string; muted: string; accent: string; accent2: string; surface: string;
  radius: number; headingWeight: number; headingCase: 'none' | 'uppercase'; headingTracking: number;
};

export const defaultTheme: Theme = {
  fontHeading: 'Inter', fontBody: 'Inter', fontMono: 'JetBrains Mono',
  bg: '#0B0C10', fg: '#FFFFFF', muted: 'rgba(255,255,255,0.62)', accent: '#FFD400', accent2: '#4CC9F0',
  surface: 'rgba(14,16,22,0.78)', radius: 22, headingWeight: 800, headingCase: 'none', headingTracking: -0.02,
};

export type Safe = {top: number; bottom: number; left: number; right: number};
export const PlanCtx = createContext<{theme: Theme; safe: Safe; plan: any}>({
  theme: defaultTheme, safe: {top: 0.1, bottom: 0.1, left: 0.06, right: 0.06}, plan: null,
});

/** Everything a graphic needs: local frame, timing, canvas size, a resolution-independent unit, theme. */
export const useG = () => {
  const frame = useCurrentFrame();
  const {fps, width: W, height: H, durationInFrames: dur} = useVideoConfig();
  const {theme, safe, plan} = useContext(PlanCtx);
  const u = Math.min(W, H) / 1080;            // 1u = 1px on a 1080-wide canvas
  const vertical = H > W * 1.2;
  const safeBox = {left: W * safe.left, top: H * safe.top, width: W * (1 - safe.left - safe.right), height: H * (1 - safe.top - safe.bottom)};
  return {frame, fps, W, H, dur, u, theme, safe, safeBox, vertical, plan, t: frame / fps};
};

export const heading = (theme: Theme, u: number, size: number): React.CSSProperties => ({
  fontFamily: fontStack(theme.fontHeading), fontWeight: theme.headingWeight, fontSize: size * u,
  letterSpacing: `${theme.headingTracking}em`, textTransform: theme.headingCase, lineHeight: 1.04, color: theme.fg,
});
export const body = (theme: Theme, u: number, size: number): React.CSSProperties => ({
  fontFamily: fontStack(theme.fontBody), fontWeight: 500, fontSize: size * u, lineHeight: 1.25, color: theme.fg,
});

/** Named or fractional placement inside the platform safe area. */
export const region = (pos: any, g: ReturnType<typeof useG>, fallback = 'center'): React.CSSProperties => {
  const {W, H, safeBox: s} = g;
  const p = pos ?? fallback;
  if (typeof p === 'object') {
    return {position: 'absolute', left: (p.x ?? 0) * W, top: (p.y ?? 0) * H, width: (p.w ?? 1) * W, height: (p.h ?? 1) * H};
  }
  const base: React.CSSProperties = {position: 'absolute', left: s.left, width: s.width};
  switch (p) {
    case 'full': return {position: 'absolute', left: 0, top: 0, width: W, height: H};
    case 'safe': return {...base, top: s.top, height: s.height};
    case 'top': return {...base, top: s.top, height: s.height * 0.3};
    case 'upper': return {...base, top: s.top + s.height * 0.08, height: s.height * 0.42};
    case 'bottom': return {...base, top: s.top + s.height * 0.7, height: s.height * 0.3};
    case 'lower': return {...base, top: s.top + s.height * 0.5, height: s.height * 0.42};
    case 'lower-third': return {...base, top: s.top + s.height * 0.72, height: s.height * 0.2};
    case 'top-half': return {position: 'absolute', left: 0, top: 0, width: W, height: H / 2};
    case 'bottom-half': return {position: 'absolute', left: 0, top: H / 2, width: W, height: H / 2};
    default: return {...base, top: s.top + s.height * 0.2, height: s.height * 0.6};
  }
};

export const flex = (align: string = 'center', justify: string = 'center'): React.CSSProperties => ({
  display: 'flex', flexDirection: 'column',
  alignItems: align === 'left' ? 'flex-start' : align === 'right' ? 'flex-end' : 'center',
  justifyContent: justify === 'top' ? 'flex-start' : justify === 'bottom' ? 'flex-end' : 'center',
  textAlign: align as any,
});

/** What sits between a graphic and the footage under it. */
export const scrim = (kind: any, theme: any): React.CSSProperties => {
  if (!kind || kind === 'none') return {};
  if (kind === 'solid') return {background: theme.bg};
  if (kind === 'dim') return {background: 'rgba(0,0,0,0.55)'};
  if (kind === 'gradient') return {background: `linear-gradient(180deg, rgba(0,0,0,0) 0%, rgba(0,0,0,0.78) 100%)`};
  if (kind === 'blur') return {backdropFilter: 'blur(28px) brightness(0.55)', WebkitBackdropFilter: 'blur(28px) brightness(0.55)'};
  return {background: kind};
};
