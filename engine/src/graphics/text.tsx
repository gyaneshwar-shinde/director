import React from 'react';
import {AbsoluteFill, interpolate} from 'remotion';
import {easeOut, easeOutExpo, lerp, prog, spr} from '../lib/anim';
import {body, flex, heading, region, scrim, useG} from '../lib/ctx';
import {fontStack} from '../lib/fonts';
import {Glyph} from './icons';

/** Reveals words one by one from behind a mask. The workhorse of kinetic type. */
const Words: React.FC<{text: string; delay?: number; stagger?: number; style?: React.CSSProperties; highlight?: string[]; color?: string; mode?: string}> = ({text, delay = 0, stagger = 3, style, highlight = [], color, mode = 'rise'}) => {
  const {frame, fps, theme} = useG();
  const hl = highlight.map((h) => h.toLowerCase());
  // Indic and Thai scripts stack marks above and below the letters: Latin-tight leading clips them
  const tall = /[\u0900-\u0DFF\u0E00-\u0E7F]/.test(text);
  return (
    <div style={tall ? {...style, lineHeight: 1.34} : style}>
      {text.split('\n').map((ln, li) => (
        <div key={li}>
          {ln.split(' ').map((w, i) => {
            const idx = text.split('\n').slice(0, li).join(' ').split(' ').filter(Boolean).length + i;
            const d = delay + idx * stagger;
            const isHl = hl.includes(w.toLowerCase().replace(/[^\p{L}\p{M}\p{N}]/gu, ''));
            const c = isHl ? color ?? theme.accent : undefined;
            if (mode === 'slam') {
              const s = spr(frame, fps, d, {damping: 11, stiffness: 260, mass: 0.6});
              return (
                <span key={i} style={{display: 'inline-block', marginRight: '0.26em', color: c, transform: `scale(${lerp(2.2, 1, s)})`, opacity: Math.min(1, Math.max(0, (frame - d) / 2))}}>{w}</span>
              );
            }
            if (mode === 'type') {
              return <span key={i} style={{display: 'inline-block', marginRight: '0.26em', color: c, opacity: frame >= d ? 1 : 0}}>{w}</span>;
            }
            if (mode === 'blur') {
              const k = prog(frame, d, 12, easeOut);
              return <span key={i} style={{display: 'inline-block', marginRight: '0.26em', color: c, opacity: k, filter: `blur(${(1 - k) * 14}px)`}}>{w}</span>;
            }
            const k = prog(frame, d, 14, easeOutExpo);
            return (
              <span key={i} style={{display: 'inline-block', overflow: 'hidden', verticalAlign: 'top', marginRight: '0.26em', paddingBottom: tall ? '0.3em' : '0.12em', marginBottom: tall ? '-0.3em' : '-0.12em', paddingTop: tall ? '0.3em' : 0, marginTop: tall ? '-0.3em' : 0}}>
                <span style={{display: 'inline-block', color: c, transform: `translateY(${(1 - k) * 105}%)`}}>{w}</span>
              </span>
            );
          })}
        </div>
      ))}
    </div>
  );
};

/** Title / chapter card. props: text, kicker, sub, mode(rise|slam|type|blur), align, pos, bg, size, highlight[] */
export const Title: React.FC<any> = ({text = '', kicker, sub, mode = 'rise', align = 'center', pos = 'center', bg = 'none', size = 112, highlight = [], justify = 'center', rule = false}) => {
  const g = useG();
  const {theme, u, frame} = g;
  return (
    <AbsoluteFill style={scrim(bg, theme)}>
      <div style={{...region(pos, g), ...flex(align, justify), gap: 22 * u}}>
        {kicker ? (
          <div style={{...body(theme, u, 30), fontFamily: fontStack(theme.fontMono), letterSpacing: '0.18em', textTransform: 'uppercase', color: theme.accent, opacity: prog(frame, 0, 10)}}>{kicker}</div>
        ) : null}
        <Words text={text} mode={mode} delay={kicker ? 5 : 0} highlight={highlight} style={{...heading(theme, u, size), textWrap: 'balance' as any}} />
        {rule ? <div style={{height: 6 * u, width: 160 * u * prog(frame, 10, 16, easeOutExpo), background: theme.accent, borderRadius: 3 * u}} /> : null}
        {sub ? <div style={{...body(theme, u, 40), color: theme.muted, maxWidth: '90%', opacity: prog(frame, 14, 12), transform: `translateY(${(1 - prog(frame, 14, 12, easeOut)) * 18 * u}px)`}}>{sub}</div> : null}
      </div>
    </AbsoluteFill>
  );
};

