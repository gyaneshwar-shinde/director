import React from 'react';

export type Grade = {
  exposure?: number; contrast?: number; saturation?: number; temperature?: number; tint?: number;
  gamma?: number; lift?: number; fade?: number; highlights?: number; shadows?: number;
  shadowTint?: [number, number, number]; highlightTint?: [number, number, number];
};

const N = 33;
const sCurve = (v: number, c: number) => {
  // filmic contrast around a mid-grey pivot; c=1 is neutral
  const p = 0.45;
  if (c === 1) return v;
  return v < p ? p * Math.pow(v / p, c) : 1 - (1 - p) * Math.pow((1 - v) / (1 - p), c);
};

const table = (g: Grade, ch: 0 | 1 | 2) => {
  const gain = Math.pow(2, g.exposure ?? 0);
  const temp = g.temperature ?? 0;
  const tint = g.tint ?? 0;
  const chGain = ch === 0 ? 1 + temp * 0.18 : ch === 2 ? 1 - temp * 0.18 : 1 - tint * 0.12;
  const out: string[] = [];
  for (let i = 0; i < N; i++) {
    let v = i / (N - 1);
    v = Math.pow(v, 1 / (g.gamma ?? 1));
    v = v * gain * chGain;
    // soft shoulder: highlights roll off instead of clipping when exposure is lifted
    const knee = 0.72;
    if (v > knee) v = knee + (1 - knee) * Math.tanh((v - knee) / (1 - knee));
    v = v + (g.shadows ?? 0) * 0.25 * Math.pow(1 - Math.min(v, 1), 3) + (g.highlights ?? 0) * 0.25 * Math.pow(Math.min(v, 1), 3);
    v = sCurve(Math.min(Math.max(v, 0), 1), g.contrast ?? 1);
    v = v + (g.lift ?? 0) * (1 - v);
    const f = g.fade ?? 0;
    v = f + v * (1 - f);
    if (g.shadowTint) v += (g.shadowTint[ch] - 0.5) * 0.25 * Math.pow(1 - v, 2);
    if (g.highlightTint) v += (g.highlightTint[ch] - 0.5) * 0.25 * Math.pow(v, 2);
    out.push(Math.min(Math.max(v, 0), 1).toFixed(4));
  }
  return out.join(' ');
};

export const isNeutral = (g?: Grade | null) => !g || Object.keys(g).length === 0;

/** Primary colour correction + creative grade as one SVG filter (curves per channel, then saturation). */
export const GradeFilter: React.FC<{id: string; grade: Grade}> = ({id, grade}) => (
  <svg width="0" height="0" style={{position: 'absolute'}}>
    <filter id={id} colorInterpolationFilters="sRGB" x="0" y="0" width="100%" height="100%">
      <feComponentTransfer>
        <feFuncR type="table" tableValues={table(grade, 0)} />
        <feFuncG type="table" tableValues={table(grade, 1)} />
        <feFuncB type="table" tableValues={table(grade, 2)} />
      </feComponentTransfer>
      <feColorMatrix type="saturate" values={String(grade.saturation ?? 1)} />
    </filter>
  </svg>
);
