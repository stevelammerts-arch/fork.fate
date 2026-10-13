#!/bin/bash
# Assemble Fork-Fate promo v5 (9:16, ~80s): Sora intro + NEW app footage + Sora
# outro + end card. Changes vs v4:
#  * ALL sponsor content consolidated into ONE chapter (scratch-off -> points/
#    coupon -> become-a-sponsor) right before the outro — it was split in two.
#  * NO music beds: silence between intro and outro, page-flip sfx on every
#    section cut (user pick after a YouTube copyright flag on the old track).
#  * Outro plate fix: corrected still (plate flush on table) replaces the back
#    half of the Sora outro via crossfade + slow push-in.
# Output: /app/frontend/public/promo/forkfate-promo.mp4 (1080x1920)
set -e
R=/app/scripts/promo_rec
W=/tmp/promo_work
SERIF=/usr/share/fonts/truetype/dejavu/DejaVuSerif-Bold.ttf
SANS=/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf
mkdir -p $W /app/frontend/public/promo

enc="-c:v libx264 -preset veryfast -crf 20 -pix_fmt yuv420p -c:a aac -ar 44100 -shortest"
sil="-f lavfi -i anullsrc=channel_layout=stereo:sample_rate=44100"

txt() { # txt "TEXT" start end [y] [size]
  echo "drawtext=fontfile=$SERIF:text='$1':fontcolor=0xE8232B:fontsize=${5:-66}:box=1:boxcolor=black@0.65:boxborderw=24:x=(w-text_w)/2:y=${4:-300}+16*sin(2*PI*t/2.4):enable='between(t,$2,$3)'"
}

# 1) Sora intro (has audio) 8s: hook lines
ffmpeg -y -v error -i /app/scripts/promo_intro.mp4 -vf "scale=1080:1920:flags=lanczos,fps=30,\
$(txt "Torn on where to eat?" 0.8 4.2),\
$(txt "Let fate pick your table." 4.6 7.8)" \
 -c:v libx264 -preset veryfast -crf 20 -pix_fmt yuv420p -c:a aac -ar 44100 $W/s0.mp4

# Pre-pass: normalize each webm (done separately by prep step; see pre())
pre() { ffmpeg -y -v error -i "$1" -vf "scale=1080:1920:flags=lanczos,fps=30,setpts=1.15*PTS" -c:v libx264 -preset veryfast -crf 18 -pix_fmt yuv420p -g 15 -an "$2"; }
pre "$(ls $R/1_parchment/*.webm)" $W/pre1.mp4
pre "$(ls $R/2_deal/*.webm)" $W/pre2.mp4
pre "$(ls $R/3_points/*.webm)" $W/pre3.mp4
pre "$(ls $R/4_dragon/*.webm)" $W/pre4.mp4
pre "$(ls $R/6_tiki/*.webm)" $W/pre6.mp4
pre "$(ls $R/7_fairy/*.webm)" $W/pre7.mp4
pre "$(ls $R/9_sponsor/*.webm)" $W/pre9.mp4

# 2) Parchment -> realm chooser
ffmpeg -y -v error -ss 6.2 -t 9.2 -i $W/pre1.mp4 $sil -vf "\
$(txt "Your field guide awaits..." 0.2 1.7 300 64),\
$(txt "Choose your realm" 3.2 6.2),\
$(txt "11 immersive worlds" 6.5 9.1),\
$(txt "each with its own vibe" 6.5 9.1 415 52)" $enc $W/s1.mp4

# 2b) Quick clean realm flashes
ffmpeg -y -v error -ss 4.5 -t 1.4 -i $W/pre6.mp4 $sil -vf "$(txt "11 immersive worlds" 0 1.4),$(txt "each with its own vibe" 0 1.4 415 52)" $enc $W/s1b.mp4
ffmpeg -y -v error -ss 4.5 -t 1.4 -i $W/pre7.mp4 $sil -vf "$(txt "11 immersive worlds" 0 1.4),$(txt "each with its own vibe" 0 1.4 415 52)" $enc $W/s1c.mp4