/** Big on-screen words that punctuate what is being said. props: text|lines[], mode, size, color, highlight[], pos, bg, stagger */
export const KineticText: React.FC<any> = ({text, lines, mode = 'slam', size = 150, color, highlight = [], pos = 'center', bg = 'none', stagger = 4, align = 'center', font, weight, justify = 'center', stroke}) => {
  const g = useG();
  const {theme, u} = g;
  const t = (lines ?? [text ?? '']).join('\n');
  return (
    <AbsoluteFill style={scrim(bg, theme)}>
      <div style={{...region(pos, g), ...flex(align, justify)}}>
        <Words
          text={t} mode={mode} stagger={stagger} highlight={highlight}
          style={{...heading(theme, u, size), fontFamily: fontStack(font ?? theme.fontHeading), fontWeight: weight ?? 900, color: color ?? theme.fg, textWrap: 'balance' as any,
            textShadow: '0 8px 40px rgba(0,0,0,0.5)', WebkitTextStroke: stroke ? `${stroke.width * u}px ${stroke.color}` : undefined, paintOrder: 'stroke fill'}}
        />
      </div>
    </AbsoluteFill>
  );
};

/** Name / role strap. props: name, role, pos, align */
export const LowerThird: React.FC<any> = ({name = '', role, pos, align = 'left', style = 'bar'}) => {
  const g = useG();
  const {theme, u, frame, safeBox, H} = g;
  const k = prog(frame, 0, 16, easeOutExpo);
  const k2 = prog(frame, 6, 16, easeOutExpo);
  const place: React.CSSProperties = pos ? region(pos, g) : {position: 'absolute', left: safeBox.left, width: safeBox.width, top: safeBox.top + safeBox.height * 0.78};
  return (
    <AbsoluteFill>
      <div style={{...place, display: 'flex', justifyContent: align === 'center' ? 'center' : align === 'right' ? 'flex-end' : 'flex-start'}}>
        <div style={{display: 'flex', alignItems: 'stretch', gap: 18 * u}}>
          {style === 'bar' ? <div style={{width: 8 * u, background: theme.accent, borderRadius: 4 * u, transform: `scaleY(${k})`, transformOrigin: 'bottom'}} /> : null}
          <div style={style === 'card' ? {background: theme.surface, padding: `${18 * u}px ${28 * u}px`, borderRadius: theme.radius * u, backdropFilter: 'blur(18px)', clipPath: `inset(0 ${(1 - k) * 100}% 0 0 round ${theme.radius * u}px)`} : {}}>
            <div style={{overflow: 'hidden'}}>
              <div style={{...heading(theme, u, 54), transform: `translateY(${(1 - k) * 100}%)`, textShadow: '0 4px 24px rgba(0,0,0,0.6)'}}>{name}</div>
            </div>
            {role ? (
              <div style={{overflow: 'hidden', marginTop: 6 * u}}>
                <div style={{...body(theme, u, 32), color: theme.muted, transform: `translateY(${(1 - k2) * 100}%)`, textShadow: '0 2px 16px rgba(0,0,0,0.6)'}}>{role}</div>
              </div>
            ) : null}
          </div>
        </div>
      </div>
    </AbsoluteFill>
  );
};

/** Pull quote. props: text, author, role, pos, bg */
export const Quote: React.FC<any> = ({text = '', author, role, pos = 'center', bg = 'dim', size = 66, serif = true}) => {
  const g = useG();
  const {theme, u, frame} = g;
  return (
    <AbsoluteFill style={scrim(bg, theme)}>
      <div style={{...region(pos, g), ...flex('left'), gap: 26 * u}}>
        <div style={{fontFamily: fontStack('Playfair Display'), fontSize: 220 * u, lineHeight: 0.6, color: theme.accent, height: 90 * u, opacity: prog(frame, 0, 10)}}>“</div>
        <Words text={text} mode="blur" stagger={2} style={{...heading(theme, u, size), fontFamily: fontStack(serif ? 'Playfair Display' : theme.fontHeading), fontWeight: 500, lineHeight: 1.18, letterSpacing: '-0.01em', textTransform: 'none'}} />
        {author ? (
          <div style={{opacity: prog(frame, 22, 12), display: 'flex', alignItems: 'center', gap: 16 * u}}>
            <div style={{width: 48 * u, height: 3 * u, background: theme.accent}} />
            <div style={{...body(theme, u, 34), fontWeight: 700}}>{author}{role ? <span style={{color: theme.muted, fontWeight: 500}}>, {role}</span> : null}</div>
          </div>
        ) : null}
      </div>
    </AbsoluteFill>
  );
};

