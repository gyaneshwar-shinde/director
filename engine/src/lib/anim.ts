import {Easing, interpolate, spring} from 'remotion';

export const clamp = {extrapolateLeft: 'clamp', extrapolateRight: 'clamp'} as const;
export const lerp = (a: number, b: number, t: number) => a + (b - a) * t;
export const easeOut = Easing.out(Easing.cubic);
export const easeInOut = Easing.inOut(Easing.cubic);
export const easeOutExpo = Easing.out(Easing.exp);
export const easeOutBack = Easing.out(Easing.back(1.6));

/** 0..1 progress between two frames with easing. */
export const prog = (frame: number, start: number, dur: number, easing: (t: number) => number = easeOut) =>
  interpolate(frame, [start, start + Math.max(dur, 1)], [0, 1], {...clamp, easing});

export const spr = (frame: number, fps: number, delay = 0, cfg: {damping?: number; stiffness?: number; mass?: number} = {}) =>
  spring({frame: frame - delay, fps, config: {damping: 16, stiffness: 140, mass: 0.8, ...cfg}});

/** Deterministic pseudo-random in [0,1). */
export const rand = (seed: number) => {
  const x = Math.sin(seed * 127.1 + 311.7) * 43758.5453;
  return x - Math.floor(x);
};

export type Enter = {type?: string; dur?: number} | undefined;

/** Standard enter/exit envelope used by every graphic so motion stays consistent. Returns CSS. */
export const envelope = (frame: number, total: number, fps: number, enter?: Enter, exit?: Enter): React.CSSProperties => {
  const eType = enter?.type ?? 'fade';
  const xType = exit?.type ?? 'fade';
  const eDur = Math.round((enter?.dur ?? 0.3) * fps);
  const xDur = Math.round((exit?.dur ?? 0.25) * fps);
  const a = eType === 'none' ? 1 : prog(frame, 0, eDur, easeOutExpo);
  const b = xType === 'none' ? 1 : 1 - prog(frame, total - xDur, xDur, Easing.in(Easing.cubic));
  let transform = '';
  let filter = '';
  let clipPath: string | undefined;
  const apply = (type: string, k: number, dir: 1 | -1) => {
    const inv = 1 - k;
    if (type === 'slide-up') transform += ` translateY(${inv * 60 * dir}px)`;
    else if (type === 'slide-down') transform += ` translateY(${-inv * 60 * dir}px)`;
    else if (type === 'slide-left') transform += ` translateX(${inv * 90 * dir}px)`;
    else if (type === 'slide-right') transform += ` translateX(${-inv * 90 * dir}px)`;
    else if (type === 'scale') transform += ` scale(${lerp(0.86, 1, k)})`;
    else if (type === 'zoom') transform += ` scale(${lerp(1.18, 1, k)})`;
    else if (type === 'blur') filter += ` blur(${inv * 18}px)`;
    else if (type === 'wipe') clipPath = `inset(0 ${inv * 100}% 0 0)`;
    else if (type === 'wipe-up') clipPath = `inset(${inv * 100}% 0 0 0)`;
  };
  apply(eType, a, 1);
  if (frame > total - xDur) apply(xType, b, -1);
  const hard = eType === 'wipe' || eType === 'wipe-up';
  return {
    opacity: Math.min(hard ? 1 : a, xType === 'wipe' ? 1 : b),
    transform: transform || undefined,
    filter: filter || undefined,
    clipPath,
  };
};

export const fmtNumber = (v: number, decimals = 0, locale = 'en-US') =>
  v.toLocaleString(locale, {minimumFractionDigits: decimals, maximumFractionDigits: decimals});
