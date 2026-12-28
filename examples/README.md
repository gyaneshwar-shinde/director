# Examples

## crippen

The first full production made with DIRECTOR: a raw 2 min 23 s NASA interview with STS-1 pilot Bob Crippen, cut to a 44.8 s vertical reel.

- `deliverables/crippen_reels_1080x1920.mp4`: the finished video
- `storyboard.json`: the complete edit plan the agent wrote (spine, layers, captions, audio, grade, cover)
- `custom/MoonToMars.tsx`: a motion-graphics component written for this video
- `claims.json` and `deliverables/citations.md`: the facts ledger and its evidence
- `licence_ledger.json` and `deliverables/credits.txt`: where every piece of media came from
- `deliverables/qa_report.md`: the automated QA report for the final render

Interview and archival footage: NASA (public domain). Music: "Forest Mist Whispers" by Alejandro Magaña, chosen and cut automatically; sound effects: Mixkit recordings (Mixkit free licences, used here inside the video only). The raw footage, working files, audio stems and editor timelines are not in this repository; they are recreated by running the pipeline.

## selftest

Storyboards for the two engine self-tests described in `docs/ARCHITECTURE.md`: a flash-and-beep A/V sync and component gallery (`synctest`), and Hindi captions (`hinditest`). See `tests/README.md` for how to make their input clips.
