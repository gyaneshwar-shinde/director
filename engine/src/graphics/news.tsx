import React from 'react';
import {AbsoluteFill, Img, staticFile} from 'remotion';
import {easeInOut, easeOut, easeOutExpo, lerp, prog, rand, spr} from '../lib/anim';
import {useG} from '../lib/ctx';
import {fontStack} from '../lib/fonts';
import {Greek, Marked, PaperTex} from './doc';

// News and evidence graphics. Each one is an ORIGINAL graphic that cites a real report or document: it shows the publication's name in plain
// type (never its logo or page design), the date, and either the exact published wording or a clearly labelled summary. Every layer that uses
// one must list `evidence` ids from research/evidence.json; `director qa` refuses wording, publisher or date that does not match.

const SERIF = '"Playfair Display", Georgia, "Noto Sans Devanagari", serif';
const SANS = fontStack('Inter');
const MONO = fontStack('JetBrains Mono');
const url = (s: string) => (/^(https?:|data:)/.test(s) ? s : staticFile(s));
const sid = (x: any) => String(x).replace(/[^a-zA-Z0-9]/g, '_');
const Meta: React.FC<{publisher?: string; date?: string; size: number; color: string; accent?: string}> = ({publisher, date, size, color, accent}) => (
  <div style={{display: 'flex', alignItems: 'baseline', gap: size * 0.6, fontFamily: SANS, fontSize: size, letterSpacing: '0.09em', textTransform: 'uppercase', color}}>
    <span style={{fontWeight: 800, color: accent ?? color}}>{publisher}</span>{date ? <span style={{fontWeight: 500, opacity: 0.75}}>{date}</span> : null}
  </div>
);

/**
 * Rapid montage of real headlines as paper clippings that land one after another.
 * props: items[{headline, publisher, date, highlight[]}], every(seconds per clipping), highlight[words in all], layout(pile|column), paper, ink, marker, dim(backdrop 0..1), seed
 */
export const HeadlineMontage: React.FC<any> = ({items = [], every = 0.55, highlight = [], layout = 'pile', paper = '#ece4d2', ink = '#161412', marker = 'rgba(255,214,0,0.85)', dim = 0.55, seed = 3, layerId = 'hm'}) => {
  const {frame, fps, W, H, u, safeBox: s} = useG();
  const step = Math.max(2, Math.round(every * fps));
  const col = layout === 'column';
  const gap = col ? Math.min(s.height / Math.max(items.length, 1), 330 * u) : 0;
  return (
    <AbsoluteFill style={{background: `rgba(8,9,12,${dim})`}}>
      {items.map((it: any, i: number) => {
        const f = frame - i * step;
        if (f < 0) return null;
        const k = prog(f, 0, 5, easeOutExpo);
        const newer = Math.max(0, Math.floor(frame / step) - i);
        const rot = (rand(seed + i * 7) - 0.5) * (col ? 3 : 9);
        const x = col ? W / 2 : W / 2 + (rand(seed + i * 13) - 0.5) * W * 0.14;
        const y = col ? s.top + gap * (i + 0.5) : H * 0.5 + (rand(seed + i * 29) - 0.5) * H * 0.34;
        const w = W * (col ? 0.86 : 0.84);
        const hl = String(it.headline ?? '');
        return (
          <div key={i} style={{position: 'absolute', left: x - w / 2, top: y, width: w, transform: `translateY(-50%) rotate(${rot}deg) scale(${lerp(1.22, 1, k)})`, opacity: Math.min(1, k * 3),
            filter: col ? undefined : `brightness(${Math.max(0.55, 1 - newer * 0.16)})`, zIndex: i}}>
            <div style={{position: 'relative', background: paper, color: ink, padding: `${22 * u}px ${28 * u}px ${26 * u}px`, boxShadow: `0 ${14 * u}px ${44 * u}px rgba(0,0,0,0.55)`, overflow: 'hidden'}}>
              <Meta publisher={it.publisher} date={it.date} size={24 * u} color={ink} />
              <div style={{height: 2 * u, background: ink, margin: `${9 * u}px 0 ${12 * u}px`, opacity: 0.85}} />
              <div style={{fontFamily: SERIF, fontWeight: 900, fontSize: (hl.length > 90 ? 44 : hl.length > 60 ? 52 : 62) * u, lineHeight: 1.06, letterSpacing: '-0.012em'}}>
                <Marked text={hl} highlight={[...(it.highlight ?? []), ...highlight]} at={i * step + 6} color={marker} />
              </div>
              <PaperTex id={`hm-${sid(layerId)}-${i}`} amount={0.4} />
            </div>
          </div>);
      })}
    </AbsoluteFill>
  );
};

