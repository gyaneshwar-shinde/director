# QA trailer4: WARN

- **PASS** `resolution`: 1080x1920
- **PASS** `fps`: 30.0 fps (expected 30)
- **PASS** `codec`: video h264/yuv420p, audio aac 48000Hz 2ch
- **PASS** `duration_match`: file 48.87s vs plan 48.87s
- **PASS** `target_duration`: 48.9s vs requested 46s (+2.9s)
- **PASS** `loudness`: integrated -14.0 LUFS (target -14), LRA 3.2 LU
- **PASS** `true_peak`: true peak -2.0 dBTP (ceiling -1.0)
- **PASS** `speech_over_music`: speech sits 6.2 dB above music while talking (trailer balance wants 6 to 14 dB)
- **PASS** `music_ending`: music is 42 dB down by the last frame (ends or fades rather than being cut off)
- **PASS** `music_presence`: music holds within 12 dB of its usual level throughout, and carries the moments without speech
- **PASS** `audio_provenance`: all 28 music/effect files are recordings from a licensed source
- **PASS** `dead_air`: no unplanned silence >= 1s
- **PASS** `black_frames`: no unplanned black frames
- **PASS** `frozen_picture`: no frozen stretches
- **PASS** `cut_cleanliness`: all cuts land in quiet audio
- **PASS** `caption_safe_zone`: caption band 0.72-0.76 of height; safe 0.14-0.78
- **PASS** `caption_pace`: 26 pages, readable pace
- **PASS** `speech_intelligible`: re-transcription of the final mix matches the edit: WER 1.0% (105 words)
- **PASS** `caption_sync`: caption timing vs spoken audio: median offset +0 ms, 90% within 89 ms
- **PASS** `licensing`: 17 third-party/generated assets in use, all with an allowed licence on record; 0 require on-post credit (see deliverables/credits.txt)
- **PASS** `facts`: 6 verified claims; every data graphic is backed
- **PASS** `broll_integrity`: every b-roll clip is one continuous shot with picture throughout
- **WARN** `upscale`: a-roll is enlarged 1.7x to fill 1080x1046 (source 960x720); expect softness. Record at higher resolution, use fit framing, or show the speaker in a card (framing.rect)
- **PASS** `visual_pacing`: longest stretch with no visual change: 4.4s at 00:44.47

Sheets to review:
- qa/trailer4/sheet_01.jpg
- qa/trailer4/sheet_02.jpg
- qa/trailer4/layers.jpg
- qa/trailer4/cuts.jpg