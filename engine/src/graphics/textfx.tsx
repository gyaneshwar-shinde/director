import React from 'react';
import {AbsoluteFill, Img, staticFile} from 'remotion';
import {easeOut, easeOutExpo, prog, rand, spr} from '../lib/anim';
import {flex, region, scrim, useG} from '../lib/ctx';
import {fontStack} from '../lib/fonts';
import {EASE} from './fx';

// Type that performs: typed out, decoded, wiped in behind a block, or set as a magazine headline.

const url = (s: string) => (/^(https?:|data:)/.test(s) ? s : staticFile(s));
const SERIF = '"Playfair Display", Georgia, "Noto Sans Devanagari", serif';

/**
 * Text typed one character at a time with a caret.
 * props: text (\n for lines), cps (characters per second), delay(sec), caret(bool), font, size, weight, color, highlight[words], pos, align, bg, prefix (e.g. "> ")
 */
export const Typewriter: React.FC<any> = ({text = '', cps = 22, delay = 0, caret = true, font, size = 64, weight = 600, color, highlight = [], pos = 'center', align = 'left', bg = 'none', prefix = ''}) => {
  const g = useG();
  const {frame, fps, u, theme} = g;
  const n = Math.max(0, Math.floor(((frame - delay * fps) / fps) * cps));
  const full = prefix + text, shown = full.slice(0, n), done = n >= full.length;
  const hl = highlight.map((h: string) => h.toLowerCase());
  const blink = done ? Math.floor(frame / (fps * 0.45)) % 2 === 0 : true;
  return (
    <AbsoluteFill style={scrim(bg, theme)}>
      <div style={{...region(pos, g), ...flex(align)}}>
        <div style={{fontFamily: fontStack(font ?? theme.fontMono), fontSize: size * u, fontWeight: weight, lineHeight: 1.28, color: color ?? theme.fg, whiteSpace: 'pre-wrap', textAlign: align as any, position: 'relative'}}>
          <span style={{visibility: 'hidden'}}>{full}</span>
          <span style={{position: 'absolute', left: 0, top: 0, right: 0}}>
            {shown.split(/(\s+)/).map((w, i) => <span key={i} style={{color: hl.includes(w.toLowerCase().replace(/[^\p{L}\p{M}\p{N}]/gu, '')) ? theme.accent : undefined}}>{w}</span>)}
            {caret ? <span style={{display: 'inline-block', width: size * 0.5 * u, height: size * 0.95 * u, marginLeft: 3 * u, verticalAlign: 'text-bottom', background: theme.accent, opacity: blink ? 1 : 0}} /> : null}
          </span>
        </div>
      </div>
    </AbsoluteFill>
  );
};

/**
 * Scrambled text that resolves into the real words, left to right, like a decode.
 * props: text | lines[], dur(sec to fully resolve), delay(sec), charset, font, size, weight, tracking(em), color, scrambleColor, highlight[words], pos, align, bg
 */
