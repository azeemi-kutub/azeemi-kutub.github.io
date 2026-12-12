# Publishing

Everything is on GitHub Pages, in the `azeemi-kutub` organization. It is free and needs no card.

| What | Where |
|---|---|
| Site | https://azeemi-kutub.github.io/ (repository `azeemi-kutub.github.io`, branch `gh-pages`) |
| Source | the same repository, branch `main` |
| Audio | repositories `ksa-audiobooks-1`, `-2`, ...: several books each, kept under 750 MB |

## Publish

    tools/publish.sh

This uploads new or remade chapters, waits until they are online, rebuilds the site and publishes it.
`tools/run_queue.py` runs it after each finished book. The log is `audiobooks/publish.log`.

`app/src/audio-repos.json` records which repository each book's audio is in. It is written by
`tools/publish_audio.py`; a book never moves once placed.

Sign in once with `gh auth login`. Commits use the name and email in this repository's own git config.

## Limits

GitHub Pages allows 1 GB per site and about 100 GB of traffic a month.
To move the audio to another host, keep the `<repo>/<book>/<NNN>.mp3` layout and set
`VITE_AUDIO_BASE` in `app/.env.pages`.
