# Test inputs

Only small, self-made files are kept in the repository. Recreate the rest:

- `footage/sync_pattern.mp4` (included): one white frame and a 1 kHz beep every second. Regenerate with
  `ffmpeg -f lavfi -i "color=c=0x101418:s=1280x720:r=30:d=20,drawbox=x=0:y=0:w=iw:h=ih:color=white:t=fill:enable='lt(mod(t\,1)\,0.0333)'" -f lavfi -i "aevalsrc='0.8*sin(2*PI*1000*t)*lt(mod(t\,1)\,0.0333)':s=48000:d=20" -c:v libx264 -crf 16 -pix_fmt yuv420p -c:a aac sync_pattern.mp4`
- `footage/hindi_tts.mp4` (not included): any short Hindi speech clip. On macOS: `say -v Lekha -o hi.aiff "…"` then mux over a colour background.
- `footage/crippen_sts1.mp4`, `footage/nasa_black_hole.mp4` (not included; NASA, public domain): download from images.nasa.gov / svs.gsfc.nasa.gov. The matching `.srt` files here are NASA's own subtitles, used to measure transcription accuracy.
