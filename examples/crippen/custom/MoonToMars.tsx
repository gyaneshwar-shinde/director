import React from 'react';
import {AbsoluteFill} from 'remotion';
import {easeInOut, prog, rand, spr} from '../lib/anim';
import {useG} from '../lib/ctx';
import {fontStack} from '../lib/fonts';

/** Project-specific animation: a trajectory drawn Earth -> Moon -> Mars as the speaker names each step.
 *  props: moonAt, marsAt (seconds into the layer when each leg starts). */
const MoonToMars: React.FC<any> = ({moonAt = 0.3, marsAt = 2.2}) => {
  const {frame, fps, W, H, u, theme} = useG();
  const E = {x: W * 0.2, y: H * 0.58}, M = {x: W * 0.52, y: H * 0.4}, R = {x: W * 0.8, y: H * 0.2};
  const leg1 = `M ${E.x} ${E.y} Q ${W * 0.26} ${H * 0.4} ${M.x} ${M.y}`;
  const leg2 = `M ${M.x} ${M.y} Q ${W * 0.84} ${H * 0.38} ${R.x} ${R.y}`;
  const k1 = prog(frame, moonAt * fps, 0.9 * fps, easeInOut);
  const k2 = prog(frame, marsAt * fps, 1.1 * fps, easeInOut);
  const pop = (d: number) => spr(frame, fps, d * fps, {damping: 11, stiffness: 180});
  const body = (p: {x: number; y: number}, r: number, c1: string, c2: string, label: string, sub: string, s: number, left = false) => (
    <g transform={`translate(${p.x}, ${p.y}) scale(${s})`} opacity={Math.min(1, s * 1.5)}>
      <circle r={r * 1.5} fill={c1} opacity={0.18} style={{filter: `blur(${14 * u}px)`}} />
      <circle r={r} fill={`url(#g-${label})`} />
      <defs>
        <radialGradient id={`g-${label}`} cx="35%" cy="30%" r="80%"><stop offset="0%" stopColor={c1} /><stop offset="100%" stopColor={c2} /></radialGradient>
      </defs>
      <text x={left ? -r - 18 * u : r + 18 * u} y={-4 * u} textAnchor={left ? 'end' : 'start'} fill="#fff" fontFamily={fontStack(theme.fontHeading)} fontWeight={900} fontSize={54 * u}>{label}</text>
      <text x={left ? -r - 18 * u : r + 18 * u} y={34 * u} textAnchor={left ? 'end' : 'start'} fill={theme.accent} fontFamily={fontStack(theme.fontMono)} fontWeight={500} fontSize={25 * u}>{sub}</text>
    </g>
  );
  return (
    <AbsoluteFill style={{background: 'radial-gradient(ellipse at 50% 60%, #121a2e 0%, #05070d 75%)'}}>
      <svg width={W} height={H}>
        {Array.from({length: 110}).map((_, i) => (
          <circle key={i} cx={rand(i + 1) * W} cy={rand(i + 500) * H} r={(0.6 + rand(i + 900) * 1.8) * u} fill="#fff" opacity={0.25 + 0.6 * Math.abs(Math.sin(frame / fps * (0.5 + rand(i)) + i))} />
        ))}
        <path d={leg1} fill="none" stroke="rgba(255,255,255,0.16)" strokeWidth={3 * u} strokeDasharray={`${4 * u} ${14 * u}`} />
        <path d={leg2} fill="none" stroke="rgba(255,255,255,0.16)" strokeWidth={3 * u} strokeDasharray={`${4 * u} ${14 * u}`} />
        <path d={leg1} fill="none" stroke={theme.accent} strokeWidth={7 * u} strokeLinecap="round" pathLength={1} strokeDasharray={1} strokeDashoffset={1 - k1} style={{filter: `drop-shadow(0 0 ${10 * u}px ${theme.accent})`}} />
        <path d={leg2} fill="none" stroke={theme.accent} strokeWidth={7 * u} strokeLinecap="round" pathLength={1} strokeDasharray={1} strokeDashoffset={1 - k2} style={{filter: `drop-shadow(0 0 ${10 * u}px ${theme.accent})`}} />
        {body(E, 70 * u, '#6FB7FF', '#143A7A', 'EARTH', '', pop(0))}
        {body(M, 40 * u, '#E3E3E3', '#6E6E76', 'MOON', 'learn to live here', pop(moonAt + 0.7))}
        {body(R, 54 * u, '#FF9A62', '#8A2E12', 'MARS', 'then fly on', pop(marsAt + 0.9), true)}
      </svg>
    </AbsoluteFill>
  );
};

export default MoonToMars;
