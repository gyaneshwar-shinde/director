import {geoGraticule10, geoInterpolate, geoMercator, geoNaturalEarth1, geoOrthographic, geoPath} from 'd3-geo';
import React, {useMemo} from 'react';
import {AbsoluteFill} from 'remotion';
import {feature} from 'topojson-client';
import world110 from 'world-atlas/countries-110m.json';
import world50 from 'world-atlas/countries-50m.json';
import {easeInOut, easeOutExpo, lerp, prog, spr} from '../lib/anim';
import {body, heading, region, useG} from '../lib/ctx';
import {fontStack} from '../lib/fonts';

/** Animated map (Natural Earth data, public domain). props:
 *  style: globe|flat|mercator, focus{lon,lat,scale}, from{lon,lat,scale} (camera move), highlight[names|ids],
 *  pins[{lon,lat,label}], arcs[{from:[lon,lat],to:[lon,lat]}], title, source, detail(110|50), pos, bg */
export const Map: React.FC<any> = ({style = 'globe', focus = {lon: 0, lat: 20, scale: 1}, from, highlight = [], pins = [], arcs = [], title, source, detail, pos = 'full', bg = 'solid', moveDur, land, ocean, labels = true}) => {
  const g = useG();
  const {frame, fps, theme, u, dur} = g;
  const box = region(pos, g) as any;
  const w = box.width as number, h = box.height as number;
  const topo: any = (detail ?? ((focus.scale ?? 1) > 2.2 ? 50 : 110)) === 50 ? world50 : world110;
  const countries = useMemo(() => (feature(topo, topo.objects.countries) as any).features, [topo]);
  const md = (moveDur ?? Math.min(2.2, (dur / fps) * 0.6)) * fps;
  const k = easeInOut(prog(frame, 0, md, (t) => t));
  const a = from ?? {lon: focus.lon - (style === 'globe' ? 70 : 0), lat: focus.lat, scale: (focus.scale ?? 1) * (style === 'globe' ? 0.82 : 0.6)};
  const lon = lerp(a.lon, focus.lon, k), lat = lerp(a.lat ?? focus.lat, focus.lat, k), sc = lerp(a.scale ?? 1, focus.scale ?? 1, k);
  const base = Math.min(w, h);
  const proj =
    style === 'globe'
      ? geoOrthographic().scale(base * 0.42 * sc).translate([w / 2, h / 2]).rotate([-lon, -lat]).clipAngle(90)
      : (style === 'mercator' ? geoMercator() : geoNaturalEarth1()).scale((style === 'mercator' ? w / 6.3 : w / 5.6) * sc).translate([w / 2, h / 2]).rotate([-lon, 0]).center([0, lat]);
  const path = geoPath(proj as any);
  const hl = highlight.map((x: any) => String(x).toLowerCase());
  const isHl = (f: any) => hl.includes(String(f.id)) || hl.includes(String(f.properties?.name ?? '').toLowerCase());
  const hk = prog(frame, md * 0.55, 14, easeOutExpo);
  const landC = land ?? '#2B3140', oceanC = ocean ?? '#0D1118';
  return (
    <AbsoluteFill style={bg === 'solid' ? {background: theme.bg} : bg === 'dim' ? {background: 'rgba(0,0,0,0.7)'} : undefined}>
      <div style={{...box}}>
        <svg width={w} height={h} style={{overflow: 'visible'}}>
          {style === 'globe' ? (
            <>
              <defs>
                <radialGradient id="globe-shade" cx="35%" cy="30%" r="75%">
                  <stop offset="0%" stopColor="#ffffff" stopOpacity={0.14} />
                  <stop offset="60%" stopColor="#000000" stopOpacity={0} />
                  <stop offset="100%" stopColor="#000000" stopOpacity={0.55} />
                </radialGradient>
              </defs>
              <circle cx={w / 2} cy={h / 2} r={base * 0.42 * sc + 14 * u} fill="none" stroke={theme.accent2} strokeOpacity={0.25} strokeWidth={22 * u} style={{filter: `blur(${18 * u}px)`}} />
              <path d={path({type: 'Sphere'} as any) ?? ''} fill={oceanC} />
            </>
          ) : null}
          <path d={path(geoGraticule10()) ?? ''} fill="none" stroke="rgba(255,255,255,0.07)" strokeWidth={1} />
          {countries.map((f: any, i: number) => {
            const d = path(f);
            if (!d) return null;
            const on = isHl(f);
            return <path key={i} d={d} fill={on ? theme.accent : landC} fillOpacity={on ? lerp(0.0, 1, hk) : 1} stroke={on ? theme.accent : 'rgba(255,255,255,0.16)'} strokeWidth={on ? 2 * u : 0.8} style={on ? {filter: `drop-shadow(0 0 ${14 * u * hk}px ${theme.accent})`} : undefined} />;
          })}
          {countries.filter(isHl).map((f: any, i: number) => {
            const d = path(f);
            return d ? <path key={`b${i}`} d={d} fill={landC} fillOpacity={1 - hk} stroke="none" /> : null;
          })}
          {style === 'globe' ? <path d={path({type: 'Sphere'} as any) ?? ''} fill="url(#globe-shade)" /> : null}
          {arcs.map((arc: any, i: number) => {
            const ak = prog(frame, md * 0.6 + i * 6, 22, easeInOut);
            const interp = geoInterpolate(arc.from, arc.to);
            const n = 48;
            const coords = Array.from({length: Math.max(2, Math.round(n * ak) + 1)}, (_, j) => interp(Math.min(j / n, ak)));
            const d = path({type: 'LineString', coordinates: coords} as any);
            return d && ak > 0 ? <path key={`a${i}`} d={d} fill="none" stroke={arc.color ?? theme.accent2} strokeWidth={5 * u} strokeLinecap="round" style={{filter: `drop-shadow(0 0 ${8 * u}px ${arc.color ?? theme.accent2})`}} /> : null;
          })}
          {pins.map((p: any, i: number) => {
            const xy = proj([p.lon, p.lat]);
            const visible = style !== 'globe' || path({type: 'Point', coordinates: [p.lon, p.lat]} as any);
            if (!xy || !visible) return null;
            const pk = spr(frame, fps, md * 0.6 + i * 5, {damping: 10, stiffness: 200});
            const pulse = ((frame / fps) * 0.9 + i * 0.3) % 1;
            return (
              <g key={`p${i}`} transform={`translate(${xy[0]}, ${xy[1]})`} opacity={Math.min(1, pk * 2)}>
                <circle r={(14 + pulse * 40) * u} fill="none" stroke={p.color ?? theme.accent} strokeWidth={3 * u} opacity={1 - pulse} />
                <circle r={12 * u * pk} fill={p.color ?? theme.accent} stroke="#000" strokeWidth={3 * u} />
                {p.label && labels ? (
                  <text x={22 * u} y={10 * u} fill="#fff" fontSize={34 * u} fontWeight={800} fontFamily={fontStack(theme.fontHeading)} style={{paintOrder: 'stroke'}} stroke="rgba(0,0,0,0.85)" strokeWidth={8 * u}>{p.label}</text>
                ) : null}
              </g>
            );
          })}
        </svg>
      </div>
      {title ? (
        <div style={{position: 'absolute', left: g.safeBox.left, top: g.safeBox.top, width: g.safeBox.width, ...heading(theme, u, 64), textShadow: '0 4px 30px rgba(0,0,0,0.8)', opacity: prog(frame, 4, 12), textWrap: 'balance' as any}}>{title}</div>
      ) : null}
      {source ? (
        <div style={{position: 'absolute', left: g.safeBox.left, bottom: g.H - g.safeBox.top - g.safeBox.height, ...body(theme, u, 22), fontFamily: fontStack(theme.fontMono), color: theme.muted}}>Source: {source}</div>
      ) : null}
    </AbsoluteFill>
  );
};