export const Scramble: React.FC<any> = ({text, lines, dur = 0.9, delay = 0, charset = 'ABCDEFGHJKLMNPQRSTUVWXYZ0123456789#%&/<>', font, size = 110, weight = 800, tracking = 0.02, color, scrambleColor, highlight = [], pos = 'center', align = 'center', bg = 'none'}) => {
  const g = useG();
  const {frame, fps, u, theme} = g;
  const rows: string[] = lines ?? String(text ?? '').split('\n');
  const total = rows.join('').length || 1;
  const hl = highlight.map((h: string) => h.toLowerCase());
  let seen = 0;
  return (
    <AbsoluteFill style={scrim(bg, theme)}>
      <div style={{...region(pos, g), ...flex(align)}}>
        {rows.map((row, r) => (
          <div key={r} style={{fontFamily: fontStack(font ?? theme.fontHeading), fontSize: size * u, fontWeight: weight, letterSpacing: `${tracking}em`, lineHeight: 1.1, color: color ?? theme.fg, textTransform: theme.headingCase}}>
            {row.split(' ').map((word, wi) => {
              const on = hl.includes(word.toLowerCase().replace(/[^\p{L}\p{M}\p{N}]/gu, ''));
              return (
                <span key={wi} style={{display: 'inline-block', marginRight: '0.28em', color: on ? theme.accent : undefined}}>
                  {word.split('').map((ch, ci) => {
                    const i = seen++, t0 = (delay + (i / total) * dur * 0.75) * fps, settle = t0 + dur * 0.25 * fps;
                    const live = frame >= t0, fixed = frame >= settle;
                    const glyph = charset[Math.floor(rand(i * 13.7 + Math.floor(frame / 2) * 3.1) * charset.length)];
                    return (
                      <span key={ci} style={{position: 'relative', display: 'inline-block'}}>
                        <span style={{visibility: fixed ? 'visible' : 'hidden'}}>{ch}</span>
                        {!fixed && live ? <span style={{position: 'absolute', left: '-50%', right: '-50%', top: 0, textAlign: 'center', color: scrambleColor ?? theme.accent2, opacity: 0.9}}>{glyph}</span> : null}
                      </span>);
                  })}
                </span>);
            })}
          </div>))}
      </div>
    </AbsoluteFill>
  );
};

/**
 * Masked text reveal: a colour block sweeps across each line and the words are there when it leaves. With `fill`, the letters become a window onto a picture.
 * props: text | lines[], direction(left|right|up|down), stagger(frames between lines), dur(sec per line), easing, block (colour), fill (image src shown inside the letters),
 * font, size, weight, tracking, color, highlight[whole lines], pos, align, bg
 */
export const MaskReveal: React.FC<any> = ({text, lines, direction = 'right', stagger = 5, dur = 0.6, easing = 'expo', block, fill, font, size = 130, weight = 900, tracking = -0.01, color, highlight = [], pos = 'center', align = 'left', bg = 'none'}) => {
  const g = useG();
  const {frame, fps, u, theme} = g;
  const rows: string[] = lines ?? String(text ?? '').split('\n');
  const ez = EASE[easing] ?? easeOutExpo, half = (dur * fps) / 2;
  const horiz = direction === 'left' || direction === 'right', fwd = direction === 'right' || direction === 'down';
  return (
    <AbsoluteFill style={scrim(bg, theme)}>
      <div style={{...region(pos, g), ...flex(align)}}>
        {rows.map((row, r) => {
          const a = ez(Math.min(Math.max((frame - r * stagger) / half, 0), 1)), b = ez(Math.min(Math.max((frame - r * stagger - half) / half, 0), 1));
          const lo = fwd ? b * 100 : (1 - a) * 100, hi = fwd ? (1 - a) * 100 : b * 100;                 // the block grows from one side, then leaves by the other
          const on = highlight.includes(row);
          return (
            <div key={r} style={{position: 'relative', display: 'inline-block', margin: `${4 * u}px 0`, padding: `0 ${10 * u}px`}}>
              <div style={{fontFamily: fontStack(font ?? theme.fontHeading), fontSize: size * u, fontWeight: weight, letterSpacing: `${tracking}em`, lineHeight: 1.06, textTransform: theme.headingCase, whiteSpace: 'nowrap',
                opacity: frame - r * stagger >= half ? 1 : 0, color: fill ? 'transparent' : on ? theme.accent : color ?? theme.fg,
                ...(fill ? {backgroundImage: `url(${url(fill)})`, backgroundSize: 'cover', backgroundPosition: `50% ${30 + r * 20}%`, WebkitBackgroundClip: 'text', backgroundClip: 'text'} : {})}}>{row}</div>
              <div style={{position: 'absolute', inset: 0, background: block ?? theme.accent, clipPath: horiz ? `inset(0 ${hi}% 0 ${lo}%)` : `inset(${lo}% 0 ${hi}% 0)`}} />
            </div>);
        })}
      </div>
    </AbsoluteFill>
  );
};

