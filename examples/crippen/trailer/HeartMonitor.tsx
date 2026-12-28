import React from 'react';
import {AbsoluteFill, interpolate} from 'remotion';
import {useG} from '../lib/ctx';
import {fontStack} from '../lib/fonts';

// One heartbeat of a stylised monitor trace, x and result in 0..1
const beat = (x: number) => {
  const g = (c: number, w: number, a: number) => a * Math.exp(-((x - c) ** 2) / (2 * w * w));
  return g(0.18, 0.028, 0.1) - g(0.275, 0.009, 0.16) + g(0.3, 0.011, 1) - g(0.33, 0.012, 0.28) + g(0.52, 0.045, 0.2);
};

/** Heart-rate moment: the trace runs faster as the number climbs. An illustration of the speaker's own words, not a recording.
 *  props: from, value, label, sub, countAt (s), countDur (s) */
const HeartMonitor: React.FC<any> = ({from = 70, value = 130, label = 'Heart rate', sub, countAt = 0, countDur = 1, durationInFrames}) => {
  const {t, fps, W, H, u, theme} = useG();
  const hr = (s: number) => interpolate(s, [countAt, countAt + countDur], [from, value], {extrapolateLeft: 'clamp', extrapolateRight: 'clamp'});
  const N = 420, span = 2.0;
  // phase = beats elapsed; integrate the rising rate so the trace never jumps
  const phase = (s: number) => {
    let p = 0; const n = 60, a = -span;
    for (let i = 0; i < n; i++) { const ds = (s - a) / n; p += (hr(a + (i + 0.5) * ds) / 60) * ds; }
    return p;
  };
  const p0 = phase(t - span), p1 = phase(t);
  const y0 = H * 0.52, amp = H * 0.12;
  let d = '';
  for (let i = 0; i <= N; i++) {
    const k = i / N, p = p0 + (p1 - p0) * k;
    d += `${i ? 'L' : 'M'}${(k * W * 0.86).toFixed(1)},${(y0 - amp * beat(((p % 1) + 1) % 1)).toFixed(1)}`;
  }
  const thump = Math.exp(-(((p1 % 1) + 1) % 1) * 5);
  const head = y0 - amp * beat(((p1 % 1) + 1) % 1);
  return (
    <AbsoluteFill style={{background: '#050302'}}>
      <AbsoluteFill style={{background: `radial-gradient(ellipse at 50% 45%, rgba(255,60,30,${0.1 + 0.16 * thump}) 0%, rgba(0,0,0,0) 62%)`}} />
      <svg width={W} height={H} style={{position: 'absolute'}}>
        <defs><linearGradient id="hm" x1="0" x2="1"><stop offset="0" stopColor="#FF4A2E" stopOpacity="0" /><stop offset="0.5" stopColor="#FF4A2E" stopOpacity="0.75" /><stop offset="1" stopColor="#FFC2A8" /></linearGradient></defs>
        <path d={d} fill="none" stroke="#FF4A2E" strokeOpacity={0.3} strokeWidth={18 * u} strokeLinejoin="round" style={{filter: `blur(${10 * u}px)`}} />
        <path d={d} fill="none" stroke="url(#hm)" strokeWidth={6 * u} strokeLinejoin="round" />
        <circle cx={W * 0.86} cy={head} r={11 * u} fill="#FFE8DC" style={{filter: `drop-shadow(0 0 ${16 * u}px #FF4A2E)`}} />
      </svg>
      <div style={{position: 'absolute', left: 0, width: W, top: H * 0.215, textAlign: 'center', transform: `scale(${1 + 0.035 * thump + 0.05 * (t * fps / Math.max(durationInFrames, 1))})`}}>
        <div style={{fontFamily: fontStack(theme.fontBody), fontWeight: 600, fontSize: 32 * u, letterSpacing: '0.34em', marginRight: '-0.34em', textTransform: 'uppercase', color: 'rgba(255,255,255,0.75)'}}>{label}</div>
        <div style={{fontFamily: fontStack('Bebas Neue'), fontSize: 330 * u, lineHeight: 1, color: '#fff', fontVariantNumeric: 'tabular-nums', textShadow: `0 0 ${50 * u}px rgba(255,74,46,0.7)`}}>{Math.round(hr(t))}</div>
        {sub ? <div style={{fontFamily: fontStack(theme.fontBody), fontWeight: 500, fontSize: 28 * u, letterSpacing: '0.12em', color: 'rgba(255,255,255,0.6)'}}>{sub}</div> : null}
      </div>
    </AbsoluteFill>
  );
};
export default HeartMonitor;
