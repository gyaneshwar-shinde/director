# QA rubric

`$D qa <slug> [--render v3] [--no-transcribe]` inspects the newest render (or the named one) and writes `qa/<render>/report.md`, `report.json` and contact sheets. Verdict: FAIL if any check fails, WARN if any warns, otherwise PASS.

QA is a loop, not a stamp. On the first real production with this system it took five renders to reach PASS, and the checks caught defects that a first look at the contact sheet had missed: 0.7 s of black inside a b-roll clip, two clips that ran across a shot change, cuts landing inside words, and captions hidden under a graphic. A separate flash-and-beep test exposed a 29 ms lip-sync error from audio filter latency.

## Automated checks

| check | what it measures | FAIL / WARN means | usual fix |
|-------|------------------|-------------------|-----------|
| `resolution`, `fps`, `codec` | file against the platform preset | wrong size or a draft passed off as final | render without `--draft` |
| `duration_match` | file length against the plan | render or mux problem | re-render; check the log |
| `target_duration` | against `meta.target_duration` | more than about 5 to 10% off | cut or restore an idea in the spine |
| `platform_limit` | upload limits | too long for the platform | shorten |
| `loudness`, `true_peak` | integrated LUFS, dBTP of the final file | off target by more than 1 LU, or peaks over the ceiling | should be automatic; check `audio.mix` overrides |
| `speech_over_music` | dialogue stem against music stem while speaking | outside the range of the chosen `mix.balance` (WARN), more than 3 dB under it (FAIL) | lower `music_gain_db`, raise `duck_db` depth |
| `dead_air` | unplanned silence of 1 s or more | a gap with no speech, music or effect | add music, trim, or mark the gap as intended |
| `black_frames` | black picture outside planned gaps | a missing or black clip | check the layer's `src` and `startFrom` |
| `frozen_picture` | frames not changing for 1.5 s or more | stalled video or an over-long still | add motion (`kenburns`), shorten |
| `cut_cleanliness` | speech energy at each audio cut, against the quietest point nearby | a cut that lands inside a word | move the range by one word, start after a breath, or cover with an effect |
| `caption_safe_zone`, `caption_overflow`, `caption_lines` | caption band against safe zones; words wider than the box | captions under the app interface or spilling | change `position`, `size`, `maxChars` |
| `caption_pace` | characters per second per page | many pages too fast to read | fewer words per page will not help; slow the edit or accept for fast speakers |
| `caption_coverage` | spoken words that never appear in captions | words hidden by `hide_during` | make sure a graphic says those words, or stop hiding |
| `caption_face_overlap` | caption band against the tracked face | captions over the face | move captions or reframe |
| `speech_intelligible` | re-transcribes the final mix and compares it with the edit (word error rate) | dialogue damaged, masked by music, or cuts that broke words | fix the mix or the cuts; under about 5% is normal ASR noise |
| `caption_sync` | caption timing against the re-transcribed audio | median offset over about 80 ms | should be near 0; investigate audio processing if not |
| `licensing` | every media file used against the ledger | unledgered or disallowed media | fetch through `assets`, or replace |
| `facts` | fact layers against the claims ledger | a graphic without a verified claim; a false claim still spoken | research it, cut it, or correct it on screen |
| `broll_integrity` | each b-roll clip's used range | a shot change, black, or running past the end of the source | sheet the clip and choose a new `startFrom`, or slow it with `playbackRate` |
| `upscale` | how far the a-roll is enlarged | over 1.6x: soft picture | card layout (`framing.rect`), `fit` mode, or accept for archival material |
| `effects` | the plan against the restraint rules in `effects.md`: flashes per second, strong effects per minute, kinds of transition, clashing styles, graphics on screen at once, a stated reason for each timed effect, sound-effect density, text size, generated pictures in factual videos | FAIL: more than three flashes in a second. WARN: any other rule | remove or space the effects; pick one family; add the `why`; enlarge the type; replace or label the picture |
| `strobing` | brightness of every frame of the finished file: swings of 10% or more that reverse within a third of a second | more than three in any second: unsafe for photosensitive viewers, do not deliver | remove flashes, slow the cutting between very dark and very bright shots |
| `news` | every news, document and citation graphic against `research/evidence.json`; media classes and labels | FAIL: no evidence id, wording that is not the recorded headline, unconfirmed headline, wrong publisher or date, quotation not in the evidence, unlicensed page scan. WARN: illustrative or reconstructed picture with no label, unclassified picture |
| `sources` | cross-verification of claims that have evidence | WARN: a significant claim rests on one publisher and no primary document |
| `visual_pacing` | longest stretch with no visual change | over 7 s in short form (20 s in long form) | punch-in, b-roll or a graphic |

A/V sync itself was verified with a flash-and-beep test pattern (`tests/footage/sync_pattern.mp4`, storyboard `examples/selftest/synctest.storyboard.json`): audio lands on the exact frame for normal-speed segments and within about 15 ms for speed-changed ones. Re-run that test after changing the audio chain or the renderer.

## What only your eyes can check

View every sheet at full size. Automated checks cannot see these:

- `sheet_NN.jpg` (a frame every 1.5 s): Is the first frame strong? Does anything look broken, empty or unintended? Is the speaker framed well in every segment? Do graphics and captions collide? Is text legible against its background at every point? Are colours and type consistent?
- `layers.jpg` (each layer mid-life): spelling, numbers match the claims ledger, nothing cut off, nothing outside the safe zone, credit present where required.
- `cuts.jpg` (first frame after each cut): no flash frames, no half-transitions, no awkward expressions held on a cut.
- B-roll content: does each clip show what the speaker is saying at that moment? Is it the right subject, era and place? A licensed clip of the wrong rocket is still wrong.
- Story: read the resolved timeline text top to bottom. Does it make sense to someone who has not seen the raw footage? Is the meaning the speaker's?

For motion you cannot judge from stills (a transition, an animation's feel), render the span with `--range` and sheet it densely: `$D sheet renders/vN.mp4 --start 13.5 --end 15 --every 0.1`.

You cannot hear the mix. Rely on the measured checks (loudness, speech-over-music, intelligibility, cut cleanliness, sync), keep effects conservative, and tell the user that a human listen is still worthwhile before publishing.

## Accepting a warning

A WARN may stand when you can say why: an upscale warning on 1981 film footage, a fast caption page from a fast talker, a long static stretch on a deliberately quiet close. Write the reason in the final report. Never accept a FAIL.

## After PASS

Run QA on the final full-resolution file, not only the draft. Then `cover` and `export`. Report the verdict, the number of rounds, what was fixed and which warnings you accepted.
