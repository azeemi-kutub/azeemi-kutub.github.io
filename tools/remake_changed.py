"""Remake only the chapters whose spoken text changed after an edit to urdu_prep.py.

Each finished book keeps plan-sigs.json: a fingerprint of the text plan every chapter's
audio was made from. This compares it with the current plan, re-synthesizes and re-encodes
the chapters that differ, then (unless --dry-run) refreshes the app data.

Usage: remake_changed.py [--dry-run] [book-dir ...]     (default: every finished book)
"""
import argparse
import json
import subprocess
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))
from urdu_prep import plan_signature  # noqa: E402

ROOT = Path(__file__).resolve().parent.parent
PY = sys.executable


def changed(book: Path):
    sigs_path = book / "plan-sigs.json"
    sigs = json.loads(sigs_path.read_text()) if sigs_path.exists() else {}
    return [t.stem for t in sorted((book / "text").glob("[0-9]*.txt"))
            if sigs.get(t.stem) != plan_signature(t.read_text(encoding="utf-8"))]


def title(book: Path):
    for line in (ROOT / "tools" / "queue.tsv").read_text(encoding="utf-8").splitlines():
        cols = line.split("\t")
        if cols and cols[0] == book.name:
            return cols[1]
    for b in json.loads((ROOT / "app" / "public" / "data" / "books.json").read_text(encoding="utf-8")):
        if b["id"] == book.name:
            return b["title"]
    return book.name


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("books", nargs="*")
    ap.add_argument("--dry-run", action="store_true")
    a = ap.parse_args()
    books = [Path(b).resolve() if Path(b).is_dir() else ROOT / "audiobooks" / b for b in a.books] or sorted(p.parent for p in (ROOT / "audiobooks").glob("*/DONE"))
    any_done = False
    for book in books:
        todo = changed(book)
        print(f"{book.name}: {len(todo)} chapters changed {' '.join(todo[:30])}{' …' if len(todo) > 30 else ''}",
              flush=True)
        if a.dry_run or not todo:
            continue
        only = ",".join(todo)
        subprocess.run([PY, str(ROOT / "tools" / "synth_book.py"), str(book), "--only", only], check=True)
        subprocess.run([PY, str(ROOT / "tools" / "package_book.py"), str(book), "--title", title(book),
                        "--only", only], check=True)
        for d in ("parts", "audio"):   # keep only the compact chapter files, like run_queue
            subprocess.run(["rm", "-rf", str(book / d)], check=True)
        any_done = True
    if any_done:
        subprocess.run(["python3", str(ROOT / "tools" / "build_app_data.py")], check=True)


if __name__ == "__main__":
    main()
