import React from 'react';
import {AbsoluteFill, Freeze, Sequence, useCurrentFrame, useVideoConfig} from 'remotion';
import {ARollSegment, CutOverlay} from './ARoll';
import {Captions} from './Captions';
import {customComponents} from './_custom';
import {components} from './graphics';
import {PictureFx} from './graphics/fx';
import {envelope, rand} from './lib/anim';
import {PlanCtx, defaultTheme} from './lib/ctx';
import {useFontsReady} from './lib/fonts';

const Layer: React.FC<{layer: any}> = ({layer}) => {
  const frame = useCurrentFrame();
  const {fps} = useVideoConfig();
  const C = customComponents[layer.type] ?? components[layer.type];
  if (!C) throw new Error(`Unknown component type: ${layer.type}`);
  const raw = layer.props?.rawEnvelope || layer.enter === 'self';
  return (
    <AbsoluteFill style={raw ? undefined : envelope(frame, layer.frames, fps, layer.enter ?? layer.props?.enter, layer.exit ?? layer.props?.exit)}>
      <C {...(layer.props ?? {})} durationInFrames={layer.frames} layerId={layer.id} />
    </AbsoluteFill>
  );
};

const Grain: React.FC<{amount: number}> = ({amount}) => {
  const frame = useCurrentFrame();
  const seed = frame % 8;
  return (
    <AbsoluteFill style={{opacity: amount, mixBlendMode: 'overlay', pointerEvents: 'none'}}>
      <svg width="100%" height="100%">
        <filter id="grain-f">
          <feTurbulence type="fractalNoise" baseFrequency="0.85" numOctaves="2" seed={seed} stitchTiles="stitch" />
          <feColorMatrix type="saturate" values="0" />
        </filter>
        <rect width="100%" height="100%" filter="url(#grain-f)" />
      </svg>
    </AbsoluteFill>
  );
};

const LoopHead: React.FC<{plan: any}> = ({plan}) => <Director {...plan} captions={{enabled: false}} __loopHead />;

export const Director: React.FC<any> = (plan) => {
  useFontsReady();
  const theme = {...defaultTheme, ...(plan.theme ?? {})};
  const grade = plan.grade ?? {};
  const spine: any[] = plan.spine ?? [];
  const layers: any[] = plan.layers ?? [];
  const below = layers.filter((l) => l.track < 0);
  const behind = layers.filter((l) => l.track >= 0 && l.behindSubject);
  const above = layers.filter((l) => l.track >= 0 && !l.behindSubject);
  const behindRanges = behind.map((l) => [l.from, l.from + l.frames]);
  const frame = useCurrentFrame();
  // a look set for one passage replaces the video-wide look while it runs
  const passage = (plan.grade?.ranges ?? []).find((g: any) => frame >= g.from && frame < g.from + g.frames);
  const fx = passage?.fx ?? plan.grade?.fx ?? {};
  const {fps, durationInFrames: total} = useVideoConfig();
  // seamless loop: the last moments dissolve into the first frame, so a replay starts without a visible jump
  const loopFrames = plan.meta.loop && !plan.__loopHead ? Math.max(2, Math.round(Number(plan.meta.loop === true ? 0.4 : plan.meta.loop) * fps)) : 0;

  return (
    <PlanCtx.Provider value={{theme, safe: plan.meta.safe, plan}}>
      <AbsoluteFill style={{background: plan.meta.background ?? theme.bg}}>
        <PictureFx fx={fx} events={plan.fx ?? []}>
        {below.map((l) => (
          <Sequence key={l.id} from={l.from} durationInFrames={l.frames} name={`${l.type}:${l.id}`}>
            <Layer layer={l} />
          </Sequence>
        ))}
        {spine.map((seg, i) => {
          if (seg.kind !== 'aroll') return null;
          const next = spine[i + 1];
          const outTr = next?.kind === 'aroll' || next?.kind === 'gap' ? next?.transition : undefined;
          const hold = seg.hold ?? 0;
          return (
            <Sequence key={seg.id} from={seg.from} durationInFrames={seg.frames + hold} name={`aroll:${seg.id}`}>
              <ARollSegment seg={seg} grade={grade} inTr={seg.transition} outTr={outTr} hold={hold} />
            </Sequence>
          );
        })}
        {spine.map((seg) =>
          seg.transition && ['flash', 'dip'].includes(seg.transition.type) ? (
            <Sequence
              key={`tr-${seg.id}`}
              from={seg.transition.type === 'dip' ? seg.from - Math.max(Math.floor(seg.transition.frames / 2), 1) : seg.from}
              durationInFrames={seg.transition.frames + 1}
              name={`cut:${seg.transition.type}`}
            >
              <CutOverlay type={seg.transition.type} frames={seg.transition.frames} />
            </Sequence>
          ) : null,
        )}
        {fx.vignette ? (
          <AbsoluteFill style={{background: `radial-gradient(ellipse at center, rgba(0,0,0,0) 45%, rgba(0,0,0,${fx.vignette}) 115%)`, pointerEvents: 'none'}} />
        ) : null}
        {behind.map((l) => (
          <Sequence key={l.id} from={l.from} durationInFrames={l.frames} name={`behind:${l.type}:${l.id}`}>
            <Layer layer={l} />
          </Sequence>
        ))}
        {behind.length
          ? spine.map((seg, i) =>
              seg.kind === 'aroll' && seg.fg && behindRanges.some(([a, b]) => seg.from < b && seg.from + seg.frames > a) ? (
                <Sequence key={`fg-${seg.id}`} from={seg.from} durationInFrames={seg.frames} name={`subject:${seg.id}`}>
                  <ARollSegment seg={seg} grade={grade} inTr={seg.transition} outTr={undefined} hold={0} subject active={behindRanges} />
                </Sequence>
              ) : null,
            )
          : null}
        {above.map((l) => (
          <Sequence key={l.id} from={l.from} durationInFrames={l.frames} name={`${l.type}:${l.id}`}>
            <Layer layer={l} />
          </Sequence>
        ))}
        </PictureFx>
        {loopFrames && frame >= total - loopFrames ? (
          <AbsoluteFill style={{opacity: Math.min(1, (frame - (total - loopFrames) + 1) / loopFrames)}}>
            <Freeze frame={0}><LoopHead plan={plan} /></Freeze>
          </AbsoluteFill>
        ) : null}
        {plan.captions?.enabled !== false ? <Captions captions={plan.captions ?? {}} /> : null}
        {fx.grain ? <Grain amount={fx.grain} /> : null}
      </AbsoluteFill>
    </PlanCtx.Provider>
  );
};
