#!/bin/bash
# Final delivery, only after the user approves the edit in Edits. Waits for the Edits export to finish writing,
# brings it to -14 LUFS and re-encodes to H.264 that plays on iOS, Android and TVs (Edits writes HEVC yuvj420p).
# usage: bash finalize.sh <edits_export.mp4> <FINAL.mp4>
set -e
IN="$1"; OUT="$2"; prev=-1
while true; do
  s=$(stat -f %z "$IN" 2>/dev/null || echo 0)
  if [ "$s" -gt 0 ] && [ "$s" = "$prev" ] && ffprobe -v error -show_entries format=duration -of csv=p=0 "$IN" >/dev/null 2>&1; then break; fi
  prev=$s; sleep 60
done
J=$(ffmpeg -hide_banner -i "$IN" -vn -af loudnorm=I=-14:TP=-1.5:LRA=11:print_format=json -f null - 2>&1 | sed -n '/^{/,/^}/p')
g(){ echo "$J" | python3 -c "import sys,json;print(json.load(sys.stdin)['$1'])"; }
AF="loudnorm=I=-14:TP=-1.5:LRA=11:measured_I=$(g input_i):measured_TP=$(g input_tp):measured_LRA=$(g input_lra):measured_thresh=$(g input_thresh):offset=$(g target_offset):linear=true"
# Talk clips whose sound outlasts the picture leave 1-2 black frames at a section join: drop them, fps=30 repeats the
# frame before. Only flashes under 0.2 s are touched.
SEL=$(ffmpeg -hide_banner -nostats -hwaccel videotoolbox -i "$IN" -an -vf "scale=320:-2,blackdetect=d=0.02:pix_th=0.12" -f null - 2>&1 | python3 -c "
import re,sys
f=[n for a,b in re.findall(r'black_start:([\d.]+) black_end:([\d.]+)',sys.stdin.read()) if float(b)-float(a)<.2 for n in range(round(float(a)*30),round(float(b)*30))]
print('select=\'not('+'+'.join(f'eq(n\\\\,{n})' for n in f)+')\',' if f else '')")
echo "black frames dropped: ${SEL:-none}"
nice -n 5 ffmpeg -v error -y -i "$IN" -vf "${SEL}scale=in_range=full:out_range=tv,fps=30,format=yuv420p" -c:v libx264 -profile:v high -level:v 4.2 \
  -preset medium -crf 16 -maxrate 16M -bufsize 32M -colorspace bt709 -color_primaries bt709 -color_trc bt709 -color_range tv \
  -af "$AF" -ar 48000 -c:a aac -b:a 192k -movflags +faststart "$OUT"
I=$(ffmpeg -hide_banner -i "$OUT" -vn -af ebur128 -f null - 2>&1 | grep -A1 "Integrated loudness" | grep -o "I: *-*[0-9.]*" | tail -1)
echo "final done $(ffprobe -v error -show_entries format=duration,size -of csv=p=0 "$OUT") $I"