/**
 * Word-match cut: several real headlines in a row, each placed so the shared word never moves. The eye stays on the word while the papers change.
 * props: items[{headline, publisher, date}], word, every(seconds), size, paper, ink, marker
 */
export const WordMatch: React.FC<any> = ({items = [], word = '', every = 0.4, size = 92, paper = '#ece4d2', ink = '#161412', marker = 'rgba(255,214,0,0.9)', layerId = 'wm'}) => {
  const {frame, fps, H, u} = useG();
  const step = Math.max(2, Math.round(every * fps));
  const i = Math.min(items.length - 1, Math.floor(frame / step));
  const it = items[i] ?? {};
  const hl = String(it.headline ?? '');
  const at = hl.toLowerCase().indexOf(String(word).toLowerCase());
  const pre = at >= 0 ? hl.slice(0, at) : '', mid = at >= 0 ? hl.slice(at, at + word.length) : hl, post = at >= 0 ? hl.slice(at + word.length) : '';
  const tint = [paper, '#e6dcc6', '#f1ead9', '#e2d9c4'][i % 4];
  const side: React.CSSProperties = {minWidth: 0, overflow: 'hidden', whiteSpace: 'pre', display: 'flex'};
  return (
    <AbsoluteFill style={{background: tint, color: ink}}>
      <div style={{position: 'absolute', left: 0, right: 0, top: H * 0.5, transform: 'translateY(-50%)', display: 'grid', gridTemplateColumns: '1fr auto 1fr', alignItems: 'baseline',
        fontFamily: SERIF, fontWeight: 900, fontSize: size * u, lineHeight: 1.15, letterSpacing: '-0.01em'}}>
        <div style={{...side, justifyContent: 'flex-end'}}><span>{pre}</span></div>
        <div style={{background: marker, padding: '0 0.12em', whiteSpace: 'pre'}}>{mid}</div>
        <div style={{...side, justifyContent: 'flex-start'}}><span>{post}</span></div>
      </div>
      <div style={{position: 'absolute', left: 0, right: 0, top: H * 0.5 + size * u * 1.05, display: 'flex', justifyContent: 'center'}}><Meta publisher={it.publisher} date={it.date} size={26 * u} color={ink} /></div>
      <div style={{position: 'absolute', left: 0, right: 0, top: H * 0.5 - size * u * 1.5, height: 3 * u, background: ink, opacity: 0.8}} />
      <div style={{position: 'absolute', left: 0, right: 0, top: H * 0.5 + size * u * 1.9, height: 3 * u, background: ink, opacity: 0.8}} />
      <PaperTex id={`wm-${sid(layerId)}`} amount={0.4} />
    </AbsoluteFill>
  );
};

/**
 * An original card that cites one report. mode "headline" shows the published headline word for word; mode "summary" shows your own factual
 * summary and says so. variant "band" is a broadcast-style lower band.
 * props: mode, publisher, date, headline | summary, quote, highlight[], source(short reference), label, variant(card|band|paper), accent, pos(center|upper|lower), dim
 */
