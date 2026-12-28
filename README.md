# DIRECTOR

An autonomous video production studio for Claude: raw talking-head footage in, a researched, captioned, sound-designed, QA-checked video out.

- **The skill** (what Claude follows): [skill/SKILL.md](skill/SKILL.md) and [skill/references/](skill/references/)
- **What actually works**, with evidence: [docs/CAPABILITIES.md](docs/CAPABILITIES.md)
- **How it is built**: [docs/ARCHITECTURE.md](docs/ARCHITECTURE.md)
- **What comes next**: [docs/ROADMAP.md](docs/ROADMAP.md)
- **Finished examples**: a [documentary reel](examples/crippen/) and a [cinematic trailer](examples/crippen/trailer/) from the same interview

## Install

Written from the build on one Mac; not yet re-run on a clean machine.

```bash
git clone https://github.com/gyaneshwar-shinde/director.git && cd director
brew install ffmpeg-full
uv venv --python 3.13 .venv && uv pip install --python .venv/bin/python -r requirements.txt
(cd engine && npm install)
ln -s "$PWD/skill" ~/.claude/skills/director     # makes /director available in Claude Code
bin/director doctor
```

The speech model (about 1.6 GB) and a headless browser for rendering download on first use.

## Use

In Claude Code, give it footage and a brief:

> /director make a 45 second reel from ~/Movies/talk.mp4, here is a reference: <link>

By hand:

```bash
bin/director doctor
bin/director init myvideo --footage ~/Movies/talk.mp4 --platform reels --duration 45
bin/director understand myvideo          # then write projects/myvideo/plan/storyboard.json
bin/director render myvideo --draft
bin/director qa myvideo
bin/director render myvideo && bin/director qa myvideo && bin/director cover myvideo && bin/director export myvideo
```

Optional free API keys for better stock footage, pictures and sound effects go in `.env` at this folder's root:

```
PEXELS_API_KEY=
PIXABAY_API_KEY=
UNSPLASH_ACCESS_KEY=
EUROPEANA_API_KEY=
FLICKR_API_KEY=
OPENVERSE_CLIENT_ID=
OPENVERSE_CLIENT_SECRET=
FREESOUND_API_KEY=
```

Pictures come from many libraries, chosen by subject (museums for art, archives for history, NASA for space, stock sites for modern life), with every licence checked and recorded. See [skill/references/image-sourcing.md](skill/references/image-sourcing.md).

### Effects, chosen for a reason

A registry of 67 effects and 10 film looks ([registry/effects.json](registry/effects.json)): documentary (parallax, paper cut-outs, torn paper, newspaper, article highlighting, investigation board, hand-drawn marks, freeze-frames), fast-cut (snap and crash zooms, whip pans, speed ramps, glitch, RGB split, split screen, loops), film looks (35mm, Super 8, VHS, bleach bypass, archive, teal-orange and more), type (typewriter, scramble, masked reveal, editorial headline) and sound (including deliberate silence). Each entry says what it is for and when to leave it out. The skill picks a few per video from the script and footage, states a reason for each, and a check blocks strobing and flags clutter. Previews: [docs/effects/](docs/effects/). Guide: [skill/references/effects.md](skill/references/effects.md).

```bash
bin/director effects list
bin/director effects kit documentary
bin/director effects check <project>
bin/director trends list
```

### News and archive evidence

For factual videos the skill researches the record behind the script: it searches news indexes and publisher feeds, finds primary documents, pulls authentic public-domain film (newsreels, government film, NASA), and keeps an evidence file tying every headline, document and clip to a claim, a publisher, a date and a licence. Headlines are confirmed against the publisher's own page before they can be shown. News publishers' pages and footage are cited in original graphics (headline montage, news card, document reveal, citations), never copied, and nothing is fabricated. Previews: [docs/effects/news.jpg](docs/effects/news.jpg). Guide: [skill/references/news-and-archive.md](skill/references/news-and-archive.md).

```bash
bin/director news sources
bin/director news search <project> --q "..." --from 2026-12-01
bin/director news confirm <project> --id e1
bin/director news check <project>
```

### Editing styles

Give it footage and it first asks which look you want, then edits. Name one up front to skip the question ("edit this in Red Studio"), or mix them.

| Style | Look | Best for |
|---|---|---|
| Red Studio | Red sets, polaroids, typewriter and handwriting | Stories about people |
| Dark Stage | Black set, one glowing red word per sentence | Podcasts, strong opinions |
| Paper Collage | Kraft paper, black-and-white cutouts, torn labels | History, explainers |
| Quiet Explainer | Calm headline, small captions, thin-line diagrams | Teaching, talking to camera |
| Beat Flash | White silhouette flashes, cuts on the beat | Travel, recaps |
| Outline | Outlined person on black, giant word behind the head | One powerful quote |
| Magazine | The bold styles mixed | High-energy promos |
| Cinema | Slow motion, words in the picture, silence before the drop | Mood films, landscapes |
| Blockbuster | Title cards, drums, big hits | Real stories as a trailer |

Magazine, Cinema and Blockbuster have carried whole videos; the others have been rendered as sections or, for Quiet Explainer, test stills. Recipes: [skill/references/styles.md](skill/references/styles.md). Cutting people out of footage needs macOS.

## Requirements

macOS on Apple Silicon (as tested), Homebrew `ffmpeg-full`, Node 18+, Python 3.11+ with the packages in `.venv`. The render engine is Remotion, which is free for individuals and for companies of up to 3 people and needs a company licence beyond that.

## Music and sound effects

DIRECTOR uses recorded audio, not synthesised: it searches Mixkit and fetches a few candidates per video, analyses them, cuts the best one to the edit on its own beat grid, and mixes it under the voice. Pixabay and YouTube Audio Library tracks are used from a folder you download into (neither allows automated download). Details and licence rules: [skill/references/sound.md](skill/references/sound.md). Downloaded audio stays in `library/`, which is not part of this repository.

## Icons and animations

Lucide icons are built in and found by meaning (`bin/director icons --q "heartbeat"`). Lottie animations play at their true speed: Google's animated emoji are searched and fetched automatically (credit required), and free LottieFiles animations are imported after you download them, since the site does not allow automated access. Details: [skill/references/components.md](skill/references/components.md).

## Licence

DIRECTOR's own code and documentation are released under the [MIT licence](LICENSE).

That licence does not cover third-party material: Remotion (its own licence, see Requirements), the other dependencies, and the NASA footage in the example video (public domain; NASA does not endorse this project).
