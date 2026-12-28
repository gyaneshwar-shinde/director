# Sound: music and effects that do not sound machine-made

Every video gets **recorded** music and **recorded** effects. The synthesiser (`$D music`, `$D sfx`) is a last resort for when nothing can be fetched and the library is empty; QA flags any render that uses it (`audio_provenance`).

## Where audio comes from

| Source | How it gets in | Licence on record | Credit | Notes |
|---|---|---|---|---|
| **Mixkit** | `$D library find` searches and fetches a few candidates per request | Mixkit Stock Music Free License / Sound Effects Free License | none | Music: fine for social video, YouTube, online ads. Not for TV/radio, games, or remixes. Mixkit's terms forbid mass downloading by script, so `find` is capped at 8 files per call. Never loop it to stock up |
| **Pixabay** | the user downloads; drop in `library/audio/inbox/pixabay/` | Pixabay Content License | none | No script access: the site blocks automated clients and its terms forbid scraping. Some tracks are registered with Content ID (shield icon on the site) and can draw a claim: prefer tracks without it, keep the track URL |
| **YouTube Audio Library** | the user downloads in YouTube Studio; drop in `inbox/youtube-audio-library/` (or `inbox/youtube-audio-library-cc-by/` for tracks marked attribution required) | YouTube Audio Library License, or CC BY 4.0 | CC BY tracks only | Reachable only inside a signed-in Studio. YouTube's help page grants use on YouTube; QA warns if such a track is in a Reels/TikTok video |
| The user's own / separately licensed | `inbox/owned/` | Owned | none | |

After files land in the inbox: `$D library scan` files them, reads title and artist from the file, measures them and records the licence. Sub-folders `music/` and `sfx/` decide the kind (otherwise under 12 s counts as an effect). Other sub-folder names become tags (`inbox/pixabay/music/lofi/track.mp3`).

Downloaded audio never goes into a git repository or a deliverable as a separate file: every one of these licences forbids redistributing the files themselves.

## Choosing music: let the tool audition

```bash
$D library auto <project> --q "cinematic inspiring documentary" --dur 44.8 --hit 5.68 [--energy 0.45]
```

This shortlists by brief, fetches more candidates from Mixkit if the library is thin, cuts **every** shortlisted track to the video, and keeps the one whose edit serves it best. It prints the ranking and the reason. Use it by default; override with `$D library use <project> --id <id> --dur … --hit …` when you have a better reason.

- `--q`: mood and genre words from the brief and the reference (`documentary`, `cinematic`, `upbeat`, `lofi`, `tech`, `tension`, `trendy`…). Synonyms are expanded for you.
- `--hit`: the one moment the music should lift on: the end of the hook, the reveal, the title. Read its time from `$D resolve`. The editor lays the track so an energy lift lands exactly there.
- `--energy` 0 (still) to 1 (driving). Talking-head explainers sit at 0.3 to 0.5; hype edits 0.7+.
- Tracks with singing or speech are excluded automatically (checked with the speech model); `--vocals` allows them.

What the editor does with a track (`fit` in `director/musiclib.py`):
1. Finds the beat grid, the energy lifts, where the intro ends and whether the track has a composed ending.
2. Builds candidate edits: straight through; one splice into the real ending; continuous with a fade. Splices are made on bar lines, between two places where the next bar has the same notes and level, so the ear hears the track continue.
3. Scores each edit: is the music present throughout, does it lift on the hit, does it end rather than stop. Keeps the best and reports the others (`considered`).

Read the report. `quality: audible` on a splice, `presence` under 0.8 or `ending` 0.35 means try another track or another hit.

## Choosing effects

Kinds: whoosh, impact, sub_drop, riser, swell, downlifter, ambience, camera (shutters), paper, ui, click, pop, ding, projector, typing (keyboards), glitch, shimmer, tick, cash. What each is for, and when it distracts: `effects.md` and `$D effects list --family sound`. No downlifter recording is in the library yet: use a recorded riser with `"reverse": true`. The projector kind currently holds tape-reel recordings only.

**Silence is a sound effect.** `audio.silence: [{at, dur, fade, keep_sfx, why}]` takes the music (and effects) out for a beat so the next line lands. Keep it rare (two or three a video) and short (under a second or so).

```bash
$D library find --kind sfx --q "whoosh" --n 3 --max-dur 6     # fetch a few real ones (strict: must match every word)
$D library sfx --kind whoosh                                   # what is already held
$D library use <project> --id mixkit:fast-air-sweep-transition --name sweep
```

`use` trims silence, brings the effect to a common loudness and prints `loudest_at`. Because every effect is levelled, `gain_db` means the same for all: about −9 for a moment that should be felt (impact on a title, end-card thud), −12 for transitions, −14 to −16 for small accents and textures.

Placement:
- A whoosh or riser must **arrive** on the cut: `"align": "peak"` puts its loudest moment on the anchor, `"align": "end"` ends it there.
- An impact, pop or click starts on the anchor (no `align`).
- Match the effect to the picture's subject when there is one (a rocket pass under a launch shot beats a generic whoosh).
- Three to eight effects in a 45 s video. Every one must mark something the viewer sees. Do not stack an impact on a musical lift that already does the job.

## Cutting to the beat

A fitted track writes its beat times beside it (`assets/music/<name>.json`). Any anchor can be nudged onto the nearest beat, or placed on one:

```json
{"at": {"word": 137, "snap": "beat"}}          // moves at most 0.22 s (snap_max) to land on a beat
{"at": {"beat": 16}}                            // the 17th beat of the track
```

Snap b-roll cut-ins and graphic entrances. Do not snap anything that must stay on a spoken word (a number appearing as it is said).

## The mix (automatic for library tracks)

- Choose how present the music is with `audio.mix.balance`:

| balance | speech over music while talking | use |
|---|---|---|
| `subtle` | 14 to 30 dB | interviews and tutorials where music is only felt |
| `balanced` (default) | 9 to 18 dB | everything else: clearly audible, comes forward in the gaps |
| `trailer` | 6 to 14 dB | trailers, hype edits: music leads and just makes room for words |

- Each balance sets `music_bed_db`, `duck_db`, `carve_db` (extra cut in 250 Hz to 4 kHz while someone speaks, so words stay clear) and `ride_db` (lifting the track's quiet passages).
- The renderer measures the encoded file and re-limits it if AAC pushed peaks over the ceiling.
- Change any of these under `audio.mix` in the storyboard, or per track.

QA checks the result: `speech_over_music` (range depends on the balance), `music_presence` (no stretch where it sinks away, nothing near-silent when no one speaks), `music_ending` (not chopped), `audio_provenance` (recordings, not synthesis), `speech_intelligible`.

## Sound-only revisions

`$D render <project> --picture-from v6` reuses the picture of render `v6` and muxes a new mix in seconds. It refuses if anything visible changed.

## "Use the viral audio"

Trending songs on Instagram and TikTok are licensed to be added **inside those apps**, and for business accounts only from the app's commercial library. They cannot be mixed into a file made outside the app: the platform will mute or claim it, and it is not licensed. So:

1. Cut the video to a cleared library track in the **style** of the trend (genre, tempo, energy): `--q "trendy phonk energetic"` or whatever the trend is.
2. `$D export` also writes `<name>_no_music.mp4` (voice and effects only) and adds instructions to `post.txt`: upload that file, add the trending sound in the app at 10 to 20% volume. The tempo the edit was cut to is given so the user can pick a sound that fits.
3. Tell the user which of the two files to post for which purpose. Never download or rip a commercial song.