export const NewsCard: React.FC<any> = ({mode = 'headline', publisher = '', date, headline = '', summary = '', quote, highlight = [], source, label, variant = 'card', accent, pos = 'center', dim = 0.5,
  paper = '#f3efe6', ink = '#14151a', marker = 'rgba(255,214,0,0.85)', layerId = 'nc'}) => {
  const {frame, fps, W, H, u, theme, safeBox: s} = useG();
  const acc = accent ?? theme.accent ?? '#e63946';
  const text = mode === 'summary' ? summary : headline;
  const tag = label ?? (mode === 'summary' ? 'Summary of reporting' : 'As reported');
  const k = spr(frame, fps, 0, {damping: 18, stiffness: 120});
  if (variant === 'band') {
    const top = s.top + s.height * 0.6;
    const wipe = prog(frame, 0, 10, easeOutExpo);
    return (
      <AbsoluteFill>
        <div style={{position: 'absolute', left: 0, width: W, top, clipPath: `inset(0 ${(1 - wipe) * 100}% 0 0)`}}>
          <div style={{display: 'inline-block', background: acc, color: '#fff', fontFamily: SANS, fontWeight: 800, fontSize: 26 * u, letterSpacing: '0.12em', textTransform: 'uppercase', padding: `${9 * u}px ${s.left * 0.5 + 18 * u}px ${9 * u}px ${s.left}px`}}>{tag}</div>
          <div style={{background: 'rgba(12,13,18,0.94)', color: '#fff', padding: `${20 * u}px ${s.left}px ${22 * u}px`, borderTop: `${5 * u}px solid ${acc}`}}>
            <div style={{fontFamily: SANS, fontWeight: 800, fontSize: (text.length > 80 ? 44 : 54) * u, lineHeight: 1.1, letterSpacing: '-0.01em'}}><Marked text={text} highlight={highlight} at={12} color={acc} /></div>
            <div style={{marginTop: 12 * u}}><Meta publisher={publisher} date={date} size={25 * u} color="rgba(255,255,255,0.85)" /></div>
          </div>
        </div>
      </AbsoluteFill>);
  }
  const dark = variant !== 'paper';
  const bg = dark ? 'rgba(14,15,20,0.96)' : paper, fg = dark ? '#fff' : ink;
  const y = pos === 'upper' ? s.top + s.height * 0.26 : pos === 'lower' ? s.top + s.height * 0.6 : H * 0.48;
  return (
    <AbsoluteFill style={{background: `rgba(6,7,10,${dim * Math.min(1, k * 2)})`}}>
      <div style={{position: 'absolute', left: s.left, width: s.width, top: y, transform: `translateY(-50%) translateY(${(1 - k) * 60 * u}px)`, opacity: Math.min(1, k * 2.2)}}>
        <div style={{position: 'relative', background: bg, color: fg, borderLeft: `${10 * u}px solid ${acc}`, padding: `${30 * u}px ${34 * u}px ${30 * u}px`, boxShadow: `0 ${22 * u}px ${70 * u}px rgba(0,0,0,0.55)`, overflow: 'hidden'}}>
          <div style={{fontFamily: SANS, fontWeight: 800, fontSize: 25 * u, letterSpacing: '0.16em', textTransform: 'uppercase', color: acc}}>{tag}</div>
          <div style={{margin: `${10 * u}px 0 ${16 * u}px`}}><Meta publisher={publisher} date={date} size={30 * u} color={fg} /></div>
          <div style={{fontFamily: mode === 'summary' ? SANS : SERIF, fontWeight: mode === 'summary' ? 700 : 900, fontSize: (text.length > 110 ? 46 : text.length > 70 ? 54 : 64) * u, lineHeight: 1.12, letterSpacing: '-0.012em'}}>
            <Marked text={text} highlight={highlight} at={Math.round(fps * 0.6)} color={dark ? 'rgba(255,214,0,0.35)' : marker} />
          </div>
          {quote ? <div style={{marginTop: 18 * u, paddingLeft: 18 * u, borderLeft: `${4 * u}px solid ${acc}`, fontFamily: SERIF, fontStyle: 'italic', fontSize: 36 * u, lineHeight: 1.25, opacity: 0.92}}>“{quote}”</div> : null}
          <div style={{marginTop: 20 * u, fontFamily: MONO, fontSize: 25 * u, opacity: 0.75}}>Source: {source ?? publisher}{date ? `, ${date}` : ''}</div>
          {dark ? null : <PaperTex id={`nc-${sid(layerId)}`} amount={0.35} />}
        </div>
      </div>
    </AbsoluteFill>
  );
};

/**
 * A report, press release, filing or research paper as a page that rises and pushes in on one passage. Title, issuer and passage are shown as
 * written; the rest of the page is grey bars, so no document text is invented. With `src` (a licensed scan) the real page is shown instead.
 * props: issuer, title, date, kind(report|press release|research paper|filing|order|statement), authors, ref(document number, DOI, table), passage(exact words), highlight[],
 *        page, src, focus{x,y}(scan), zoom, rotate, paper, ink, marker, dim
 */
