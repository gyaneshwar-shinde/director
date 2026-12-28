// Bundled, offline, OFL-licensed fonts (Fontsource). Add a family: `npm i @fontsource/<name>` in engine/,
// import its weights here, and list it in registry/fonts.json so the planner knows it exists.
import '@fontsource/inter/400.css';
import '@fontsource/inter/500.css';
import '@fontsource/inter/600.css';
import '@fontsource/inter/700.css';
import '@fontsource/inter/800.css';
import '@fontsource/inter/900.css';
import '@fontsource/montserrat/500.css';
import '@fontsource/montserrat/700.css';
import '@fontsource/montserrat/800.css';
import '@fontsource/montserrat/900.css';
import '@fontsource/poppins/400.css';
import '@fontsource/poppins/500.css';
import '@fontsource/poppins/600.css';
import '@fontsource/poppins/700.css';
import '@fontsource/poppins/800.css';
import '@fontsource/poppins/900.css';
import '@fontsource/anton/400.css';
import '@fontsource/bebas-neue/400.css';
import '@fontsource/playfair-display/500.css';
import '@fontsource/playfair-display/700.css';
import '@fontsource/playfair-display/900.css';
import '@fontsource/playfair-display/500-italic.css';
import '@fontsource/playfair-display/700-italic.css';
import '@fontsource/reenie-beanie/400.css';
import '@fontsource/jetbrains-mono/500.css';
import '@fontsource/jetbrains-mono/700.css';
import '@fontsource/noto-sans-devanagari/400.css';
import '@fontsource/noto-sans-devanagari/600.css';
import '@fontsource/noto-sans-devanagari/800.css';
import {useEffect, useState} from 'react';
import {continueRender, delayRender} from 'remotion';

// Every declared face is local to the bundle, so loading all of them is cheap and guarantees that no
// frame is ever captured with a fallback font (including Devanagari subsets).
export const useFontsReady = () => {
  const [handle] = useState(() => delayRender('fonts'));
  useEffect(() => {
    const faces: FontFace[] = [];
    document.fonts.forEach((f) => faces.push(f));
    Promise.all(faces.map((f) => f.load().catch(() => null)))
      .then(() => document.fonts.ready)
      .then(() => continueRender(handle));
  }, [handle]);
};

// Latin families fall back to Devanagari-capable faces so Hindi and Hinglish render in any style.
export const fontStack = (family?: string) =>
  `"${family || 'Inter'}", "Poppins", "Noto Sans Devanagari", system-ui, sans-serif`;
