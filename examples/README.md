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

### trailer

`crippen/trailer/` is a second cut of the same interview: a 49 s cinematic trailer, "The First Flight", with title cards, camera shake and music that leads. It has its own storyboard, heart-rate graphic (`HeartMonitor.tsx`), facts, credits and QA report. Music: "Epical Drums 02" by Grigoriy Nuzhny (Mixkit). An independent edit, not made or endorsed by NASA.

## selftest

Storyboards for the two engine self-tests described in `docs/ARCHITECTURE.md`: a flash-and-beep A/V sync and component gallery (`synctest`), and Hindi captions (`hinditest`). See `tests/README.md` for how to make their input clips.

`graphics.storyboard.json` exercises the icon and Lottie components in the `synctest` project. It needs `timing-square.json` (a made-for-testing animation whose square moves at a known speed) in the project's `assets/lottie/`, plus two emoji: `director assets search synctest --kind lottie --q "rocket fire"`, then `assets fetch synctest --id notoemoji:1f680 notoemoji:1f525`.
