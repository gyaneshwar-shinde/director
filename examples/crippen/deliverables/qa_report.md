# QA v9: PASS

- **PASS** `resolution`: 1080x1920
- **PASS** `fps`: 30.0 fps (expected 30)
- **PASS** `codec`: video h264/yuv420p, audio aac 48000Hz 2ch
- **PASS** `duration_match`: file 44.80s vs plan 44.80s
- **PASS** `target_duration`: 44.8s vs requested 45s (-0.2s)
- **PASS** `loudness`: integrated -14.0 LUFS (target -14), LRA 1.7 LU
- **PASS** `true_peak`: true peak -1.0 dBTP (ceiling -1.0)
- **PASS** `speech_over_music`: speech sits 16.1 dB above music while talking (want 14 to 30 dB)
- **PASS** `music_ending`: music is 26 dB down by the last frame (ends or fades rather than being cut off)
- **PASS** `music_presence`: music holds within 12 dB of its usual level throughout, and carries the moments without speech
- **PASS** `audio_provenance`: all 9 music/effect files are recordings from a licensed source
- **PASS** `dead_air`: no unplanned silence >= 1s
- **PASS** `black_frames`: no unplanned black frames
- **PASS** `frozen_picture`: no frozen stretches
- **PASS** `cut_cleanliness`: all cuts land in quiet audio
- **PASS** `caption_safe_zone`: caption band 0.70-0.75 of height; safe 0.14-0.78
- **PASS** `caption_pace`: 2 of 42 pages faster than 26 chars/s, 0 on screen < 0.2s: ['A lot of people', "we've done that"]
- **PASS** `speech_intelligible`: re-transcription of the final mix matches the edit: WER 2.0% (150 words)
- **PASS** `caption_sync`: caption timing vs spoken audio: median offset +0 ms, 90% within 27 ms
- **PASS** `licensing`: 9 third-party/generated assets in use, all with an allowed licence on record; 0 require on-post credit (see deliverables/credits.txt)
- **PASS** `facts`: 4 verified claims; every data graphic is backed
- **PASS** `broll_integrity`: every b-roll clip is one continuous shot with picture throughout
- **PASS** `visual_pacing`: longest stretch with no visual change: 5.4s at 00:33.50

Sheets to review:
- projects/crippen/qa/v9/sheet_01.jpg
- projects/crippen/qa/v9/sheet_02.jpg
- projects/crippen/qa/v9/layers.jpg
- projects/crippen/qa/v9/cuts.jpg