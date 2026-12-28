import React from 'react';
import {AbsoluteFill} from 'remotion';
import {easeInOut, easeOut, easeOutExpo, fmtNumber, lerp, prog, spr} from '../lib/anim';
import {body, flex, heading, region, useG} from '../lib/ctx';
import {fontStack} from '../lib/fonts';

const Panel: React.FC<{g: any; pos: any; bg: any; children: React.ReactNode; fallback?: string; pad?: number}> = ({g, pos, bg, children, fallback = 'center', pad = 44}) => {
  const {theme, u} = g;
  const card = bg === undefined || bg === 'card';
  return (
    <AbsoluteFill style={bg === 'solid' ? {background: theme.bg} : bg === 'dim' ? {background: 'rgba(0,0,0,0.6)'} : typeof bg === 'string' && !['none', 'card'].includes(bg) ? {background: bg} : undefined}>
      <div style={{...region(pos, g, fallback), display: 'flex', alignItems: 'center', justifyContent: 'center'}}>
        <div style={{width: '100%', ...(card ? {background: theme.surface, borderRadius: theme.radius * 1.4 * u, padding: pad * u, backdropFilter: 'blur(24px)', WebkitBackdropFilter: 'blur(24px)',
          border: `${1.5 * u}px solid rgba(255,255,255,0.10)`, boxShadow: '0 30px 90px rgba(0,0,0,0.45)'} : {})}}>
          {children}
        </div>
      </div>
    </AbsoluteFill>
  );
};

const Source: React.FC<{g: any; text?: string}> = ({g, text}) =>
  text ? (
    <div style={{...body(g.theme, g.u, 22), fontFamily: fontStack(g.theme.fontMono), color: g.theme.muted, marginTop: 22 * g.u, opacity: prog(g.frame, 16, 12)}}>Source: {text}</div>
  ) : null;

/** Count-up statistic. props: value, from, prefix, suffix, decimals, label, sub, source, pos, bg, size */
export const Stat: React.FC<any> = ({value = 0, from = 0, prefix = '', suffix = '', decimals = 0, label, sub, source, pos = 'center', bg = 'none', size = 220, color, countDur = 1.1, align = 'center', locale = 'en-US', text}) => {
  const g = useG();
  const {theme, u, frame, fps} = g;
  const k = prog(frame, 3, countDur * fps, easeOutExpo);
  const v = lerp(from, value, k);
  const pop = spr(frame, fps, 0, {damping: 12, stiffness: 150});
  return (
    <Panel g={g} pos={pos} bg={bg}>
      <div style={{...flex(align), gap: 10 * u}}>
        {label ? <div style={{...body(theme, u, 36), fontFamily: fontStack(theme.fontMono), letterSpacing: '0.14em', textTransform: 'uppercase', color: bg === 'none' ? theme.fg : theme.muted, textShadow: bg === 'none' ? '0 2px 14px rgba(0,0,0,0.9)' : undefined, opacity: prog(frame, 0, 10)}}>{label}</div> : null}
        <div style={{...heading(theme, u, size), fontWeight: 900, color: color ?? theme.accent, fontVariantNumeric: 'tabular-nums', transform: `scale(${lerp(0.8, 1, pop)})`, textShadow: bg === 'none' ? '0 10px 50px rgba(0,0,0,0.6)' : undefined, whiteSpace: 'nowrap'}}>
          {text ?? `${prefix}${fmtNumber(v, decimals, locale)}${suffix}`}
        </div>
        {sub ? <div style={{...body(theme, u, 42), fontWeight: 600, maxWidth: '92%', textWrap: 'balance' as any, opacity: prog(frame, 12, 12), textShadow: bg === 'none' ? '0 4px 24px rgba(0,0,0,0.7)' : undefined}}>{sub}</div> : null}
        <Source g={g} text={source} />
      </div>
    </Panel>
  );
};