export const DocumentReveal: React.FC<any> = ({issuer = '', title = '', date, kind = 'report', authors, ref: refNo, passage, highlight, page, src, focus, zoom = 1.16, rotate = -1.5,
  paper = '#fbfaf6', ink = '#17181c', marker = 'rgba(255,214,0,0.8)', dim = 0.6, durationInFrames = 90, layerId = 'dr'}) => {
  const {frame, fps, W, H, u, theme} = useG();
  const k = spr(frame, fps, 0, {damping: 17, stiffness: 95});
  const t = easeInOut(Math.min(1, Math.max(0, (frame - fps * 0.5) / Math.max(durationInFrames - fps * 0.5 - 1, 1))));
  const z = lerp(1, zoom, t);
  const w = W * 0.86;
  const words = highlight ?? (passage ? [passage] : []);
  const acc = theme.accent ?? '#e63946';
  return (
    <AbsoluteFill style={{background: `rgba(6,7,10,${dim * Math.min(1, k * 2)})`, alignItems: 'center', justifyContent: 'center'}}>
      <div style={{width: w, position: 'relative', background: paper, color: ink, boxShadow: `0 ${30 * u}px ${90 * u}px rgba(0,0,0,0.6)`, overflow: 'hidden',
        transform: `translateY(${(1 - k) * H * 0.7 - (passage || src ? t * H * 0.05 : 0)}px) rotate(${lerp(rotate + 4, rotate, k)}deg) scale(${z})`, transformOrigin: src && focus ? `${focus.x * 100}% ${focus.y * 100}%` : '50% 58%'}}>
        {src ? <Img src={url(src)} style={{width: '100%', display: 'block'}} /> : (
          <div style={{padding: `${40 * u}px ${46 * u}px ${48 * u}px`}}>
            <div style={{display: 'flex', justifyContent: 'space-between', alignItems: 'center', gap: 20 * u}}>
              <div style={{fontFamily: SANS, fontWeight: 800, fontSize: 24 * u, letterSpacing: '0.1em', textTransform: 'uppercase', lineHeight: 1.2}}>{issuer}</div>
              <div style={{fontFamily: SANS, fontWeight: 800, fontSize: 18 * u, letterSpacing: '0.14em', textTransform: 'uppercase', color: '#fff', background: acc, padding: `${6 * u}px ${12 * u}px`, whiteSpace: 'nowrap'}}>{kind}</div>
            </div>
            <div style={{height: 3 * u, background: ink, margin: `${14 * u}px 0 ${22 * u}px`}} />
            <div style={{fontFamily: SERIF, fontWeight: 800, fontSize: (title.length > 80 ? 42 : 52) * u, lineHeight: 1.1}}>{title}</div>
            {authors ? <div style={{fontFamily: SANS, fontSize: 23 * u, fontWeight: 500, marginTop: 12 * u, opacity: 0.85}}>{authors}</div> : null}
            <div style={{fontFamily: MONO, fontSize: 23 * u, marginTop: 12 * u, opacity: 0.7}}>{[date, refNo, page ? `p. ${page}` : null].filter(Boolean).join('  ·  ')}</div>
            <div style={{marginTop: 26 * u}}><Greek lines={passage ? 5 : 12} seed={11} h={8 * u} /></div>
            {passage ? <div style={{fontFamily: SERIF, fontSize: 40 * u, lineHeight: 1.3, margin: `${16 * u}px 0`}}><Marked text={passage} highlight={words} at={Math.round(fps * 0.9)} color={marker} per={5} /></div> : null}
            <div><Greek lines={passage ? 6 : 8} seed={23} h={8 * u} /></div>
          </div>)}
        <PaperTex id={`dr-${sid(layerId)}`} amount={0.25} />
      </div>
    </AbsoluteFill>
  );
};

/**
 * Source citations that write themselves on: one small tag while a claim is on screen, or a closing list of sources.
 * props: items[{publisher, date, title}] or publisher/date/title, style(tag|list), corner(bottom-left|bottom-right|top-left|top-right), heading, stagger(seconds), bg
 */
