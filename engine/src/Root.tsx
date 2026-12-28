import React from 'react';
import {Composition, Still} from 'remotion';
import {Cover} from './Cover';
import {Director} from './Director';

const fallback = {
  meta: {width: 1080, height: 1920, fps: 30, durationInFrames: 30, safe: {top: 0.1, bottom: 0.1, left: 0.06, right: 0.06}},
  spine: [], layers: [], captions: {enabled: false}, theme: {}, grade: {},
};

export const Root: React.FC = () => (
  <>
    <Composition
      id="Director"
      component={Director}
      width={1080}
      height={1920}
      fps={30}
      durationInFrames={30}
      defaultProps={fallback as any}
      calculateMetadata={({props}: any) => ({
        width: props.meta.width,
        height: props.meta.height,
        fps: props.meta.fps,
        durationInFrames: Math.max(props.meta.durationInFrames, 1),
      })}
    />
    <Still
      id="Cover"
      component={Cover}
      width={1080}
      height={1920}
      defaultProps={fallback as any}
      calculateMetadata={({props}: any) => ({
        width: props.cover?.width ?? props.meta.width,
        height: props.cover?.height ?? props.meta.height,
      })}
    />
  </>
);
