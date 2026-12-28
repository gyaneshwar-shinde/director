# Roadmap

Ordered by how much each item would improve real output. Status as of 2026-12-28. See `CAPABILITIES.md` for what is already verified.

## Next: prove it on the creator's own footage

1. **A real job.** Run the full loop on the user's own talking-head footage, with their reference links and their taste. Everything so far was proven on NASA public-domain material.
2. **A human listen.** Everything about sound is verified by measurement only. Have a person judge the dialogue processing, the chosen track, the splice, and effect levels once, and tune the defaults (`music_bed_db`, `duck_db`, `carve_db`, `ride_db`, effect gains).
3. **Stock keys.** Add free Pexels, Pixabay and Freesound keys to `.env`, then verify search and fetch for each.
4. **Hindi and Hinglish on real speech.** Test on a real recording; install and measure the Hinglish fine-tuned model; decide the default script per creator.
5. **Open an exported timeline** in Premiere, Resolve or Final Cut and fix whatever does not relink.

## Then: widen what is verified

6. Remaining transitions (dip, whip-up, push, slide, fade, blur, punch) and caption modes (`word`, `build`), each viewed frame by frame.
7. Formats: 4K, square, 4:5, 60 fps; a long-form (8 to 12 min) project with chapters.
8. Multi-source: two-camera cuts and best-take selection; validate retake detection on footage that has retakes.
9. Phone footage: rotation metadata, variable frame rate, HDR (Dolby Vision / HLG) tonemapping.
10. Stabilisation on genuinely shaky footage; matte quality on high-resolution footage with hair and hands.
11. `director setup` on a clean machine; a one-command self-test that re-runs the sync, Hindi and component projects and compares against stored results.

## Then: new capability

12. **Music.** A larger generative vocabulary, or integration with a licensed library or an AI music service (with the user's account and approval).
13. **True 3D.** `@remotion/three` for 3D type, product shots and camera moves; Blender for heavier scenes.
14. **Generative b-roll and images** through the user's Higgsfield or similar account, registered in the ledger, with an explicit spend approval step.
15. **Tracking and rotoscoping** beyond the person matte: point and planar tracking for labels pinned to objects; object segmentation.
16. **Voice.** Stronger speech enhancement (learned denoise / de-reverb), optional voice-over generation and dubbing with consent rules.
17. **Engine choice.** Integrate HyperFrames as a second full compositor so graphics-heavy work does not depend on Remotion's licence terms.
18. **LUT support and shot matching** for multi-camera colour.
19. **Auto-chaptering, titles and thumbnails A/B variants** for YouTube; per-platform re-cut command that adapts one storyboard to several formats.
20. **Learning loop.** Feed published-video performance (retention curves) back into the creative profile.

## Standing rule

Nothing moves from this file to `CAPABILITIES.md` as verified until it has been run on real input and the result has been measured or viewed.