# 3) TUTORIAL: guided walkthrough -> shuffle -> reveal. Ends on the reveal —
#    the sponsor scratch-off moment moves to the sponsor chapter (s2b).
ffmpeg -y -v error -ss 4.6 -t 25.2 -i $W/pre2.mp4 $sil -vf "\
$(txt "Step 1 · What calls to you?" 0.2 2.4 300 60),\
$(txt "Step 2 · Where are you?" 3.6 7.4 300 60),\
$(txt "Step 3 · Pick the vibe — or let fate" 9.8 12.0 300 54),\
$(txt "Step 4 · Seal the ritual" 12.4 15.2 300 60),\
$(txt "Fate shuffles real local spots" 16.6 20.0 300 62),\
$(txt "Your table is written" 22.2 25.0)" $enc $W/s2.mp4

# 4) Realm beauty shot: dragon rares
ffmpeg -y -v error -ss 3.5 -t 4.8 -i $W/pre4.mp4 $sil -vf "\
$(txt "Rare heists, fates, and events" 0.5 4.6 300 64),\
$(txt "can be witnessed" 0.5 4.6 415 64),\
$(txt "and accrue redeemable points" 0.5 4.6 545 52),\
$(txt "every daily visit" 0.5 4.6 645 52)" $enc $W/s4.mp4

# ---- SPONSOR CHAPTER (everything sponsor-related in ONE place) ----
# 5a) The reveal's sponsor scratch-off with flashing arrow
ffmpeg -y -v error -ss 29.8 -t 3.2 -i $W/pre2.mp4 $sil -i /app/scripts/promo_arrow.png -filter_complex "\
[0:v]$(txt "Sponsor deals ride along" 0.2 3.0 1560 56)[t];\
[t][2:v]overlay=x=513:y=860:enable='between(t,0.2,3.0)*lt(mod(t,0.7),0.45)'[v]" \
 -map "[v]" -map 1:a -shortest -c:v libx264 -preset veryfast -crf 20 -pix_fmt yuv420p -c:a aac -ar 44100 $W/s2b.mp4

# 5b) Fate Points -> cashier coupon
ffmpeg -y -v error -ss 5.9 -t 8.4 -i $W/pre3.mp4 $sil -vf "\
$(txt "Earn points to redeem later" 0.2 3.4 1560 56),\
$(txt "at participating sponsors" 6.4 8.2 1560 56)" $enc $W/s3.mp4

# 5c) Become-a-sponsor pitch: header link -> tier dialog
ffmpeg -y -v error -ss 3.2 -t 6.8 -i $W/pre9.mp4 $sil -vf "\
$(txt "Own a local spot or franchise?" 0.4 3.0 1560 54),\
$(txt "Sponsor the app in two taps" 3.4 6.6 1560 56)" $enc $W/s5b.mp4

# 6) Sora outro + plate fix: live footage until the reaper fades, quick dip to
#    black (kills ghost overlap of hands/table edges from a crossfade), then a
#    corrected still (plate flush + parallel with the table) with a slow push-in.
ffmpeg -y -v error -i /app/scripts/promo_outro.mp4 -loop 1 -framerate 30 -t 4.77 -i /app/scripts/outro_fixed.png -filter_complex "\
[0:v]scale=1080:1920:flags=lanczos,fps=30,trim=0:4.75,setpts=PTS-STARTPTS,fade=t=out:st=4.3:d=0.45,format=yuv420p[va];\
[1:v]zoompan=z='1+0.00045*on':x='(iw-iw/zoom)/2':y='(ih-ih/zoom)/2':d=1:s=1080x1920:fps=30,fade=t=in:st=0:d=0.45,format=yuv420p,setsar=1[vb];\
[va][vb]concat=n=2:v=1:a=0[v]" \
 -map "[v]" -map 0:a -t 9.5 -c:v libx264 -preset veryfast -crf 20 -pix_fmt yuv420p -c:a aac -ar 44100 $W/s6b.mp4