export const Citation: React.FC<any> = ({items, publisher, date, title, style = 'tag', corner = 'bottom-left', heading = 'Sources', stagger = 0.25, bg = 'rgba(10,11,15,0.82)', color = '#fff'}) => {
  const {frame, fps, W, H, u, theme, safeBox: s} = useG();
  const list: any[] = items ?? [{publisher, date, title}];
  const acc = theme.accent ?? '#FFD400';
  const row = (it: any, i: number, size: number) => {
    const k = prog(frame, Math.round(i * stagger * fps) + (style === 'list' ? 8 : 0), 10, easeOut);
    return (
      <div key={i} style={{opacity: k, transform: `translateX(${(1 - k) * -24 * u}px)`, display: 'flex', gap: 12 * u, alignItems: 'baseline', fontFamily: MONO, fontSize: size, lineHeight: 1.3, color}}>
        <span style={{width: 6 * u, height: size * 0.9, background: acc, flex: 'none', alignSelf: 'center'}} />
        <span><b style={{fontFamily: SANS, fontWeight: 800, letterSpacing: '0.04em'}}>{it.publisher}</b>{it.title ? <span style={{opacity: 0.9}}>{`  ${it.title}`}</span> : null}{it.date ? <span style={{opacity: 0.7}}>{`  ·  ${it.date}`}</span> : null}</span>
      </div>);
  };
  if (style === 'list') {
    return (
      <AbsoluteFill style={{background: bg}}>
        <div style={{position: 'absolute', left: s.left, width: s.width, top: s.top + s.height * 0.12}}>
          <div style={{fontFamily: SANS, fontWeight: 800, fontSize: 30 * u, letterSpacing: '0.18em', textTransform: 'uppercase', color: acc, marginBottom: 26 * u, opacity: prog(frame, 0, 8, easeOut)}}>{heading}</div>
          <div style={{display: 'flex', flexDirection: 'column', gap: 20 * u}}>{list.map((it, i) => row(it, i, 34 * u))}</div>
        </div>
      </AbsoluteFill>);
  }
  const top = corner.startsWith('top'), right = corner.endsWith('right');
  return (
    <AbsoluteFill>
      <div style={{position: 'absolute', [top ? 'top' : 'bottom']: top ? s.top : H - s.top - s.height, [right ? 'right' : 'left']: right ? W - s.left - s.width : s.left, maxWidth: s.width,
        display: 'flex', flexDirection: 'column', gap: 6 * u, background: bg, padding: `${9 * u}px ${14 * u}px`, borderRadius: 6 * u}}>{list.map((it, i) => row(it, i, 26 * u))}</div>
    </AbsoluteFill>
  );
};

/**
 * Figures from a financial statement or official table: a few rows that count up, with bars and the change, and the filing named underneath.
 * props: title, period, rows[{label, value, prefix, suffix, decimals, change(text), up(bool), note}], bars(bool), source, accent, bg, pos
 */