/** Animated bar chart. props: title, data[{label,value,color?,highlight?}], unit, prefix, decimals, horizontal, max, source */
export const BarChart: React.FC<any> = ({title, data = [], unit = '', prefix = '', decimals = 0, horizontal, max, source, pos = 'center', bg, stagger = 5}) => {
  const g = useG();
  const {theme, u, frame, fps, vertical} = g;
  const horiz = horizontal ?? vertical;
  const mx = max ?? Math.max(...data.map((d: any) => d.value), 1e-9);
  const grow = (i: number) => spr(frame, fps, 8 + i * stagger, {damping: 18, stiffness: 90});
  const any_hl = data.some((d: any) => d.highlight);
  const col = (d: any) => d.color ?? (d.highlight || !any_hl ? theme.accent : 'rgba(255,255,255,0.32)');
  return (
    <Panel g={g} pos={pos} bg={bg}>
      {title ? <div style={{...heading(theme, u, 50), marginBottom: 30 * u, textWrap: 'balance' as any}}>{title}</div> : null}
      {horiz ? (
        <div style={{display: 'flex', flexDirection: 'column', gap: 22 * u}}>
          {data.map((d: any, i: number) => {
            const k = grow(i);
            return (
              <div key={i}>
                <div style={{display: 'flex', justifyContent: 'space-between', alignItems: 'baseline', marginBottom: 8 * u}}>
                  <div style={{...body(theme, u, 32), fontWeight: 600, opacity: Math.min(1, k * 2)}}>{d.label}</div>
                  <div style={{...body(theme, u, 34), fontWeight: 800, color: col(d), fontVariantNumeric: 'tabular-nums'}}>{prefix}{fmtNumber(d.value * k, decimals)}{unit}</div>
                </div>
                <div style={{height: 26 * u, background: 'rgba(255,255,255,0.09)', borderRadius: 13 * u, overflow: 'hidden'}}>
                  <div style={{height: '100%', width: `${(d.value / mx) * 100 * k}%`, background: col(d), borderRadius: 13 * u}} />
                </div>
              </div>
            );
          })}
        </div>
      ) : (
        <div style={{display: 'flex', alignItems: 'flex-end', gap: 26 * u, height: 420 * u}}>
          {data.map((d: any, i: number) => {
            const k = grow(i);
            return (
              <div key={i} style={{flex: 1, display: 'flex', flexDirection: 'column', alignItems: 'center', justifyContent: 'flex-end', height: '100%'}}>
                <div style={{...body(theme, u, 30), fontWeight: 800, color: col(d), marginBottom: 8 * u, fontVariantNumeric: 'tabular-nums'}}>{prefix}{fmtNumber(d.value * k, decimals)}{unit}</div>
                <div style={{width: '100%', height: `${(d.value / mx) * 78 * k}%`, background: col(d), borderRadius: `${12 * u}px ${12 * u}px 0 0`}} />
                <div style={{...body(theme, u, 26), color: theme.muted, marginTop: 12 * u, textAlign: 'center'}}>{d.label}</div>
              </div>
            );
          })}
        </div>
      )}
      <Source g={g} text={source} />
    </Panel>
  );
};

