#!/usr/bin/env bash
# storyforge setup_gate.sh â€” env validator. Run once at session start.
#
# Checks every dependency the plugin uses. Exits non-zero on any required
# miss so the renderer never proceeds past a broken env.
#
# Usage: bash setup_gate.sh

set +e
PASS=0; FAIL=0; WARN=0
PY=python3
command -v python3 >/dev/null 2>&1 || PY=python

check() {
  local label="$1"; shift
  if "$@" >/dev/null 2>&1; then
    printf "  \033[32mâœ“\033[0m %s\n" "$label"; PASS=$((PASS+1))
  else
    printf "  \033[31mâœ—\033[0m %s\n" "$label"; FAIL=$((FAIL+1))
  fi
}

soft_check() {
  local label="$1"; shift
  if "$@" >/dev/null 2>&1; then
    printf "  \033[32mâœ“\033[0m %s\n" "$label"; PASS=$((PASS+1))
  else
    printf "  \033[33mâ€¢\033[0m %s  (optional)\n" "$label"; WARN=$((WARN+1))
  fi
}

printf "\n\033[1mstoryforge setup gate\033[0m\n\n"

echo "Tools:"
check "python3/python" command -v "$PY"
check "ffmpeg"        command -v ffmpeg
check "ffprobe"       command -v ffprobe

echo ""
echo "Python packages:"
check "numpy"         "$PY" -c "import numpy"
check "scipy"         "$PY" -c "import scipy.signal"
check "pillow"        "$PY" -c "from PIL import Image, ImageFilter"
check "soundfile"     "$PY" -c "import soundfile"
check "skia-python"   "$PY" -c "import skia"
soft_check "faster-whisper (optional per-word lip sync)"  "$PY" -c "import faster_whisper"

echo ""
echo "Fonts:"
for fname in CaveatBrush-Regular.ttf Kalam-Bold.ttf PermanentMarker-Regular.ttf; do
  found=""
  for root in "$HOME/vid/fonts" "$HOME/.local/share/fonts" "/usr/share/fonts/truetype/freefont" "/usr/share/fonts/truetype/liberation"; do
    if [[ -f "$root/$fname" ]]; then found="$root/$fname"; break; fi
  done
  if [[ -n "$found" ]]; then
    printf "  \033[32mâœ“\033[0m %s  (%s)\n" "$fname" "$found"; PASS=$((PASS+1))
  else
    # try Liberation fallback
    if [[ -f "/usr/share/fonts/truetype/liberation/LiberationSerif-Bold.ttf" ]]; then
      printf "  \033[33mâ€¢\033[0m %s not found, Liberation fallback available\n" "$fname"
      WARN=$((WARN+1))
    else
      printf "  \033[31mâœ—\033[0m %s not found and no Liberation fallback\n" "$fname"
      FAIL=$((FAIL+1))
    fi
  fi
done

echo ""
echo "ffmpeg capabilities:"
if ffmpeg -hide_banner -filters 2>/dev/null | grep -q loudnorm; then
  printf "  \033[32mâœ“\033[0m loudnorm filter\n"; PASS=$((PASS+1))
else
  printf "  \033[31mâœ—\033[0m loudnorm filter missing\n"; FAIL=$((FAIL+1))
fi
if ffmpeg -hide_banner -filters 2>/dev/null | grep -q sidechaincompress; then
  printf "  \033[32mâœ“\033[0m sidechaincompress filter\n"; PASS=$((PASS+1))
else
  printf "  \033[31mâœ—\033[0m sidechaincompress filter missing\n"; FAIL=$((FAIL+1))
fi
if ffmpeg -hide_banner -encoders 2>/dev/null | grep -q libx264; then
  printf "  \033[32mâœ“\033[0m libx264 encoder\n"; PASS=$((PASS+1))
else
  printf "  \033[31mâœ—\033[0m libx264 encoder missing\n"; FAIL=$((FAIL+1))
fi

echo ""
printf "Results: \033[32m%d passed\033[0m, \033[33m%d soft\033[0m, \033[31m%d failed\033[0m\n" \
  "$PASS" "$WARN" "$FAIL"

if [[ "$FAIL" -gt 0 ]]; then
  echo ""
  echo "Missing required deps. Debian/Ubuntu:"
  echo "  sudo apt install -y python3 python3-pip ffmpeg fonts-freefont-ttf fonts-liberation"
  echo "  pip3 install --break-system-packages --upgrade skia-python numpy scipy pillow soundfile"
  echo "Fonts (Caveat Brush / Kalam / Permanent Marker) from Google Fonts:"
  echo '  G=https://raw.githubusercontent.com/google/fonts/main'
  echo '  mkdir -p ~/vid/fonts && cd ~/vid/fonts'
  echo '  for f in ofl/caveatbrush/CaveatBrush-Regular.ttf ofl/kalam/Kalam-Bold.ttf apache/permanentmarker/PermanentMarker-Regular.ttf; do'
  echo '    curl -sSL -O $G/$f'
  echo '  done'
  exit 1
fi

echo ""
echo "Setup gate passed. Ready to render."
exit 0