/** Bulleted / numbered points revealed in sequence. props: title, items[], numbered, pos, bg, interval(sec) */
export const List: React.FC<any> = ({title, items = [], icons = [], numbered = false, pos = 'center', bg = 'none', interval, size = 50, card = true}) => {
  const g = useG();
  const {theme, u, frame, fps, dur} = g;
  const step = interval ? interval * fps : Math.min(18, (dur * 0.6) / Math.max(items.length, 1));
  return (
    <AbsoluteFill style={scrim(bg, theme)}>
      <div style={{...region(pos, g), ...flex('left'), gap: 20 * u}}>
        {title ? <Words text={title} style={{...heading(theme, u, size * 1.35), marginBottom: 10 * u}} /> : null}
        {items.map((it: string, i: number) => {
          const d = (title ? 10 : 0) + i * step;
          const k = spr(frame, fps, d, {damping: 15, stiffness: 170});
          return (
            <div key={i} style={{display: 'flex', alignItems: 'center', gap: 22 * u, opacity: Math.min(1, Math.max(0, (frame - d) / 4)), transform: `translateX(${(1 - k) * -50 * u}px)`,
              ...(card ? {background: theme.surface, borderRadius: theme.radius * u, padding: `${18 * u}px ${26 * u}px`, backdropFilter: 'blur(16px)'} : {})}}>
              <div style={{minWidth: 56 * u, height: 56 * u, borderRadius: 28 * u, background: theme.accent, color: '#000', display: 'flex', alignItems: 'center', justifyContent: 'center', fontFamily: fontStack(theme.fontHeading), fontWeight: 800, fontSize: 30 * u}}>
                {numbered ? i + 1 : <Glyph name={icons[i] ?? 'check'} size={32 * u} color="#000" stroke={icons[i] ? 2.4 : 3.2} draw={Math.min(Math.max((frame - d) / 12, 0), 1)} />}
              </div>
              <div style={{...body(theme, u, size), fontWeight: 600}}>{it}</div>
            </div>
          );
        })}
      </div>
    </AbsoluteFill>
  );
};

/** Small on-screen citation chip so research-backed claims carry their source. props: text, corner */
export const SourceTag: React.FC<any> = ({text = '', corner = 'bottom-left', prefix = 'Source'}) => {
  const g = useG();
  const {theme, u, frame, safeBox: s, W, H} = g;
  const k = prog(frame, 0, 12, easeOut);
  const top = corner.startsWith('top');
  const right = corner.endsWith('right');
  return (
    <AbsoluteFill>
      <div style={{position: 'absolute', [top ? 'top' : 'bottom']: top ? s.top : H - s.top - s.height, [right ? 'right' : 'left']: right ? W - s.left - s.width : s.left,
        ...body(theme, u, 24), fontFamily: fontStack(theme.fontMono), color: 'rgba(255,255,255,0.85)', background: 'rgba(0,0,0,0.55)', padding: `${8 * u}px ${16 * u}px`,
        borderRadius: 10 * u, maxWidth: s.width, opacity: k, transform: `translateY(${(1 - k) * 10 * u}px)`, backdropFilter: 'blur(10px)'} as any}>
        <span style={{color: theme.accent}}>{prefix}: </span>{text}
      </div>
    </AbsoluteFill>
  );
};

