#!/bin/bash
# "Where to first?" explainer (9:16, ~62s): mode chooser -> Solo -> Groups ->
# Crawls -> Passports -> end card. AI narration (OpenAI TTS, fable) + captions,
# page-flip sfx on every section cut, no music.
# WIDE cut (16:9, YouTube/website): phone footage left over a blurred fill, captions right.
# Output: /app/frontend/public/promo/forkfate-where-to-first-wide.mp4 (1920x1080)
set -e
R=/app/scripts/modes_rec
V=/app/scripts/modes_vo
W=/tmp/modes_work_wide
SERIF=/usr/share/fonts/truetype/dejavu/DejaVuSerif-Bold.ttf
SANS=/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf
mkdir -p $W /app/frontend/public/promo

cap() { # cap "TEXT" start end y size color font
  echo "drawtext=fontfile=${7:-$SERIF}:text='$1':fontcolor=${6:-white}:fontsize=${5:-60}:shadowcolor=black@0.8:shadowx=3:shadowy=3:x=920:y=$4:alpha='min(1,(t-$2)*4)':enable='between(t,$2,$3)'"
}
seg() { # seg name src_start src_len speed out_len "filters"
  ffmpeg -y -v error -ss $2 -t $3 -i "$(ls $R/$1/*.webm)" -filter_complex "[0:v]setpts=PTS/$4,fps=30,tpad=stop_mode=clone:stop_duration=3,trim=0:$5,setsar=1,split[a][b];\
[a]scale=1920:-2,crop=1920:1080,boxblur=28:2,eq=brightness=-0.32:saturation=0.8[bg];\
[b]scale=-2:980:flags=lanczos,pad=iw+12:ih+12:6:6:color=0x2A2A2A[ph];\
[bg][ph]overlay=230:44,drawbox=x=880:y=0:w=1040:h=1080:color=black@0.62:t=fill,$6,setsar=1[v]" -map "[v]" \
    -c:v libx264 -preset veryfast -crf 19 -pix_fmt yuv420p -an $W/$1.mp4
}

seg 0_chooser 3.0 9.6 1 9.0 "$(cap 'Where to first?' 0.3 9.0 380 104 0xE8232B),$(cap '4 ways to let fate deal' 1.2 9.0 530 46)"
seg 1_solo 3.4 18.6 1.5 12.0 "$(cap 'Solo Fates' 0.2 12.0 380 104 0xE01E26),$(cap 'Just you · 4 quick steps' 0.8 6.2 530 46),$(cap 'One card · one restaurant · go eat' 6.4 12.0 530 46)"
seg 2_group 4.0 11.6 1 11.6 "$(cap 'Groups' 0.2 11.6 380 104 0xF0A24E),$(cap 'Friends who cannot decide' 0.8 5.6 530 46),$(cap '3 spots dealt · crown a winner' 5.8 11.6 530 46)"
seg 3_crawls 4.0 11.6 1 11.6 "$(cap 'Crawls' 0.2 11.6 380 104 0x22E0E0),$(cap 'A whole night out · stop by stop' 0.8 5.6 530 46),$(cap 'Walkable route + live map' 5.8 11.6 530 46)"
seg 4_passports 4.0 11.6 1 12.2 "$(cap 'Passports' 0.2 12.2 380 104 0x5EE0A8),$(cap 'A quest over the coming weeks' 0.8 5.8 530 46),$(cap 'Stamp each stop · claim the trophy' 6.0 12.2 530 46)"