# 7) End card 7s
RED=0xE8232B
ffmpeg -y -v error -f lavfi -i "color=c=0x0E0E0E:s=1080x1920:d=7:r=30" -i /app/frontend/public/logo-crest.png -stream_loop 1 -i /app/scripts/intro_amb.m4a \
 -filter_complex "[1:v]scale=360:-1[logo];[0:v][logo]overlay=(W-w)/2:780[v0];[v0]\
drawtext=fontfile=$SERIF:text='Fork·Fate':fontcolor=$RED:fontsize=88:x=(w-text_w)/2:y=1200:enable='gte(t,0.4)',\
drawtext=fontfile=$SERIF:text='Let fate decide':fontcolor=$RED:fontsize=100:x=(w-text_w)/2:y=1330+12*sin(2*PI*t/2.4):enable='gte(t,1.4)',\
drawtext=fontfile=$SANS:text='fork-fate.com':fontcolor=$RED:fontsize=72:x=(w-text_w)/2:y=1500:enable='gte(t,2.4)',\
drawtext=fontfile=$SANS:text='Local + franchise sponsors welcome':fontcolor=$RED:fontsize=44:x=(w-text_w)/2:y=1640:enable='gte(t,3.4)',\
drawtext=fontfile=$SANS:text='© 2026 Fork·Fate · All rights reserved':fontcolor=$RED:fontsize=38:x=(w-text_w)/2:y=1760:enable='gte(t,4.4)'[v];\
[2:a]volume=0.5,afade=t=out:st=4.4:d=2.5,atrim=0:7[aa]" \
 -map "[v]" -map "[aa]" -c:v libx264 -preset veryfast -crf 20 -pix_fmt yuv420p -c:a aac -ar 44100 -t 7 $W/s6.mp4

# Concat: intro -> parchment/realms -> TUTORIAL -> rares -> SPONSOR CHAPTER -> outro -> end
for i in 0 1 1b 2 4 2b 3 5b 6b 6; do echo "file '$W/s$i.mp4'"; done > $W/list.txt
ffmpeg -y -v error -f concat -safe 0 -i $W/list.txt -c copy $W/concat.mp4

# ---- AUDIO: no music beds. Silence between intro and outro, with a page-flip
# sfx (turn-page.mp3) on every section cut. Sora intro/outro + end card keep
# their own audio.
d() { ffprobe -v quiet -show_entries format=duration -of csv=p=0 "$1"; }
DUR=$(d $W/concat.mp4)
A0=$(d $W/s0.mp4); A1=$(d $W/s1.mp4); A1B=$(d $W/s1b.mp4); A2=$(d $W/s2.mp4)
A4=$(d $W/s4.mp4); A2B=$(d $W/s2b.mp4); A3=$(d $W/s3.mp4); A5B=$(d $W/s5b.mp4)
MS() { python3 -c "print(int(($1)*1000))"; }
F1=$(MS "$A0");                       F2=$(MS "$A0+$A1")
F3=$(MS "$A0+$A1+$A1B");              F4=$(MS "$A0+$A1+$A1B+$A2")
F5=$(MS "$A0+$A1+$A1B+$A2+$A4");      F6=$(MS "$A0+$A1+$A1B+$A2+$A4+$A2B")
F7=$(MS "$A0+$A1+$A1B+$A2+$A4+$A2B+$A3")
F8=$(MS "$A0+$A1+$A1B+$A2+$A4+$A2B+$A3+$A5B")
echo "DUR=$DUR flips at ms: $F1 $F2 $F3 $F4 $F5 $F6 $F7 $F8"

ffmpeg -y -v error -i $W/concat.mp4 -i /app/frontend/public/turn-page.mp3 \
 -filter_complex "\
[1:a]volume=8dB,asplit=8[p1][p2][p3][p4][p5][p6][p7][p8];\
[p1]adelay=$F1|$F1[q1];[p2]adelay=$F2|$F2[q2];[p3]adelay=$F3|$F3[q3];[p4]adelay=$F4|$F4[q4];\
[p5]adelay=$F5|$F5[q5];[p6]adelay=$F6|$F6[q6];[p7]adelay=$F7|$F7[q7];[p8]adelay=$F8|$F8[q8];\
[0:a][q1][q2][q3][q4][q5][q6][q7][q8]amix=inputs=9:duration=first:dropout_transition=0:normalize=0[a]" \
 -map 0:v -map "[a]" -c:v copy -c:a aac -b:a 128k /app/frontend/public/promo/forkfate-promo.mp4
echo "FINAL:"; ffprobe -v quiet -show_entries format=duration,size -of csv=p=0 /app/frontend/public/promo/forkfate-promo.mp4
