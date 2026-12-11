"""Synthesize prepared Urdu text with Microsoft neural voices (edge-tts).

Each paragraph is spoken separately and joined with natural-length pauses.
Usage: synth_edge.py <in.txt> <out.mp3> [--voice ur-PK-AsadNeural] [--rate -6%] [--pitch -2Hz] [--max-words N]
"""
import argparse
import asyncio
import subprocess
import sys
import tempfile
from pathlib import Path

import edge_tts
import imageio_ffmpeg

sys.path.insert(0, str(Path(__file__).parent))
from urdu_prep import units  # noqa: E402

FFMPEG = imageio_ffmpeg.get_ffmpeg_exe()
PAUSE_AFTER = {"title": 1.6, "heading": 1.1, "para": 0.75}


def silence(path, secs):
    subprocess.run([FFMPEG, "-y", "-loglevel", "error", "-f", "lavfi", "-i",
                    "anullsrc=r=24000:cl=mono", "-t", str(secs), "-q:a", "4", str(path)], check=True)


async def speak(text, path, voice, rate, pitch):
    for attempt in range(8):
        try:
            await edge_tts.Communicate(text, voice, rate=rate, pitch=pitch).save(str(path))
            return
        except Exception as e:  # network hiccups
            if attempt == 7:
                raise
            print("retry:", e, file=sys.stderr)
            await asyncio.sleep(min(60, 5 * 2 ** attempt))


async def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("inp"); ap.add_argument("out")
    ap.add_argument("--voice", default="ur-PK-AsadNeural")
    ap.add_argument("--rate", default="-6%")
    ap.add_argument("--pitch", default="-2Hz")
    ap.add_argument("--max-words", type=int, default=0)
    a = ap.parse_args()

    items, words = [], 0
    for kind, text in units(Path(a.inp).read_text(encoding="utf-8")):
        items.append((kind, text))
        words += len(text.split())
        if a.max_words and words >= a.max_words:
            break

    with tempfile.TemporaryDirectory() as td:
        td = Path(td)
        pauses = {k: td / f"sil_{k}.mp3" for k in PAUSE_AFTER}
        for k, s in PAUSE_AFTER.items():
            silence(pauses[k], s)
        parts = []
        for i, (kind, text) in enumerate(items):
            p = td / f"{i:04d}.mp3"
            await speak(text, p, a.voice, a.rate, a.pitch)
            parts += [p, pauses[kind]]
        lst = td / "list.txt"
        lst.write_text("".join(f"file '{p}'\n" for p in parts))
        Path(a.out).parent.mkdir(parents=True, exist_ok=True)
        subprocess.run([FFMPEG, "-y", "-loglevel", "error", "-f", "concat", "-safe", "0", "-i", str(lst),
                        "-ar", "24000", "-ac", "1", "-b:a", "64k", str(a.out)], check=True)
    print(f"{a.out}: {len(items)} parts, {words} words")


asyncio.run(main())
