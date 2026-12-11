"""Package a synthesized book into listener-friendly chapters.

Reads <book>/text/manifest.json and <book>/audio/NNN.mp3, writes:
  <book>/chapters/NNN - <title>.mp3   tagged per-chapter MP3s (album, title, track),
                                      compact mono MP3 (24 kbps, 16 kHz) for app streaming
  <book>/<name>.m4b                   only with --m4b: one file with chapter markers
Usage: package_book.py <book-dir> --title "مراقبہ" [--author "..."] [--bitrate 24k] [--m4b]
       [--only 003,013]   re-encode just these chapters, keeping the others as they are
"""
import argparse
import json
import re
import subprocess
import tempfile
from pathlib import Path

import imageio_ffmpeg

FFMPEG = imageio_ffmpeg.get_ffmpeg_exe()


def run(*args):
    subprocess.run([FFMPEG, "-y", "-loglevel", "error", *args], check=True)


def duration(path):
    err = subprocess.run([FFMPEG, "-i", str(path)], capture_output=True, text=True).stderr
    h, m, s = re.search(r"Duration: (\d+):(\d+):([\d.]+)", err).groups()
    return int(h) * 3600 + int(m) * 60 + float(s)


def chapter_title(raw):
    lines = [l.strip() for l in raw.splitlines() if l.strip()]
    if len(lines) > 1 and re.fullmatch(r"[\d.]+", lines[0]):
        return f"{lines[0]} - {' '.join(lines[1:])}"
    return " ".join(lines)


def safe(name):
    return re.sub(r'[\\/:*?"<>|]', "", name)[:120].strip()


def esc(v):  # ffmetadata escaping
    return re.sub(r"([=;#\\\n])", r"\\\1", v)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("book")
    ap.add_argument("--title", required=True)
    ap.add_argument("--author", default="خواجہ شمس الدین عظیمی")
    ap.add_argument("--bitrate", default="24k")
    ap.add_argument("--rate", default="16000", help="sample rate in Hz")
    ap.add_argument("--m4b", action="store_true")
    ap.add_argument("--only", help="comma-separated chapter numbers to re-encode")
    a = ap.parse_args()
    only = set(a.only.split(",")) if a.only else None

    book = Path(a.book).resolve()
    manifest = json.loads((book / "text" / "manifest.json").read_text(encoding="utf-8"))
    out_dir = book / "chapters"
    out_dir.mkdir(exist_ok=True)
    for old in out_dir.glob("*.mp3"):
        if only is None or old.name[:3] in only:
            old.unlink()

    chapters, missing = [], []
    for i, entry in enumerate(manifest, 1):
        if only is not None and entry["file"][:3] not in only:
            continue
        src = book / "audio" / entry["file"].replace(".txt", ".mp3")
        if not src.exists():
            missing.append(entry["file"])
            continue
        title = chapter_title(entry["title"])
        dst = out_dir / f"{i:03d} - {safe(title)}.mp3"
        run("-i", str(src), "-map_metadata", "-1", "-ac", "1", "-ar", a.rate,
            "-c:a", "libmp3lame", "-b:a", a.bitrate, "-id3v2_version", "3",
            "-metadata", f"title={title}", "-metadata", f"album={a.title}",
            "-metadata", f"artist={a.author}", "-metadata", f"album_artist={a.author}",
            "-metadata", f"track={i}/{len(manifest)}", "-metadata", "genre=Audiobook",
            "-metadata", "language=urd", str(dst))
        chapters.append((title, dst, duration(dst)))
    print(f"{len(chapters)} chapter MP3s in {out_dir}")
    if missing:
        print(f"missing audio for {len(missing)}: {', '.join(missing)}")
    total = sum(d for _, _, d in chapters)
    size = sum(p.stat().st_size for _, p, _ in chapters)
    h, m = divmod(int(total) // 60, 60)
    print(f"chapters total: {len(chapters)} chapters, {h}h{m:02d}m, {size / 1e6:.0f} MB")

    if only is not None:
        return
    if not a.m4b or missing:
        if a.m4b:
            print("skipping .m4b until every chapter has audio")
        return
    with tempfile.TemporaryDirectory() as td:
        td = Path(td)
        lst = td / "list.txt"
        lst.write_text("".join(f"file '{p}'\n" for _, p, _ in chapters))
        meta = [";FFMETADATA1", f"title={esc(a.title)}", f"artist={esc(a.author)}",
                f"album={esc(a.title)}", "genre=Audiobook"]
        t = 0.0
        for title, _, d in chapters:
            meta += ["[CHAPTER]", "TIMEBASE=1/1000", f"START={int(t * 1000)}",
                     f"END={int((t + d) * 1000)}", f"title={esc(title)}"]
            t += d
        mf = td / "meta.txt"
        mf.write_text("\n".join(meta) + "\n", encoding="utf-8")
        m4b = book / f"{safe(a.title)}.m4b"
        run("-f", "concat", "-safe", "0", "-i", str(lst), "-i", str(mf),
            "-map", "0:a", "-map_metadata", "1", "-map_chapters", "1",
            "-c:a", "aac", "-b:a", "64k", "-ac", "1", "-f", "mp4", str(m4b))
    h, m = divmod(int(t) // 60, 60)
    print(f"{m4b}: {len(chapters)} chapters, {h}h{m:02d}m")


if __name__ == "__main__":
    main()
