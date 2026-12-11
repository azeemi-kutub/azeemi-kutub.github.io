"""Turn finished audiobooks into the data the app serves.

Reads every audiobooks/<id>/ that has a DONE file and writes:
  app/public/data/books.json             list of books (title, chapter count, length)
  app/public/data/books/<id>.json         one book: its chapters with titles and durations
  app/public/data/text/<id>/<NNN>.txt     chapter text (copied from audiobooks/<id>/text)
  media/audio/<id>/<NNN>.mp3              chapter audio with plain names, hard-linked
                                          (no extra disk); copied into the site at build
  app/public/covers/<id>.jpg              cover: first page of the book's PDF (tools/covers.tsv)
  app/worker/audio-sizes.json             byte size of every MP3, for the Range-serving
                                          worker (Cloudflare's asset store doesn't report it)

Usage: python3 tools/build_app_data.py
"""
import hashlib
import json
import os
import re
import shutil
import subprocess
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
BOOKS = ROOT / "audiobooks"
DATA = ROOT / "app" / "public" / "data"
MEDIA = ROOT / "media" / "audio"
AUTHOR = "خواجہ شمس الدین عظیمیؒ"
KBPS = 24  # chapter MP3s are constant 24 kbps, so duration follows from file size


def queue_titles():
    out = {"muraqaba": "مراقبہ"}
    for line in (ROOT / "tools" / "queue.tsv").read_text(encoding="utf-8").splitlines():
        if line.strip() and not line.startswith("#"):
            d, title, _ = line.split("\t")
            out[d] = title
    return out  # insertion order = display order


COVERS = ROOT / "app" / "public" / "covers"


def make_cover(bid):
    """Render page 1 of the book's PDF as a small JPEG; return its URL, or None."""
    out = COVERS / f"{bid}.jpg"
    if out.exists():
        return f"covers/{bid}.jpg"
    rows = [l.split("\t") for l in (ROOT / "tools" / "covers.tsv").read_text(encoding="utf-8").splitlines()
            if l.strip() and not l.startswith("#")]
    idx = {d: int(i) for d, i in rows}.get(bid)
    if idx is None:
        return None
    catalog = {c["idx"]: c for c in json.loads((ROOT / "urdu" / "catalog.json").read_text(encoding="utf-8"))}
    pdf = ROOT / catalog[idx]["file"]
    if not pdf.exists():
        return None
    COVERS.mkdir(parents=True, exist_ok=True)
    r = subprocess.run(["pdftoppm", "-f", "1", "-l", "1", "-singlefile", "-scale-to", "480", "-jpeg",
                        "-jpegopt", "quality=80,progressive=y", str(pdf), str(out.with_suffix(""))])
    return f"covers/{bid}.jpg" if r.returncode == 0 and out.exists() else None


def split_title(raw):
    """'2\\nارتکاز توجہ' -> ('2', 'ارتکاز توجہ')"""
    lines = [l.strip() for l in raw.splitlines() if l.strip()]
    if len(lines) > 1 and re.fullmatch(r"[\d.]+", lines[0]):
        return lines[0], " ".join(lines[1:])
    return "", " ".join(lines)


def link(src, dst):
    if dst.exists() and os.path.samefile(src, dst):
        return
    dst.unlink(missing_ok=True)
    try:
        os.link(src, dst)
    except OSError:
        shutil.copy2(src, dst)


def main():
    # update files in place (a running dev server keeps track of them); stale ones removed at the end
    before = {p for p in DATA.rglob("*") if p.is_file()} if DATA.exists() else set()
    (DATA / "books").mkdir(parents=True, exist_ok=True)
    catalog = []
    for bid, title in queue_titles().items():
        book = BOOKS / bid
        if not (book / "DONE").exists():
            continue
        manifest = json.loads((book / "text" / "manifest.json").read_text(encoding="utf-8"))
        mp3s = {p.name[:3]: p for p in (book / "chapters").glob("*.mp3")}
        (DATA / "text" / bid).mkdir(parents=True, exist_ok=True)
        (MEDIA / bid).mkdir(parents=True, exist_ok=True)
        chapters = []
        for i, m in enumerate(manifest, 1):
            n = f"{i:03d}"
            src = mp3s[n]
            link(src, MEDIA / bid / f"{n}.mp3")
            shutil.copyfile(book / "text" / m["file"], DATA / "text" / bid / f"{n}.txt")
            num, name = split_title(m["title"])
            size = src.stat().st_size
            chapters.append({"n": n, "num": num, "title": name, "words": m["words"],
                             "secs": round(size * 8 / (KBPS * 1000)), "bytes": size,
                             # content fingerprint: a remade chapter gets a new URL, so no stale browser cache
                             "v": hashlib.md5(src.read_bytes()).hexdigest()[:8]})
        info = {"id": bid, "title": title, "author": AUTHOR,
                "words": sum(c["words"] for c in chapters),
                "secs": sum(c["secs"] for c in chapters),
                "bytes": sum(c["bytes"] for c in chapters),
                "count": len(chapters),
                "cover": make_cover(bid)}
        (DATA / "books" / f"{bid}.json").write_text(
            json.dumps({**info, "chapters": chapters}, ensure_ascii=False), encoding="utf-8")
        catalog.append(info)
    (DATA / "books.json").write_text(json.dumps(catalog, ensure_ascii=False), encoding="utf-8")
    sizes = {f"/audio/{p.parent.name}/{p.name}": p.stat().st_size
             for b in catalog for p in sorted((MEDIA / b["id"]).glob("*.mp3"))}
    (ROOT / "app" / "worker" / "audio-sizes.json").write_text(json.dumps(sizes), encoding="utf-8")
    written = {DATA / "books.json"} | {DATA / "books" / f"{b['id']}.json" for b in catalog}
    written |= {DATA / "text" / b["id"] / f"{i:03d}.txt" for b in catalog for i in range(1, b["count"] + 1)}
    for stale in before - written:
        stale.unlink(missing_ok=True)
    hours = sum(b["secs"] for b in catalog) / 3600
    size = sum(b["bytes"] for b in catalog) / 1e6
    print(f"{len(catalog)} books, {sum(b['count'] for b in catalog)} chapters, {hours:.1f} h, {size:.0f} MB audio")


if __name__ == "__main__":
    main()
