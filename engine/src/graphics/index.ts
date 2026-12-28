import React from 'react';
import {BarChart, Comparison, Diagram, LineChart, Stat, Timeline} from './data';
import {Icon, IconRow, Lottie} from './icons';
import {Map} from './map';
import {Backdrop, Callout, Flash, Image, Letterbox, LightLeak, Particles, ProgressBar, Video} from './media';
import {CTA, KineticText, List, LowerThird, Quote, SourceTag, Title, TrailerCard} from './text';

// Built-in component registry. Keep registry/components.json (the planner's catalogue) in sync.
export const components: Record<string, React.FC<any>> = {
  Title, KineticText, LowerThird, Quote, List, SourceTag, CTA, TrailerCard,
  Stat, BarChart, LineChart, Timeline, Comparison, Diagram,
  Map,
  Icon, IconRow, Lottie,
  Video, Image, Backdrop, Particles, ProgressBar, Callout, LightLeak, Flash, Letterbox,
};
