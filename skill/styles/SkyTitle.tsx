import React from 'react';
import {AbsoluteFill} from 'remotion';
import {easeOut, easeOutExpo, lerp, prog} from '../lib/anim';
import {useG} from '../lib/ctx';
import {fontStack} from '../lib/fonts';

/** Ink-dark title multiplied into a bright sky, so a silhouette in front of it stays in front. props: lines[{text,size}], y, color, tracking */
const SkyTitle: React.FC<any> = ({lines = [], y = 0.24, color = '#14202E', tracking = 0.02, out = false, durationInFrames}) => {
  const {frame, W, H, u} = useG();
  const k = frame / Math.max(durationInFrames - 1, 1);
  return (
    <AbsoluteFill style={{mixBlendMode: 'multiply', rawEnvelope: 1} as any}>
      <div style={{position: 'absolute', left: 0, width: W, top: y * H, transform: `translateY(-50%) scale(${lerp(1, 1.05, k) * lerp(1.14, 1, prog(frame, 0, 12, easeOutExpo))})`,
        opacity: prog(frame, 0, 5, easeOut) * (out ? 1 - prog(frame, durationInFrames - 7, 6) : 1), display: 'flex', flexDirection: 'column', alignItems: 'center', gap: 4 * u}}>
        {lines.map((l: any, i: number) => (
          <div key={i} style={{fontFamily: fontStack('Bebas Neue'), fontSize: l.size * u, lineHeight: 0.9, color, letterSpacing: `${l.tracking ?? tracking}em`, marginRight: `${-(l.tracking ?? tracking)}em`, whiteSpace: 'nowrap', textTransform: 'uppercase'}}>{l.text}</div>
        ))}
      </div>
    </AbsoluteFill>
  );
};
export default SkyTitle;
