# Editing craft

Judgement, not rules. Each heading gives a default and the reason, so you can tell when to break it. The creative profile (`$D profile show`) and an analysed reference override all of this.

## Find the video inside the recording

A raw recording contains several possible videos. Choose one idea. Test: can you state the video in one sentence that a stranger would want to hear the end of? Everything that does not serve that sentence is cut, however good it is.

## Hook (first 1 to 3 seconds)

Viewers decide in the first second or two. Open with the line or image that creates an open question.

- Strong: a specific number, a confession, a moment of tension, a contradiction, a consequence ("my heart rate hit 130"), a striking image with a line over it.
- Weak: greetings, the speaker's name, "today I want to talk about", context before stakes.
- If the best line is in the middle, move it to the front, then go back for the setup. Check that the reordered line is still true and still understandable without what preceded it.
- The first frame must not be black, a logo or a static face. Start on motion or on a full-frame image with a caption already visible.

## Structure

Short form: hook → the minimum context needed → payoff → what it means → close. One idea per 5 to 8 seconds.

Long form: cold open (the best 15 to 30 s) → title → chapters, each with its own small hook and payoff → summary → call to action. Pace can breathe, but every chapter needs a reason to stay.

End on the line that lands, then stop. A short end card (1.5 to 2.5 s) is enough. Do not add graphics over an emotional close.

## Cutting speech

- Remove dead pauses over about 0.3 to 0.45 s, fillers, false starts, and the weaker of two takes. Keep a pause that is doing emotional work (`keep_pauses`, `tail`).
- Fast talkers need less tightening than slow ones; over-tightened speech sounds breathless and hurts trust.
- Jump cuts are acceptable in creator content. Hide the ones that distract: punch in 8 to 15% on the second half, or cover the join with b-roll.
- Never assemble a sentence the speaker did not say.

## Pacing and visual change

Short form: a visible change every 3 to 5 s. Sources of change, cheapest first: punch-in, caption style beat, graphic, b-roll, layout change. Vary them; the same move every 3 s reads as a template.

Use the reference's measured cuts per minute if one was given. Without one: 12 to 25 changes per minute for energetic short form, 6 to 12 for reflective pieces, 4 to 8 for long-form talking head.

## Framing

- Vertical from horizontal footage: follow the face (`mode: "face"`), eyes on the upper third.
- Source too small to fill the frame (enlargement over about 1.6x): use a card (`rect` + `backdrop: "blur"`), which also gives captions and graphics their own space.
- Slow pushes (`zoom` 1.0 → 1.05) add life to long sentences. Hard punch-ins mark emphasis. Do not zoom on every line.

## Captions

- 2 to 4 words per page for short form; 5 to 8 words in one or two lines for long form or calm pieces.
- Break on clause boundaries. Never leave a single orphan word that belongs to the previous phrase.
- Highlight the word being spoken; use the accent colour for numbers and the one or two words per sentence that carry the meaning.
- Position: under a card, or lower-middle for full-frame faces; never over eyes or mouth; always inside the platform safe zone (the bottom 20% of a reel is covered by the app's interface).
- Heavy weight, high contrast, a stroke or shadow that survives bright b-roll. Test over the brightest frame.
- Every spoken word is either captioned or carried by a graphic that says the same thing. Do not hide captions for long stretches.
- Correct the transcript before rendering: names, numbers, acronyms.

### Hindi and Hinglish

- Devanagari: font `Noto Sans Devanagari` or `Poppins`. Roman Hinglish: any Latin font.
- Ask which script the audience reads only if the profile does not say. Hinglish creators usually want Roman script for Hindi words and standard spelling for English words.
- Hindi ASR makes more mistakes than English (about 15% of words in testing). Always read the Hindi transcript and fix it with `retext` before captions go on screen. Numbers spoken in Hindi may be transcribed as digits; keep digits for stats.
- Sentence breaks: Whisper often gives commas instead of the danda; add `।` or sentence punctuation in `retext` so pages break on sentences.

## B-roll

- Literal beats work best: when the speaker names a thing, show the thing.
- 1.5 to 4 s per clip in short form. One continuous shot per clip. Start after the action begins and leave before it ends.
- Match the grade to the a-roll (`props.grade`), or commit to the contrast (archival against modern) as a deliberate look.
- Credit when the licence asks for it or when it is good practice (`props.credit`).
- When nothing licensable fits, an animated diagram or map is usually better than a vague stock clip.

## Graphics

- One idea per card. A number, a date, a name, a comparison.
- On screen long enough to read twice (about 0.3 s per word plus 0.5 s), and timed to the word that introduces it (`at: {"word": …, "offset": -0.15}` so it lands just before the word).
- Facts on screen need a verified claim. Put the source on the card when the fact is surprising or contested.
- Consistent system: one heading font, one body font, one accent colour, one corner radius, one motion character (snappy or smooth). Set them in `theme`.

## Sound

- Dialogue first: clean (high-pass, gentle denoise, EQ, compression, de-ess, limit) and clear of the music by the margin of the chosen balance (`sound.md`) while the speaker talks.
- Music supports the emotional arc; lower energy under dense information, a lift into the payoff, out or down for the close. Loop points and endings should not be audible; fade out under the end card.
- Sound effects: quiet and motivated. A soft whoosh on a transition, a pop on a graphic entrance, a riser into a reveal, a sub drop on the end card. If you notice the effect, it is too loud (start around −12 dB).
- Cut on or just before a beat when the music has a clear pulse (`$D beats file.wav` gives the grid).
- Master to the platform target: −14 LUFS integrated, −1 dBTP for all current social platforms.

Use recorded music from the library (`sound.md`). The generated beds (`$D music`) are a fallback only: they are safe from claims but sound synthetic, and QA flags them. For a signature track, the user should supply licensed music; register it with `$D assets add --licence OWNED`.

## Colour

Correct first, then style. Fix exposure and white balance using the picture notes, protect skin tones, then add a look in small amounts. Check a still of the brightest and darkest shot. A webcam or phone source cannot be graded into a cinema camera: aim for clean and consistent.

## Platform notes

| platform | frame | length that works | notes |
|----------|-------|-------------------|-------|
| Reels, Shorts, TikTok | 1080×1920, 30 fps | 15 to 60 s (up to 90 s for stories) | interface covers the top 10 to 14% and bottom 20 to 25%; captions essential (most viewing is muted); first frame is the cover unless one is set |
| YouTube | 1920×1080 (or 4K), source fps | 6 to 15 min typical | chapters, larger type than you think for phone viewing, cold open before the title |
| LinkedIn | 1080×1350 or 1080×1080 | 30 to 90 s | captions essential, calmer pacing, professional tone |
| Ads | per placement | 6, 15, 30 s | product and promise in the first 2 s, legal text legible, check the platform's ad policies |

TikTok business accounts may only use music from TikTok's Commercial Music Library or music they hold a licence for. Platform rules change; if the job depends on a specific limit, check the platform's current documentation.
