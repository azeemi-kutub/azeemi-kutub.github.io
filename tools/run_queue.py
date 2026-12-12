"""Run every book in tools/queue.tsv through the whole pipeline, one after another.

For each book: fetch text from iseek -> synthesize -> package -> record it in
audiobooks/NOTES.md -> next book. A finished book gets a DONE file and is skipped
on later runs, and each step resumes, so the queue can be restarted at any time.
A book that fails is noted in NOTES.md and the queue moves on.

Usage: tools/.venv/bin/python tools/run_queue.py [--workers 16] [--only <dir>]
Progress: audiobooks/queue.log; per-book detail: audiobooks/<dir>/run.log
"""
import argparse
import json
import re
import shutil
import subprocess
import sys
import time
import unicodedata
import urllib.parse
from datetime import datetime
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
TOOLS = ROOT / "tools"
BOOKS = ROOT / "audiobooks"
PY = str(TOOLS / ".venv" / "bin" / "python")
NOTES = BOOKS / "NOTES.md"
QLOG = BOOKS / "queue.log"
SITEMAP = "https://iseek.online/ur/book-sitemap.xml"


def log(msg):
    line = f"{datetime.now():%Y-%m-%d %H:%M:%S} {msg}"
    print(line, flush=True)
    with QLOG.open("a", encoding="utf-8") as f:
        f.write(line + "\n")


def key(s):
    """Compare slugs regardless of Unicode composition and diacritics."""
    s = unicodedata.normalize("NFC", s)
    return re.sub(r"[ً-ٰٟ]", "", s)


def book_urls():
    xml = subprocess.run(["curl", "-sL", "-m", "60", "-A", "Mozilla/5.0", SITEMAP],
                         capture_output=True, text=True, check=True).stdout
    urls = re.findall(r"<loc>(https://iseek\.online/ur/book/[^<]+)</loc>", xml)
    return {key(urllib.parse.unquote(u).rstrip("/").split("/")[-1]): u for u in urls}


def step(cmd, logf):
    with logf.open("a", encoding="utf-8") as f:
        f.write(f"\n$ {' '.join(cmd)}\n")
        f.flush()
        return subprocess.run(cmd, stdout=f, stderr=subprocess.STDOUT, cwd=ROOT).returncode


def online():
    """True when both the text source and the voice service answer."""
    for url in ("https://iseek.online/ur/", "https://speech.platform.bing.com/"):
        r = subprocess.run(["curl", "-s", "-o", "/dev/null", "-m", "20", "-A", "Mozilla/5.0", url])
        if r.returncode != 0:  # any HTTP answer counts; only network errors fail
            return False
    return True


def wait_online():
    waited = 0
    while not online():
        if waited == 0:
            log("offline: waiting for the internet / iseek to come back")
        time.sleep(60)
        waited += 1
    if waited:
        log(f"back online after {waited} min")


def note(text):
    if not NOTES.exists():
        NOTES.write_text("# Audiobook notes\n\nOne entry per finished book, newest last. "
                         "Written by tools/run_queue.py.\n", encoding="utf-8")
    with NOTES.open("a", encoding="utf-8") as f:
        f.write(text)


def run_book(d, title, url, workers):
    book = BOOKS / d
    book.mkdir(parents=True, exist_ok=True)
    logf = book / "run.log"
    t0 = time.time()

    if not (book / "text" / "manifest.json").exists():
        log(f"[{d}] fetching text")
        if step(["python3", "-I", str(TOOLS / "fetch_iseek.py"), url, str(book / "text"), "--skip-silsila"], logf):
            raise RuntimeError("text fetch failed")
    manifest = json.loads((book / "text" / "manifest.json").read_text(encoding="utf-8"))
    words = sum(m["words"] for m in manifest)
    log(f"[{d}] {len(manifest)} sections, {words} words: synthesizing")

    for attempt in range(4):
        step([PY, str(TOOLS / "synth_book.py"), str(book), "--workers", str(workers)], logf)
        missing = [m["file"] for m in manifest
                   if not (book / "audio" / m["file"].replace(".txt", ".mp3")).exists()]
        if not missing:
            break
        log(f"[{d}] {len(missing)} sections still missing, retry {attempt + 1}")
        time.sleep(60)
    else:
        raise RuntimeError(f"synthesis incomplete: {len(missing)} sections missing")

    log(f"[{d}] packaging")
    if step([PY, str(TOOLS / "package_book.py"), str(book), "--title", title], logf):
        raise RuntimeError("packaging failed")
    made = len(list((book / "chapters").glob("*.mp3")))
    if made != len(manifest):
        raise RuntimeError(f"only {made}/{len(manifest)} chapter files made")
    found = re.findall(r"chapters total: \d+ chapters, (\d+h\d+m), (\d+ MB)", logf.read_text(encoding="utf-8"))
    length, size = found[-1] if found else ("?", "?")

    # keep only the compact chapter files: parts/ and audio/ are large intermediates
    shutil.rmtree(book / "parts", ignore_errors=True)
    shutil.rmtree(book / "audio", ignore_errors=True)
    (book / "DONE").write_text(datetime.now().isoformat() + "\n")
    mins = (time.time() - t0) / 60
    note(f"\n## {title} ({d})\n"
         f"- Finished: {datetime.now():%Y-%m-%d %H:%M}, took {mins:.0f} min\n"
         f"- {len(manifest)} chapters, {words:,} words, {length} of audio, {size}\n"
         f"- Files: audiobooks/{d}/chapters/ (one 24 kbps MP3 per chapter), text in audiobooks/{d}/text/\n"
         f"- Source: {urllib.parse.unquote(url)}\n")
    log(f"[{d}] DONE: {length}, {mins:.0f} min")
    # put it online in the background; tools/publish.sh takes its turn if one is already running
    with (BOOKS / "publish.log").open("a") as f:
        subprocess.Popen([str(TOOLS / "publish.sh")], stdout=f, stderr=subprocess.STDOUT,
                         stdin=subprocess.DEVNULL, cwd=ROOT, start_new_session=True)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--workers", type=int, default=16)
    ap.add_argument("--only")
    a = ap.parse_args()

    queue = [l.rstrip("\n").split("\t") for l in (TOOLS / "queue.tsv").read_text(encoding="utf-8").splitlines()
             if l.strip() and not l.startswith("#")]
    if a.only:
        queue = [q for q in queue if q[0] == a.only]
    urls = book_urls()
    log(f"queue start: {len(queue)} books")
    for d, title, slug in queue:
        if (BOOKS / d / "DONE").exists():
            continue
        url = urls.get(key(slug))
        for attempt in range(1, 4):
            wait_online()
            try:
                if not url:
                    raise RuntimeError(f"not in iseek sitemap: {slug}")
                run_book(d, title, url, a.workers)
                break
            except Exception as e:
                log(f"[{d}] attempt {attempt} failed: {e}")
                if attempt == 3 or not url:
                    log(f"[{d}] FAILED")
                    note(f"\n## {title} ({d}): FAILED\n- {datetime.now():%Y-%m-%d %H:%M}: {e}. "
                         f"See audiobooks/{d}/run.log; rerun the queue to retry.\n")
                    break
                time.sleep(300)
    left = [d for d, _, _ in queue if not (BOOKS / d / "DONE").exists()]
    log(f"queue finished; {len(left)} not done: {', '.join(left) or 'none'}")


if __name__ == "__main__":
    sys.exit(main())
