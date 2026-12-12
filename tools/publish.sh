#!/usr/bin/env bash
# Put every finished book online: audio first, then the site that lists it.
# Safe to run any time; only new or changed chapters are uploaded.
set -euo pipefail
cd "$(dirname "$0")/.."
exec 9> audiobooks/.publish.lock
flock 9
echo "== $(date '+%F %T') publish"
python3 tools/build_app_data.py
python3 tools/publish_audio.py
tools/deploy_pages.sh
if ! git diff --quiet -- app/src/audio-repos.json; then
  git -c commit.gpgsign=false commit -q -m "Add newly published books" -- app/src/audio-repos.json
  git -c credential.helper= -c credential.helper='!gh auth git-credential' push -q origin main
fi
echo "== $(date '+%F %T') done"
