import {Easing, interpolate, spring} from 'remotion';

export const clamp = {extrapolateLeft: 'clamp', extrapolateRight: 'clamp'} as const;
export const lerp = (a: number, b: number, t: number) => a + (b - a) * t;
export const easeOut = Easing.out(Easing.cubic);
export const easeInOut = Easing.inOut(Easing.cubic);
const expoOut = Easing.out(Easing.exp);
/** Exponential ease-out that lands exactly on 1 (the raw curve stops at 0.999, which made counters end a fraction short of the true figure). */
export const easeOutExpo = (t: number) => (t >= 1 ? 1 : expoOut(t));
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
    else if (type === 'wipe-left') clipPath = `inset(0 0 0 ${inv * 100}%)`;
    else if (type === 'wipe-down') clipPath = `inset(0 0 ${inv * 100}% 0)`;
    else if (type === 'iris') clipPath = `circle(${k * 75}% at 50% 50%)`;
    else if (type === 'diagonal') clipPath = `polygon(0 0, ${k * 200}% 0, 0 ${k * 200}%)`;
    else if (type === 'split') clipPath = `inset(${inv * 50}% 0 ${inv * 50}% 0)`;
    else if (type === 'blinds') clipPath = `polygon(${[0, 1, 2, 3, 4, 5].map((i) => `0 ${i * 16.67}%, 100% ${i * 16.67}%, 100% ${i * 16.67 + k * 16.67}%, 0 ${i * 16.67 + k * 16.67}%`).join(', ')})`;
  };
  apply(eType, a, 1);
  if (frame > total - xDur) apply(xType, b, -1);
  const MASKS = ['wipe', 'wipe-up', 'wipe-left', 'wipe-down', 'iris', 'diagonal', 'split', 'blinds'];
  const hard = MASKS.includes(eType);
  return {
    opacity: Math.min(hard ? 1 : a, MASKS.includes(xType) && xType !== 'wipe-up' ? 1 : b),      // wipe-up exits keep their fade, as before
    transform: transform || undefined,
    filter: filter || undefined,
    clipPath,
  };
};

export const fmtNumber = (v: number, decimals = 0, locale = 'en-US') =>
  v.toLocaleString(locale, {minimumFractionDigits: decimals, maximumFractionDigits: decimals});