/**
 * Editorial headline: a magazine opener with kicker, big serif headline, standfirst and a rule that draws in.
 * props: kicker, headline, deck, byline, highlight[words] (set in italic accent), marker(bool: marker pen instead), align(left|center), size, pos, bg(none|dim|paper|solid|colour), ink, image (src behind, dimmed)
 */
export const Headline: React.FC<any> = ({kicker, headline = '', deck, byline, highlight = [], marker = false, align = 'left', size = 118, pos = 'center', bg = 'none', ink, image}) => {
  const g = useG();
  const {frame, fps, u, theme} = g;
  const paper = bg === 'paper';
  const fg = ink ?? (paper ? '#161412' : theme.fg);
  const hl = highlight.map((h: string) => h.toLowerCase());
  const rule = prog(frame, 4, 16, easeOutExpo);
  const words = headline.split(' ');
  return (
    <AbsoluteFill style={paper ? {background: '#ece4d2'} : scrim(bg, theme)}>
      {image ? <><Img src={url(image)} style={{position: 'absolute', inset: 0, width: '100%', height: '100%', objectFit: 'cover', transform: `scale(${1.04 + 0.05 * Math.min(frame / (fps * 5), 1)})`}} /><AbsoluteFill style={{background: 'linear-gradient(180deg, rgba(0,0,0,0.35), rgba(0,0,0,0.82))'}} /></> : null}
      <div style={{...region(pos, g), ...flex(align)}}>
        {kicker ? <div style={{fontFamily: fontStack('Inter'), fontWeight: 700, fontSize: 28 * u, letterSpacing: '0.22em', textTransform: 'uppercase', color: theme.accent, marginBottom: 18 * u, opacity: prog(frame, 0, 10)}}>{kicker}</div> : null}
        <div style={{height: 5 * u, width: `${rule * 100}%`, background: fg, marginBottom: 22 * u, alignSelf: align === 'center' ? 'center' : 'flex-start'}} />
        <div style={{fontFamily: SERIF, fontWeight: 900, fontSize: (headline.length > 60 ? size * 0.78 : size) * u, lineHeight: 1.02, letterSpacing: '-0.02em', color: fg}}>
          {words.map((w: string, i: number) => {
            const k = prog(frame, 6 + i * 2, 14, easeOutExpo), on = hl.includes(w.toLowerCase().replace(/[^\p{L}\p{M}\p{N}]/gu, ''));
            const mk = on && marker ? prog(frame, 22 + i * 2, 10, easeOut) : 0;
            return (
              <span key={i} style={{display: 'inline-block', overflow: 'hidden', verticalAlign: 'top', marginRight: '0.24em', paddingBottom: '0.14em', marginBottom: '-0.14em'}}>
                <span style={{display: 'inline-block', transform: `translateY(${(1 - k) * 105}%)`, fontStyle: on && !marker ? 'italic' : undefined, color: on && !marker ? theme.accent : undefined,
                  backgroundImage: mk ? 'linear-gradient(rgba(255,214,0,0.75), rgba(255,214,0,0.75))' : undefined, backgroundRepeat: 'no-repeat', backgroundSize: `${mk * 100}% 70%`, backgroundPosition: '0 70%'}}>{w}</span>
              </span>);
          })}
        </div>
        {deck ? <div style={{fontFamily: SERIF, fontStyle: 'italic', fontWeight: 500, fontSize: 42 * u, lineHeight: 1.24, color: fg, opacity: 0.86 * prog(frame, 20, 14), marginTop: 22 * u, transform: `translateY(${(1 - spr(frame, fps, 20)) * 20 * u}px)`}}>{deck}</div> : null}
        {byline ? <div style={{fontFamily: fontStack('Inter'), fontWeight: 600, fontSize: 24 * u, letterSpacing: '0.14em', textTransform: 'uppercase', color: fg, opacity: 0.65 * prog(frame, 28, 12), marginTop: 22 * u}}>{byline}</div> : null}
      </div>
    </AbsoluteFill>
  );
};