export const KeyFigures: React.FC<any> = ({title = '', period, rows = [], bars = true, source, accent, bg = 'rgba(12,13,18,0.95)', color = '#fff', pos = 'center'}) => {
  const {frame, fps, H, u, theme, safeBox: s} = useG();
  const acc = accent ?? theme.accent ?? '#FFD400';
  const max = Math.max(...rows.map((r: any) => Math.abs(Number(r.value) || 0)), 1);
  const k = spr(frame, fps, 0, {damping: 18, stiffness: 120});
  const y = pos === 'upper' ? s.top + s.height * 0.3 : pos === 'lower' ? s.top + s.height * 0.62 : H * 0.48;
  return (
    <AbsoluteFill>
      <div style={{position: 'absolute', left: s.left, width: s.width, top: y, transform: `translateY(-50%) translateY(${(1 - k) * 50 * u}px)`, opacity: Math.min(1, k * 2.2), background: bg, color, padding: `${30 * u}px ${32 * u}px`,
        borderTop: `${8 * u}px solid ${acc}`, boxShadow: `0 ${22 * u}px ${70 * u}px rgba(0,0,0,0.5)`}}>
        <div style={{display: 'flex', justifyContent: 'space-between', alignItems: 'baseline', gap: 16 * u}}>
          <div style={{fontFamily: SANS, fontWeight: 800, fontSize: 46 * u, lineHeight: 1.1}}>{title}</div>
          {period ? <div style={{fontFamily: MONO, fontSize: 26 * u, opacity: 0.75, whiteSpace: 'nowrap'}}>{period}</div> : null}
        </div>
        <div style={{height: 2 * u, background: 'rgba(255,255,255,0.25)', margin: `${16 * u}px 0 ${8 * u}px`}} />
        {rows.map((r: any, i: number) => {
          const p = prog(frame, 8 + i * 6, 22, easeOut);                       // cubic reaches exactly 1, so the final figure is exact
          const v = (Number(r.value) || 0) * p;
          const shown = v.toLocaleString('en-IN', {minimumFractionDigits: r.decimals ?? 0, maximumFractionDigits: r.decimals ?? 0});
          return (
            <div key={i} style={{padding: `${14 * u}px 0`, borderBottom: i < rows.length - 1 ? `${1 * u}px solid rgba(255,255,255,0.14)` : undefined, opacity: Math.min(1, p * 3)}}>
              <div style={{display: 'flex', justifyContent: 'space-between', alignItems: 'baseline', gap: 14 * u}}>
                <div style={{fontFamily: SANS, fontWeight: 600, fontSize: 36 * u, lineHeight: 1.15}}>{r.label}</div>
                <div style={{fontFamily: SANS, fontWeight: 800, fontSize: 56 * u, whiteSpace: 'nowrap', fontVariantNumeric: 'tabular-nums'}}>{r.prefix ?? ''}{shown}{r.suffix ?? ''}</div>
              </div>
              {bars ? <div style={{height: 10 * u, background: 'rgba(255,255,255,0.1)', marginTop: 8 * u}}><div style={{height: '100%', width: `${(Math.abs(Number(r.value) || 0) / max) * p * 100}%`, background: acc}} /></div> : null}
              {r.change || r.note ? <div style={{fontFamily: MONO, fontSize: 26 * u, marginTop: 8 * u, color: r.up === false ? '#ff6b6b' : r.up ? '#51cf66' : 'rgba(255,255,255,0.7)'}}>{r.up === false ? '▼ ' : r.up ? '▲ ' : ''}{r.change ?? r.note}</div> : null}
            </div>);
        })}
        {source ? <div style={{fontFamily: MONO, fontSize: 24 * u, opacity: 0.75, marginTop: 16 * u}}>Source: {source}</div> : null}
      </div>
    </AbsoluteFill>
  );
};

const LABELS: Record<string, string> = {archive: 'Archive', reporting: 'News report', document: 'Document', illustrative: 'Illustrative image', reconstruction: 'Reconstruction', file: 'File footage'};
/**
 * Says what the viewer is looking at: archive of the event, a news report, a document, an illustrative picture or a reconstruction.
 * props: kind(archive|reporting|document|illustrative|reconstruction|file), text(override), date, source, corner
 */
export const MediaLabel: React.FC<any> = ({kind = 'archive', text, date, source, corner = 'top-left'}) => {
  const {frame, W, H, u, safeBox: s} = useG();
  const k = prog(frame, 0, 10, easeOut);
  const top = corner.startsWith('top'), right = corner.endsWith('right');
  const soft = kind === 'illustrative' || kind === 'reconstruction';
  return (
    <AbsoluteFill>
      <div style={{position: 'absolute', [top ? 'top' : 'bottom']: top ? s.top : H - s.top - s.height, [right ? 'right' : 'left']: right ? W - s.left - s.width : s.left, opacity: k, display: 'flex', alignItems: 'stretch', maxWidth: s.width}}>
        <div style={{background: soft ? '#f2c230' : '#fff', color: '#111', fontFamily: SANS, fontWeight: 800, fontSize: 25 * u, letterSpacing: '0.14em', textTransform: 'uppercase', padding: `${7 * u}px ${12 * u}px`}}>{text ?? LABELS[kind] ?? kind}</div>
        {date || source ? <div style={{background: 'rgba(10,11,15,0.82)', color: '#fff', fontFamily: MONO, fontSize: 24 * u, padding: `${8 * u}px ${12 * u}px`}}>{[date, source].filter(Boolean).join(' · ')}</div> : null}
      </div>
    </AbsoluteFill>
  );
};