/** Line chart drawn on over time. props: title, series[{name,color,points[[x,y]]}], xLabels{}, unit, annotate[{x,label}], source, yMin, yMax, area */
export const LineChart: React.FC<any> = ({title, series = [], unit = '', prefix = '', annotate = [], source, pos = 'center', bg, yMin, yMax, area = true, drawDur = 1.6, xFormat, decimals = 0}) => {
  const g = useG();
  const {theme, u, frame, fps} = g;
  const w = 900, h = 460, pl = 90, pr = 30, pt = 20, pb = 56;
  const all = series.flatMap((s: any) => s.points);
  if (all.length === 0) return null;
  const x0 = Math.min(...all.map((p: number[]) => p[0])), x1 = Math.max(...all.map((p: number[]) => p[0]));
  const lo = yMin ?? Math.min(0, ...all.map((p: number[]) => p[1])), hi = yMax ?? Math.max(...all.map((p: number[]) => p[1])) * 1.08;
  const X = (x: number) => pl + ((x - x0) / Math.max(x1 - x0, 1e-9)) * (w - pl - pr);
  const Y = (y: number) => pt + (1 - (y - lo) / Math.max(hi - lo, 1e-9)) * (h - pt - pb);
  const k = prog(frame, 8, drawDur * fps, easeInOut);
  const ticks = [0, 0.25, 0.5, 0.75, 1].map((t) => lo + (hi - lo) * t);
  const xt = [x0, (x0 + x1) / 2, x1];
  const palette = [theme.accent, theme.accent2, '#FF6B6B', '#7AE582'];
  return (
    <Panel g={g} pos={pos} bg={bg}>
      {title ? <div style={{...heading(theme, u, 48), marginBottom: 20 * u, textWrap: 'balance' as any}}>{title}</div> : null}
      <svg viewBox={`0 0 ${w} ${h}`} style={{width: '100%', maxHeight: g.H * 0.58, display: 'block', overflow: 'visible'}}>
        {ticks.map((t, i) => (
          <g key={i}>
            <line x1={pl} x2={w - pr} y1={Y(t)} y2={Y(t)} stroke="rgba(255,255,255,0.10)" strokeWidth={1.5} />
            <text x={pl - 12} y={Y(t) + 7} textAnchor="end" fill="rgba(255,255,255,0.6)" fontSize={21} fontFamily={fontStack(theme.fontMono)}>{prefix}{fmtNumber(t, decimals)}{unit}</text>
          </g>
        ))}
        {xt.map((x, i) => (
          <text key={i} x={X(x)} y={h - 14} textAnchor={i === 0 ? 'start' : i === 2 ? 'end' : 'middle'} fill="rgba(255,255,255,0.6)" fontSize={21} fontFamily={fontStack(theme.fontMono)}>{xFormat === 'raw' ? x : Math.round(x)}</text>
        ))}
        {series.map((s: any, si: number) => {
          const c = s.color ?? palette[si % palette.length];
          const pts = s.points as number[][];
          const d = pts.map((p, i) => `${i ? 'L' : 'M'}${X(p[0]).toFixed(1)},${Y(p[1]).toFixed(1)}`).join(' ');
          let len = 0;
          for (let i = 1; i < pts.length; i++) len += Math.hypot(X(pts[i][0]) - X(pts[i - 1][0]), Y(pts[i][1]) - Y(pts[i - 1][1]));
          // head position along the path
          let acc = 0, hx = X(pts[0][0]), hy = Y(pts[0][1]), hv = pts[0][1];
          for (let i = 1; i < pts.length; i++) {
            const seg = Math.hypot(X(pts[i][0]) - X(pts[i - 1][0]), Y(pts[i][1]) - Y(pts[i - 1][1]));
            if (acc + seg >= len * k) {
              const f = seg ? (len * k - acc) / seg : 0;
              hx = lerp(X(pts[i - 1][0]), X(pts[i][0]), f); hy = lerp(Y(pts[i - 1][1]), Y(pts[i][1]), f); hv = lerp(pts[i - 1][1], pts[i][1], f);
              break;
            }
            acc += seg; hx = X(pts[i][0]); hy = Y(pts[i][1]); hv = pts[i][1];
          }
          const clipId = `lc-${g.plan?.meta?.title?.length ?? 0}-${si}-${pts.length}`;
          return (
            <g key={si}>
              <clipPath id={clipId}><rect x={0} y={0} width={hx} height={h} /></clipPath>
              {area && si === 0 ? <path d={`${d} L${X(pts[pts.length - 1][0])},${Y(lo)} L${X(pts[0][0])},${Y(lo)} Z`} fill={c} opacity={0.16} clipPath={`url(#${clipId})`} /> : null}
              <path d={d} fill="none" stroke={c} strokeWidth={6} strokeLinecap="round" strokeLinejoin="round" strokeDasharray={len} strokeDashoffset={len * (1 - k)} />
              <circle cx={hx} cy={hy} r={10} fill={c} stroke="#000" strokeWidth={3} opacity={k > 0.01 ? 1 : 0} />
              {si === 0 || series.length < 3 ? (
                <text x={Math.min(hx + 16, w - pr)} y={hy - 16} textAnchor={hx > w * 0.75 ? 'end' : 'start'} fill={c} fontSize={30} fontWeight={800} fontFamily={fontStack(theme.fontHeading)} opacity={k > 0.02 ? 1 : 0}>
                  {s.name && series.length > 1 ? `${s.name} ` : ''}{prefix}{fmtNumber(hv, decimals)}{unit}
                </text>
              ) : null}
            </g>
          );
        })}
        {annotate.map((a: any, i: number) => {
          const shown = prog(frame, 8 + drawDur * fps * ((a.x - x0) / Math.max(x1 - x0, 1e-9)), 8);
          return (
            <g key={i} opacity={shown}>
              <line x1={X(a.x)} x2={X(a.x)} y1={pt} y2={h - pb} stroke="rgba(255,255,255,0.5)" strokeDasharray="6 8" strokeWidth={2} />
              <text x={X(a.x) + 10} y={pt + 22} fill="#fff" fontSize={22} fontFamily={fontStack(theme.fontBody)} fontWeight={600}>{a.label}</text>
            </g>
          );
        })}
      </svg>
      <Source g={g} text={source} />
    </Panel>
  );
};

