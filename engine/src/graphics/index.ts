import React from 'react';
import {BarChart, Comparison, Diagram, LineChart, Stat, Timeline} from './data';
import {Map} from './map';
import {Backdrop, Callout, Flash, Image, Letterbox, LightLeak, Particles, ProgressBar, Video} from './media';
import {CTA, KineticText, List, LowerThird, Quote, SourceTag, Title} from './text';

// Built-in component registry. Keep registry/components.json (the planner's catalogue) in sync.
export const components: Record<string, React.FC<any>> = {
  Title, KineticText, LowerThird, Quote, List, SourceTag, CTA,
  Stat, BarChart, LineChart, Timeline, Comparison, Diagram,
  Map,
  Video, Image, Backdrop, Particles, ProgressBar, Callout, LightLeak, Flash, Letterbox,
};
