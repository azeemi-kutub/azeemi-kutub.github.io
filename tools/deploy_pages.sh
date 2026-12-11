#!/usr/bin/env bash
# Build the app for GitHub Pages and publish it to the gh-pages branch of this repo.
# The site has no audio: chapter MP3s are on archive.org (VITE_AUDIO_BASE in app/.env.pages).
set -euo pipefail
cd "$(dirname "$0")/../app"
npm run build:pages
touch dist/.nojekyll
url=$(git -C .. remote get-url origin)
# commit as this project's identity (credits the right GitHub account), not the global one
name=$(git -C .. config user.name); email=$(git -C .. config user.email)
tmp=$(mktemp -d)
cp -a dist/. "$tmp"
cd "$tmp"
git init -q -b gh-pages
git add -A
git -c user.name="$name" -c user.email="$email" -c commit.gpgsign=false commit -q -m "Publish site"
git -c credential.helper= -c credential.helper='!gh auth git-credential' push -q -f "$url" gh-pages
cd / && rm -rf "$tmp"
echo "published to gh-pages"