/** Horizontal or vertical timeline of dated events. props: title, events[{date,label}], pos, bg, source */
export const Timeline: React.FC<any> = ({title, events = [], pos = 'center', bg, source, interval}) => {
  const g = useG();
  const {theme, u, frame, fps, dur, vertical} = g;
  const step = interval ? interval * fps : Math.min(22, (dur * 0.65) / Math.max(events.length, 1));
  const lineK = prog(frame, 4, step * events.length + 6, easeOut);
  return (
    <Panel g={g} pos={pos} bg={bg}>
      {title ? <div style={{...heading(theme, u, 50), marginBottom: 34 * u}}>{title}</div> : null}
      <div style={{position: 'relative', display: 'flex', flexDirection: vertical ? 'column' : 'row', gap: (vertical ? 34 : 20) * u}}>
        <div style={{position: 'absolute', background: 'rgba(255,255,255,0.14)', ...(vertical ? {left: 13 * u, top: 8 * u, bottom: 8 * u, width: 4 * u} : {top: 13 * u, left: 0, right: 0, height: 4 * u})}}>
          <div style={{background: theme.accent, ...(vertical ? {width: '100%', height: `${lineK * 100}%`} : {height: '100%', width: `${lineK * 100}%`})}} />
        </div>
        {events.map((e: any, i: number) => {
          const d = 6 + i * step;
          const k = spr(frame, fps, d, {damping: 13, stiffness: 190});
          const on = frame >= d;
          return (
            <div key={i} style={{flex: 1, display: 'flex', flexDirection: vertical ? 'row' : 'column', gap: 18 * u, alignItems: vertical ? 'flex-start' : 'flex-start', zIndex: 1}}>
              <div style={{width: 30 * u, height: 30 * u, minWidth: 30 * u, borderRadius: 15 * u, background: on ? theme.accent : '#3a3d46', border: `${4 * u}px solid ${theme.bg}`, transform: `scale(${on ? lerp(0.4, 1, k) : 0.6})`}} />
              <div style={{opacity: Math.min(1, Math.max(0, (frame - d) / 5)), transform: `translate${vertical ? 'X' : 'Y'}(${(1 - k) * 16 * u}px)`}}>
                <div style={{...heading(theme, u, 40), color: theme.accent, fontVariantNumeric: 'tabular-nums'}}>{e.date}</div>
                <div style={{...body(theme, u, 30), marginTop: 4 * u}}>{e.label}</div>
              </div>
            </div>
          );
        })}
      </div>
      <Source g={g} text={source} />
    </Panel>
  );
};

/** Side-by-side comparison. props: left{title,value,sub}, right{...}, vs, title, source */
export const Comparison: React.FC<any> = ({title, left = {}, right = {}, vs = 'vs', pos = 'center', bg, source}) => {
  const g = useG();
  const {theme, u, frame, fps} = g;
  const side = (d: any, i: number) => {
    const k = spr(frame, fps, 6 + i * 8, {damping: 14, stiffness: 150});
    return (
      <div style={{flex: 1, ...flex('center'), gap: 8 * u, transform: `translateX(${(1 - k) * (i ? 60 : -60) * u}px)`, opacity: Math.min(1, k * 1.5)}}>
        <div style={{...body(theme, u, 30), color: theme.muted, textTransform: 'uppercase', letterSpacing: '0.1em', fontFamily: fontStack(theme.fontMono)}}>{d.title}</div>
        <div style={{...heading(theme, u, 96), color: d.color ?? (i ? theme.accent2 : theme.accent), fontWeight: 900}}>{d.value}</div>
        {d.sub ? <div style={{...body(theme, u, 28)}}>{d.sub}</div> : null}
      </div>
    );
  };
  return (
    <Panel g={g} pos={pos} bg={bg}>
      {title ? <div style={{...heading(theme, u, 46), marginBottom: 26 * u, textAlign: 'center'}}>{title}</div> : null}
      <div style={{display: 'flex', alignItems: 'center', gap: 16 * u}}>
        {side(left, 0)}
        <div style={{...heading(theme, u, 36), color: theme.muted, opacity: prog(frame, 10, 8)}}>{vs}</div>
        {side(right, 1)}
      </div>
      <Source g={g} text={source} />
    </Panel>
  );
};