/** End card / call to action. props: text, handle, sub, bg */
export const CTA: React.FC<any> = ({text = 'Follow for more', handle, sub, bg = 'dim', pos = 'center'}) => {
  const g = useG();
  const {theme, u, frame, fps} = g;
  const s = spr(frame, fps, 8, {damping: 10, stiffness: 180});
  return (
    <AbsoluteFill style={scrim(bg, theme)}>
      <div style={{...region(pos, g), ...flex('center'), gap: 30 * u}}>
        <Words text={text} style={{...heading(theme, u, 96), textWrap: 'balance' as any}} />
        {handle ? (
          <div style={{...heading(theme, u, 48), background: theme.accent, color: '#000', padding: `${16 * u}px ${40 * u}px`, borderRadius: 60 * u, transform: `scale(${s})`}}>{handle}</div>
        ) : null}
        {sub ? <div style={{...body(theme, u, 36), color: theme.muted, opacity: prog(frame, 18, 10)}}>{sub}</div> : null}
      </div>
    </AbsoluteFill>
  );
};

/** Film-trailer title card: tracked capitals that push slowly toward the viewer, a metallic fill and one light sweep.
 *  props: lines[]|text, kicker, sub, size, font, tracking(em), bg, pos, highlight[], sweep, y(0..1) */
export const TrailerCard: React.FC<any> = ({text, lines, kicker, sub, size = 150, font = 'Bebas Neue', tracking = 0.1, bg = '#000', y = 0.45, highlight = [], sweep = true, durationInFrames}) => {
  const g = useG();
  const {theme, u, frame, fps, W, H} = g;
  const ls: string[] = lines ?? String(text ?? '').split('\n');
  const k = Math.min(frame / Math.max(durationInFrames - 1, 1), 1);
  const inn = prog(frame, 0, 7, easeOut);
  const push = lerp(1, 1.07, k) * lerp(1.16, 1, prog(frame, 0, 9, easeOutExpo));
  const hl = highlight.map((h: string) => h.toLowerCase());
  const at = interpolate(frame, [fps * 0.15, fps * 1.3], [-40, 140], {extrapolateLeft: 'clamp', extrapolateRight: 'clamp'});
  const metal = (accent: boolean) => {
    const [a, b, c] = accent ? ['#FFE9B8', theme.accent, '#9A6410'] : ['#FFFFFF', '#D5DAE0', '#8B949F'];
    const base = `linear-gradient(180deg, ${a} 18%, ${b} 52%, ${c} 88%)`;
    return sweep ? `linear-gradient(105deg, rgba(255,255,255,0) ${at - 16}%, rgba(255,255,255,0.95) ${at}%, rgba(255,255,255,0) ${at + 16}%), ${base}` : base;
  };
  return (
    <AbsoluteFill style={{background: bg === 'none' ? undefined : bg}}>
      <div style={{position: 'absolute', left: 0, width: W, top: y * H, transform: `translateY(-50%) scale(${push})`, opacity: inn, filter: `blur(${(1 - inn) * 10 * u}px)`,
        display: 'flex', flexDirection: 'column', alignItems: 'center', gap: 18 * u}}>
        {kicker ? <div style={{fontFamily: fontStack(theme.fontBody), fontWeight: 600, fontSize: 32 * u, letterSpacing: '0.34em', marginRight: '-0.34em', textTransform: 'uppercase', color: theme.accent}}>{kicker}</div> : null}
        <div style={{filter: `drop-shadow(0 ${6 * u}px ${26 * u}px rgba(0,0,0,0.85))`}}>
          {ls.map((ln, i) => (
            <div key={i} style={{textAlign: 'center', whiteSpace: 'nowrap', fontFamily: fontStack(font), fontSize: size * u, lineHeight: 1.02, textTransform: 'uppercase',
              letterSpacing: `${tracking}em`, marginRight: `${-tracking}em`, color: 'transparent', backgroundImage: metal(hl.includes(ln.toLowerCase())), WebkitBackgroundClip: 'text', backgroundClip: 'text'}}>{ln}</div>
          ))}
        </div>
        {sub ? <div style={{fontFamily: fontStack(theme.fontBody), fontWeight: 500, fontSize: 32 * u, letterSpacing: '0.16em', marginRight: '-0.16em', textTransform: 'uppercase', color: 'rgba(255,255,255,0.78)', textAlign: 'center',
          maxWidth: W * 0.84, lineHeight: 1.5, opacity: prog(frame, 12, 14)}}>{sub}</div> : null}
      </div>
    </AbsoluteFill>
  );
};