# End card 6s
RED=0xE8232B
ffmpeg -y -v error -f lavfi -i "color=c=0x0E0E0E:s=1920x1080:d=6:r=30" -i /app/frontend/public/logo-crest.png -filter_complex "\
[1:v]scale=300:-1[logo];[0:v][logo]overlay=(W-w)/2:90[v0];[v0]\
drawtext=fontfile=$SANS:text='Switch tables anytime with the tabs up top':fontcolor=white:fontsize=40:x=(w-text_w)/2:y=480:enable='gte(t,0.2)',\
drawtext=fontfile=$SERIF:text='Fork·Fate':fontcolor=$RED:fontsize=96:x=(w-text_w)/2:y=580:enable='gte(t,1.6)',\
drawtext=fontfile=$SERIF:text='Let fate decide':fontcolor=$RED:fontsize=80:x=(w-text_w)/2:y=720+10*sin(2*PI*t/2.4):enable='gte(t,2.6)',\
drawtext=fontfile=$SANS:text='fork-fate.com':fontcolor=$RED:fontsize=56:x=(w-text_w)/2:y=860:enable='gte(t,3.2)',setsar=1[v]" \
 -map "[v]" -c:v libx264 -preset veryfast -crf 19 -pix_fmt yuv420p -t 6 $W/5_end.mp4

for s in 0_chooser 1_solo 2_group 3_crawls 4_passports 5_end; do echo "file '$W/$s.mp4'"; done > $W/list.txt
ffmpeg -y -v error -f concat -safe 0 -i $W/list.txt -c copy $W/concat.mp4

# AUDIO: narration starts 0.5s into each section; page flip on each cut.
d() { ffprobe -v quiet -show_entries format=duration -of csv=p=0 "$1"; }
MS() { python3 -c "print(int(($1)*1000))"; }
T0=0; T1=$(d $W/0_chooser.mp4); T2=$(python3 -c "print($T1+$(d $W/1_solo.mp4))")
T3=$(python3 -c "print($T2+$(d $W/2_group.mp4))"); T4=$(python3 -c "print($T3+$(d $W/3_crawls.mp4))")
T5=$(python3 -c "print($T4+$(d $W/4_passports.mp4))")
V0=$(MS "$T0+0.6"); V1=$(MS "$T1+0.6"); V2=$(MS "$T2+0.6"); V3=$(MS "$T3+0.6"); V4=$(MS "$T4+0.6"); V5=$(MS "$T5+0.5")
F1=$(MS $T1); F2=$(MS $T2); F3=$(MS $T3); F4=$(MS $T4); F5=$(MS $T5)
DUR=$(d $W/concat.mp4)
echo "DUR=$DUR cuts: $T1 $T2 $T3 $T4 $T5"

ffmpeg -y -v error -i $W/concat.mp4 \
 -i $V/0_intro.mp3 -i $V/1_solo.mp3 -i $V/2_group.mp3 -i $V/3_crawls.mp3 -i $V/4_passports.mp3 -i $V/5_outro.mp3 \
 -i /app/frontend/public/turn-page.mp3 -f lavfi -t $DUR -i anullsrc=channel_layout=stereo:sample_rate=44100 \
 -filter_complex "\
[1:a]adelay=$V0|$V0,volume=1.6[n0];[2:a]adelay=$V1|$V1,volume=1.6[n1];[3:a]adelay=$V2|$V2,volume=1.6[n2];\
[4:a]adelay=$V3|$V3,volume=1.6[n3];[5:a]adelay=$V4|$V4,volume=1.6[n4];[6:a]adelay=$V5|$V5,volume=1.6[n5];\
[7:a]volume=6dB,asplit=5[p1][p2][p3][p4][p5];\
[p1]adelay=$F1|$F1[q1];[p2]adelay=$F2|$F2[q2];[p3]adelay=$F3|$F3[q3];[p4]adelay=$F4|$F4[q4];[p5]adelay=$F5|$F5[q5];\
[8:a][n0][n1][n2][n3][n4][n5][q1][q2][q3][q4][q5]amix=inputs=12:duration=first:dropout_transition=0:normalize=0,alimiter=limit=0.95[a]" \
 -map 0:v -map "[a]" -c:v copy -c:a aac -b:a 160k -ar 44100 -movflags +faststart /app/frontend/public/promo/forkfate-where-to-first-wide.mp4
echo "FINAL:"; ffprobe -v quiet -show_entries format=duration,size -of csv=p=0 /app/frontend/public/promo/forkfate-where-to-first-wide.mp4
