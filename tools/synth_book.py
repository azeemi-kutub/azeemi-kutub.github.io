"""Fast whole-book synthesis with edge-tts: many small requests in parallel.

The Urdu voice renders at only ~1.7x real time per request, so speed comes from
running many requests at once. Every paragraph of the book (long ones split at
sentence ends) goes into one queue served by --workers tasks. Each piece is saved
to <book>/parts/NNN/ as it finishes, so an interrupted run resumes where it left off.
Finished chapters are joined into <book>/audio/NNN.mp3 with natural pauses.

Arabic passages (Quran verses, duas) are detected and read by an Arabic voice.

Usage: synth_book.py <book-dir> [--workers 16] [--voice ur-PK-AsadNeural]
                     [--arabic-voice ar-SA-HamedNeural] [--only 003,013]
"""
import argparse
import asyncio
import json
import re
import shutil
import subprocess
import sys
import time
from pathlib import Path

import edge_tts
import imageio_ffmpeg

sys.path.insert(0, str(Path(__file__).parent))
from urdu_prep import plan_signature, sentences, units_mixed  # noqa: E402

FFMPEG = imageio_ffmpeg.get_ffmpeg_exe()
PAUSE_AFTER = {"title": 1.6, "heading": 1.1, "para": 0.75, "switch": 0.35, "cont": 0.0}
MAX_CHARS = 700  # longer requests on the Urdu voice risk the service timing out


def silence(path, secs):
    subprocess.run([FFMPEG, "-y", "-loglevel", "error", "-f", "lavfi", "-i",
                    "anullsrc=r=24000:cl=mono", "-t", str(secs), "-q:a", "4", str(path)], check=True)


def plan(book, only=None):
    """[(section, [(part_path, text, pause_kind, lang)])] for every section still lacking audio.
    A paragraph mixing Urdu and Arabic becomes consecutive pieces, one per language run."""
    out = []
    for txt in sorted((book / "text").glob("[0-9]*.txt")):
        n = txt.stem
        if only is not None:
            if n not in only:
                continue
        elif (book / "audio" / f"{n}.mp3").exists():
            continue
        parts, i = [], 0
        for kind, segs in units_mixed(txt.read_text(encoding="utf-8")):
            for si, (lang, text) in enumerate(segs):
                pieces = sentences(text, MAX_CHARS) if len(text) > MAX_CHARS else [text]
                for j, piece in enumerate(pieces):
                    last_piece = j == len(pieces) - 1
                    last_seg = si == len(segs) - 1
                    pause = kind if (last_piece and last_seg) else ("switch" if last_piece else "cont")
                    parts.append((book / "parts" / n / f"{i:04d}.mp3", piece, pause, lang))
                    i += 1
        out.append((n, parts))
    return out


async def speak(text, path, voice, rate, pitch):
    tmp = path.with_suffix(".tmp")
    for attempt in range(10):
        try:
            c = edge_tts.Communicate(text, voice, rate=rate, pitch=pitch, receive_timeout=180)
            await c.save(str(tmp))
            if tmp.stat().st_size == 0:
                raise RuntimeError("empty audio")
            tmp.rename(path)
            return True
        except Exception as e:  # throttling / network
            await asyncio.sleep(min(30, 2 * 2 ** attempt))
    print(f"gave up: {path}", file=sys.stderr, flush=True)
    return False


def assemble(book, n, parts, pauses):
    lst = book / "parts" / n / "list.txt"
    lst.write_text("".join(f"file '{p}'\n" + (f"file '{pauses[k]}'\n" if k != "cont" else "")
                           for p, _, k, _ in parts))
    out = book / "audio" / f"{n}.mp3"
    subprocess.run([FFMPEG, "-y", "-loglevel", "error", "-f", "concat", "-safe", "0", "-i", str(lst),
                    "-ar", "24000", "-ac", "1", "-b:a", "64k", str(out) + ".tmp.mp3"], check=True)
    Path(str(out) + ".tmp.mp3").rename(out)


async def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("book")
    ap.add_argument("--workers", type=int, default=16)
    ap.add_argument("--voice", default="ur-PK-AsadNeural")
    ap.add_argument("--rate", default="-6%")
    ap.add_argument("--pitch", default="-2Hz")
    ap.add_argument("--arabic-voice", default="ar-SA-HamedNeural")
    ap.add_argument("--arabic-rate", default="-10%")
    ap.add_argument("--only", help="comma-separated section numbers to (re)make, e.g. 003,013")
    a = ap.parse_args()
    only = set(a.only.split(",")) if a.only else None
    book = Path(a.book).resolve()
    (book / "audio").mkdir(exist_ok=True)
    pauses = {k: book / "parts" / f"sil_{k}.mp3" for k in PAUSE_AFTER if k != "cont"}
    (book / "parts").mkdir(exist_ok=True)
    for k, p in pauses.items():
        if not p.exists():
            silence(p, PAUSE_AFTER[k])

    if only:  # remaking chosen sections: start them from scratch
        for n in only:
            shutil.rmtree(book / "parts" / n, ignore_errors=True)
    sections = plan(book, only)
    voices = {"ur": (a.voice, a.rate, a.pitch), "ar": (a.arabic_voice, a.arabic_rate, "+0Hz")}
    todo = [(p, t, l) for _, parts in sections for p, t, _, l in parts if not p.exists()]
    for n, _ in sections:
        (book / "parts" / n).mkdir(exist_ok=True)
    # lines with no words (e.g. "*****" section breaks) can't be spoken: make them a pause
    for x in [x for x in todo if not re.search(r"\w", x[1])]:
        silence(x[0], 0.8)
        todo.remove(x)
    total, done, start = len(todo), 0, time.time()
    print(f"{len(sections)} sections, {total} pieces to synthesize, {a.workers} workers", flush=True)

    queue = asyncio.Queue()
    for item in todo:
        queue.put_nowait(item)

    async def worker():
        nonlocal done
        while not queue.empty():
            path, text, lang = queue.get_nowait()
            await speak(text, path, *voices[lang])
            done += 1
            if done % 25 == 0 or done == total:
                el = time.time() - start
                print(f"{done}/{total} pieces, {el / 60:.1f} min, eta {el / done * (total - done) / 60:.1f} min",
                      flush=True)

    await asyncio.gather(*(worker() for _ in range(a.workers)))

    built = 0
    sigs_path = book / "plan-sigs.json"   # which text plan each chapter's audio was made from
    sigs = json.loads(sigs_path.read_text()) if sigs_path.exists() else {}
    for n, parts in sections:
        if all(p.exists() for p, _, _, _ in parts):
            assemble(book, n, parts, pauses)
            sigs[n] = plan_signature((book / "text" / f"{n}.txt").read_text(encoding="utf-8"))
            built += 1
        else:
            print(f"section {n} incomplete: run again to finish it", flush=True)
    sigs_path.write_text(json.dumps(dict(sorted(sigs.items())), indent=0))
    print(f"done in {(time.time() - start) / 60:.1f} min: {built}/{len(sections)} sections assembled", flush=True)


asyncio.run(main())
