# Cinematic trailer

For "make it a trailer", "cinematic", "epic", "teaser". Worked example: `examples/crippen/trailer/storyboard.json`.

## Shape (40 to 60 s)

1. **Cold open, 2 to 3 s.** One dark image, one short date or place card, one low hit. Letterboxed band, black above and below.
2. **The quiet line.** The speaker's most tense sentence over close, still shots. A riser underneath. No drums yet.
3. **Black, under a second.** Everything stops. One heartbeat or nothing.
4. **The hit.** The strongest picture on the track's biggest drop. The band opens to full frame here; that change of shape is the effect.
5. **Montage.** Cuts on beats, 1 to 3 beats a shot. Title cards of two to four words between shots. Spoken lines carry the story; the music makes room and comes back.
6. **The turn.** A new idea, slower shots, back to the speaker.
7. **The stop.** Music cuts dead before the most human line. Leave that line almost bare.
8. **Black, then the title** on the final hit, held while it rings out (4 s).

Find the lines first: read the transcript for the sentence that raises a question, the one that names the stakes, and the one that hurts. Do not join half-sentences into something the speaker did not say. Title cards are factual claims: verify them and attach `claims`.

## Ingredients

- `TrailerCard` for cards; `Video` props `shake` (12 to 30), `flashIn` (0.3 to 0.9), `vignette`.
- Band: `framing.rect` for the speaker and the same rect as `props.frame` (with `"radius": 0`) for b-roll in act 1.
- Grade: contrast 1.2 to 1.35, saturation 0.5 to 0.8, slightly cool; keep fire warm. `fx`: vignette 0.55, grain 0.09.
- Old tape often has a thin black border: start `kenburns` at scale 1.045.
- `"audio": {"mix": {"balance": "trailer"}}`.
- Music: `$D library browse --kind music --q "action trailer percussion"`, fetch with `--pick`. Choose a track with a real breakdown and drop (`$D library show`), then lay its sections:

```bash
$D library arrange <project> --id mixkit:epical-drums-02 --dur 48.9 --name drums --parts '[
  {"from": 58.0, "to": 89.2, "at": 10.17, "fade_out": 0.12},
  {"from": 113.98, "to": 118.4, "at": 44.47, "fade_out": 1.0, "gain_db": 5}]'
```

  `from` is a beat with a hit on it, `at` the video moment it must land on. Resolve once to get segment times, arrange, then resolve again. Use `gap` entries whose length is a whole number of beats for montages, so cuts stay on the grid.
- Effects: an impact (`align: "peak"`) on the hit and the title, a drum on each card, heartbeats in the silences, one riser into the black.

Check: `speech_intelligible` must still pass, `true_peak` on the encoded file, and look at a frame of every card for width.
