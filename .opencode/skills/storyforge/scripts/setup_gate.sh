#!/usr/bin/env bash
# storyforge setup_gate.sh - env validator. Run once at session start.

set +e
PASS=0; FAIL=0; WARN=0
PY=python
command -v python >/dev/null 2>&1 || PY=python3

check() {
  local label="$1"; shift
  if "$@" >/dev/null 2>&1; then
    printf "  [OK] %s\n" "$label"; PASS=$((PASS+1))
  else
    printf "  [FAIL] %s\n" "$label"; FAIL=$((FAIL+1))
  fi
}

soft_check() {
  local label="$1"; shift
  if "$@" >/dev/null 2>&1; then
    printf "  [OK] %s\n" "$label"; PASS=$((PASS+1))
  else
    printf "  [WARN] %s  (optional)\n" "$label"; WARN=$((WARN+1))
  fi
}

printf "\nstoryforge setup gate\n\n"

echo "Tools:"
check "python"        command -v "$PY"
check "ffmpeg"        command -v ffmpeg
check "ffprobe"       command -v ffprobe

echo ""
echo "Python packages:"
check "numpy"         "$PY" -c "import numpy"
check "scipy"         "$PY" -c "import scipy.signal"
check "pillow"        "$PY" -c "from PIL import Image, ImageFilter"
check "soundfile"     "$PY" -c "import soundfile"
if "$PY" -c "import skia" >/dev/null 2>&1; then printf "  [OK] skia-python\n"; PASS=$((PASS+1)); else printf "  [FAIL] skia-python\n"; "$PY" -c "import skia" || true; FAIL=$((FAIL+1)); fi
soft_check "faster-whisper (optional per-word lip sync)"  "$PY" -c "import faster_whisper"

echo ""
echo "Fonts:"
for fname in CaveatBrush-Regular.ttf Kalam-Bold.ttf PermanentMarker-Regular.ttf; do
  found=""
  for root in "$HOME/vid/fonts" "$HOME/.local/share/fonts" "/usr/share/fonts/truetype/freefont" "/usr/share/fonts/truetype/liberation"; do
    if [[ -f "$root/$fname" ]]; then found="$root/$fname"; break; fi
  done
  if [[ -n "$found" ]]; then
    printf "  [OK] %s  (%s)\n" "$fname" "$found"; PASS=$((PASS+1))
  else
    if [[ -f "/usr/share/fonts/truetype/liberation/LiberationSerif-Bold.ttf" ]]; then
      printf "  [WARN] %s not found, Liberation fallback available\n" "$fname"
      WARN=$((WARN+1))
    else
      printf "  [FAIL] %s not found and no Liberation fallback\n" "$fname"
      FAIL=$((FAIL+1))
    fi
  fi
done

echo ""
echo "ffmpeg capabilities:"
if ffmpeg -hide_banner -filters 2>/dev/null | grep -q loudnorm; then
  printf "  [OK] loudnorm filter\n"; PASS=$((PASS+1))
else
  printf "  [FAIL] loudnorm filter missing\n"; FAIL=$((FAIL+1))
fi
if ffmpeg -hide_banner -filters 2>/dev/null | grep -q sidechaincompress; then
  printf "  [OK] sidechaincompress filter\n"; PASS=$((PASS+1))
else
  printf "  [FAIL] sidechaincompress filter missing\n"; FAIL=$((FAIL+1))
fi
if ffmpeg -hide_banner -encoders 2>/dev/null | grep -q libx264; then
  printf "  [OK] libx264 encoder\n"; PASS=$((PASS+1))
else
  printf "  [FAIL] libx264 encoder missing\n"; FAIL=$((FAIL+1))
fi

echo ""
printf "Results: %d passed, %d soft, %d failed\n" "$PASS" "$WARN" "$FAIL"

if [[ "$FAIL" -gt 0 ]]; then
  echo ""
  echo "Missing required deps. Debian/Ubuntu:"
  echo "  sudo apt install -y python3 python3-pip ffmpeg fonts-freefont-ttf fonts-liberation"
  echo "  pip3 install --break-system-packages --upgrade skia-python numpy scipy pillow soundfile"
  exit 1
fi

echo ""
echo "Setup gate passed. Ready to render."
exit 0
