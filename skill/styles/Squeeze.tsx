import React from 'react';
import {AbsoluteFill} from 'remotion';
import {easeOutExpo, lerp, prog} from '../lib/anim';
import {useG} from '../lib/ctx';

/** The frame closing in: black bars that jump tighter on every cut. props: steps[{t(sec), gap(0..1 of height)}], y(centre) */
const Squeeze: React.FC<any> = ({steps = [], y = 0.42}) => {
  const {frame, fps, H} = useG();
  let gap = 1;
  for (const s of steps) gap = lerp(gap, s.gap, prog(frame, Math.round(s.t * fps), 5, easeOutExpo));
  const top = Math.max(y * H - (gap * H) / 2, 0) * (gap < 1 ? 1 : 0);
  const bottom = Math.max(H - (y * H + (gap * H) / 2), 0) * (gap < 1 ? 1 : 0);
  return (
    <AbsoluteFill>
      <div style={{position: 'absolute', left: 0, right: 0, top: 0, height: top, background: '#000'}} />
      <div style={{position: 'absolute', left: 0, right: 0, bottom: 0, height: bottom, background: '#000'}} />
    </AbsoluteFill>
  );
};
export default Squeeze;