/** Node-and-arrow explainer diagram. props: nodes[{id,label,x,y,color?}] (x,y in 0..1), edges[{from,to,label?}], title */
export const Diagram: React.FC<any> = ({title, nodes = [], edges = [], pos = 'center', bg, source, interval = 0.35, aspect = 0.62}) => {
  const g = useG();
  const {theme, u, frame, fps} = g;
  const w = 1000, h = w * aspect;
  const by: Record<string, any> = Object.fromEntries(nodes.map((n: any) => [n.id, n]));
  const order = nodes.map((n: any) => n.id);
  const step = interval * fps;
  return (
    <Panel g={g} pos={pos} bg={bg}>
      {title ? <div style={{...heading(theme, u, 48), marginBottom: 16 * u}}>{title}</div> : null}
      <svg viewBox={`0 0 ${w} ${h}`} style={{width: '100%', maxHeight: g.H * 0.58, display: 'block', overflow: 'visible'}}>
        <defs>
          <marker id="dg-arrow" viewBox="0 0 10 10" refX="9" refY="5" markerWidth="7" markerHeight="7" orient="auto-start-reverse">
            <path d="M0,0 L10,5 L0,10 z" fill="rgba(255,255,255,0.75)" />
          </marker>
        </defs>
        {edges.map((e: any, i: number) => {
          const a = by[e.from], b = by[e.to];
          if (!a || !b) return null;
          const d0 = 8 + Math.max(order.indexOf(e.from), order.indexOf(e.to)) * step;
          const k = prog(frame, d0, 12, easeOut);
          const ax = a.x * w, ay = a.y * h, bx = b.x * w, by_ = b.y * h;
          const dx = bx - ax, dy = by_ - ay, L = Math.hypot(dx, dy) || 1;
          const pad = 84;
          const sx = ax + (dx / L) * pad, sy = ay + (dy / L) * pad * 0.55, ex = bx - (dx / L) * pad, ey = by_ - (dy / L) * pad * 0.55;
          return (
            <g key={i} opacity={k > 0 ? 1 : 0}>
              <line x1={sx} y1={sy} x2={lerp(sx, ex, k)} y2={lerp(sy, ey, k)} stroke="rgba(255,255,255,0.75)" strokeWidth={4} markerEnd={k > 0.95 ? 'url(#dg-arrow)' : undefined} />
              {e.label ? <text x={(sx + ex) / 2} y={(sy + ey) / 2 - 12} textAnchor="middle" fill={theme.accent} fontSize={22} fontFamily={fontStack(theme.fontMono)} opacity={k}>{e.label}</text> : null}
            </g>
          );
        })}
        {nodes.map((n: any, i: number) => {
          const k = spr(frame, fps, 4 + i * step, {damping: 12, stiffness: 170});
          const lines = String(n.label).split('\n');
          return (
            <g key={n.id} transform={`translate(${n.x * w}, ${n.y * h}) scale(${k})`}>
              <rect x={-82} y={-44} width={164} height={88} rx={18} fill={n.color ?? theme.surface} stroke={n.highlight ? theme.accent : 'rgba(255,255,255,0.22)'} strokeWidth={n.highlight ? 4 : 2} />
              {lines.map((ln, li) => (
                <text key={li} x={0} y={8 + (li - (lines.length - 1) / 2) * 28} textAnchor="middle" fill={theme.fg} fontSize={24} fontWeight={700} fontFamily={fontStack(theme.fontBody)}>{ln}</text>
              ))}
            </g>
          );
        })}
      </svg>
      <Source g={g} text={source} />
    </Panel>
  );
};
