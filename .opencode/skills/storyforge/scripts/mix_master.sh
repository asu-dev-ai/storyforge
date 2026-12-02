#!/usr/bin/env bash
# storyforge mix_master.sh — duck the bed under the voice, loudnorm to -14 LUFS.
#
# Usage: mix_master.sh video.mp4 voice.wav bed.wav final.mp4
#
# Sidechain-ducks the music/SFX bed whenever the voice speaks, runs loudnorm
# at YouTube's reference level (-14 LUFS, -1.5 dBTP), encodes to a shareable
# H.264 MP4 at CRF 23.

set -euo pipefail

if [[ $# -ne 4 ]]; then
  echo "Usage: mix_master.sh <video.mp4> <voice.wav> <bed.wav> <final.mp4>" >&2
  exit 2
fi

VIDEO="$1"
VOICE="$2"
BED="$3"
OUT="$4"

for f in "$VIDEO" "$VOICE" "$BED"; do
  [[ -f "$f" ]] || { echo "ERROR: missing input: $f" >&2; exit 1; }
done

ffmpeg -loglevel error -y \
  -i "$VIDEO" -i "$VOICE" -i "$BED" \
  -filter_complex "\
    [1:a]aresample=48000,asplit=2[voice_a][voice_b]; \
    [2:a]aresample=48000,aformat=channel_layouts=mono[bed_m]; \
    [bed_m][voice_a]sidechaincompress=threshold=0.045:ratio=6:attack=18:release=320[bed_ducked]; \
    [bed_ducked][voice_b]amix=inputs=2:normalize=0,loudnorm=I=-14:TP=-1.5:LRA=7[mix]" \
  -map 0:v -map "[mix]" \
  -c:v libx264 -preset veryfast -crf 23 -pix_fmt yuv420p \
  -c:a aac -b:a 192k \
  -movflags +faststart \
  "$OUT"

echo "[storyforge] wrote $OUT"
