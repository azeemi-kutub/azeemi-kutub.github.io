#!/usr/bin/env bash
# Synthesize every section of a book with edge-tts (Asad). Resumable: skips existing MP3s.
# Usage: tools/run_book.sh <book-dir> [parallel=4]
set -u
BOOK="$1"; JOBS="${2:-4}"
ROOT="$(cd "$(dirname "$0")/.." && pwd)"
PY="$ROOT/tools/.venv/bin/python"
mkdir -p "$BOOK/audio"
ls "$BOOK"/text/[0-9]*.txt | xargs -P "$JOBS" -I{} bash -c '
  f="{}"; n=$(basename "$f" .txt); out="'"$BOOK"'/audio/$n.mp3"
  [ -s "$out" ] && exit 0
  "'"$PY"'" "'"$ROOT"'/tools/synth_edge.py" "$f" "$out.tmp.mp3" --voice ur-PK-AsadNeural \
    && mv "$out.tmp.mp3" "$out" || echo "FAILED $n" >&2'
echo "done: $(ls "$BOOK"/audio/*.mp3 2>/dev/null | grep -vc tmp) / $(ls "$BOOK"/text/[0-9]*.txt | wc -l)"
