# Extending DIRECTOR

The system is modular on purpose: no single model, provider or engine is essential. When a job needs something that is missing, find or build the piece, test it, and plug it in. Do not tell the user it worked until you have run it and looked at the result.

## Map of the system

```
DIRECTOR_HOME/
  bin/director           launcher
  director/              Python package (one module per concern)
    cli.py               subcommands
    project.py           init, ingest (mezzanine, audio extraction, black-bar crop)
    transcribe.py        speech → words.json (providers: mlx-whisper, whisper.cpp)
    analyze.py           sentences, pauses, fillers, retakes, picture stats → transcript.md
    faces.py             face track for reframing (OpenCV YuNet)
    plan.py              storyboard → resolved.json (frame-exact, quiet-point cut snapping)
    captions.py          caption pages, SRT / VTT / ASS
    audio.py             dialogue assembly, processing chain, ducking, mix, loudness
    sound.py             fallback synthesiser (SFX, music beds)
    musiclib.py          audio library: analysis, track choice, beat-aligned editing
    audiosources.py      Mixkit search and fetch (capped), inbox sources
    render.py            Remotion render, stills, cover, lite (ffmpeg-only) render
    matte.py             Apple Vision person matte, vid.stab stabilisation
    assets.py            licensed media providers, ledger, credits
    research.py          OpenAlex, Crossref, Wikipedia, World Bank; claims ledger; citations
    reference.py         reference video analysis
    qa.py                automated checks, contact sheets
    export.py            OTIO / EDL / FCPXML timelines, deliverables
    profile.py           persistent creative memory
    doctor.py            capability matrix, setup
  engine/                Remotion project (React): Director.tsx, ARoll.tsx, Captions.tsx, Cover.tsx, graphics/, lib/
  tools/personmatte.swift
  registry/              platforms.json, components.json
  profile/               creative_profile.json, feedback.jsonl
  projects/, cache/, tests/, docs/
```

The contract between everything is `plan/resolved.json`. A new renderer, exporter or check only has to read that file.

## Adding things

**A motion-graphics component.** Per project: `projects/<slug>/custom/<Name>.tsx` (see `components.md`). To make it built-in: add it under `engine/src/graphics/`, export it from `graphics/index.ts`, document its props in `registry/components.json`, render a still to prove it, and note it in `docs/CAPABILITIES.md`.

**A platform or format.** Add a preset to `registry/platforms.json` (size, fps, safe zones, loudness, bitrate, limits, cover size).

**A media provider.** In `assets.py`, write a function `(q, kind, limit, **opts) -> [candidates]` using `_cand(...)` with the licence name and URL exactly as the provider reports them, add it to `PROVIDERS` and `DEFAULT_ORDER`, and extend the download resolver in the same file. The licence classifier decides what is allowed; never hard-code "allowed" for a provider whose files carry mixed licences.

**A transcription model.** `transcribe.py` has a provider switch. For Roman-script Hinglish, the planned addition is `Oriserve/Whisper-Hindi2Hinglish` (GGML build through whisper.cpp): download the model, add it as a provider option, and measure word error rate on a real clip before recommending it. `--model` already accepts any MLX Whisper repo.

**A research source.** Add a function and subcommand in `research.py`. It must return the URL and enough text to quote; the ledger rules do not change.

**A QA check.** Add a block in `qa.py` that calls `rep.add(name, "PASS|WARN|FAIL", message)`. Every defect found by hand that could have been measured should become a check.

**A sound.** `sound.py`: add a generator to the SFX table or a mood to `MOODS`.

**A render engine.** The `lite` renderer in `render.py` shows the minimum: read `resolved.json`, produce a silent video; the audio mix and mux are shared. Candidates evaluated but not integrated: HyperFrames (HeyGen, Apache-2.0, HTML-based, no company-size licence condition) as an alternative to Remotion; Blender or three.js for true 3D; MoviePy for scripted compositing.

**Generative media.** Higgsfield, or any image / video / music / voice generator the user has access to, fits as an asset source: generate, save into `assets/`, register with `$D assets add --licence ORIGINAL --source "<tool>: <prompt>"`. Paid generation spends the user's credits: ask before using it. Never generate a real person's likeness or voice without consent.

## Discovering tools

When the job calls for a capability that is not here (true 3D, rotoscoping beyond a person matte, voice cloning, upscaling, lip-synced dubbing, a better denoiser):

1. `$D doctor` and `ffmpeg -filters` first: ffmpeg-full already includes vid.stab, rubberband, loudnorm, arnndn, zscale, lut3d and much more.
2. Search for current open-source and API options. Check: licence (commercial use?), maintenance, whether it runs on this machine (Apple Silicon, 16 GB RAM, limited disk), download size, and cost.
3. Install into the project environment (`uv pip install --python .venv/bin/python …`, `npm install` in `engine/`), never system-wide without telling the user. Do not download or run binaries from sources you cannot verify.
4. Prove it on a short clip. Measure or look at the output.
5. Wire it in behind a subcommand or a storyboard key, add it to `doctor.py`, and record it in `docs/CAPABILITIES.md` as tested, with the date and what was tested.

If it cannot be made to work, say so plainly and offer the closest thing that does.

## Machine notes

- Remotion needs Node 18 or newer and downloads a headless Chromium on first render.
- `ffmpeg-full` (Homebrew, keg-only) is required for libass, vid.stab and rubberband; the plain `ffmpeg` formula lacks them. `common.py` prefers it automatically.
- Models are cached under `cache/models` (Whisper large-v3-turbo is about 1.6 GB). Renders, mezzanines and mattes add up: check free disk before long projects and clear `cache/reference` and old `renders/` when a project is delivered.
- Remotion licence: free for individuals and companies of up to 3 people; a company licence is required beyond that. Tell the user once; do not decide for them.
- The person matte and `say`-based test voices are macOS-only. Everything else is cross-platform in principle but has only been run on macOS (Apple Silicon).
