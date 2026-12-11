"""Download an iseek.online Urdu book as clean text, one file per section.

Usage: python3 -I fetch_iseek.py <book-url> <out-dir> [--skip N] [--skip-silsila]
--skip-silsila drops the Silsila Azeemia pages that open every book, matched by title.
"""
import html
import json
import re
import subprocess
import sys
import time
import urllib.parse
from html.parser import HTMLParser
from pathlib import Path

UA = "Mozilla/5.0"
SILSILA = {"خانقاہ عظیمیہ", "تعارف سلسلہ عظیمیہ", "اغراض و مقاصد اور قواعد و ضوابط", "بیعت کا قانون"}


def get(url):
    for attempt in range(4):
        r = subprocess.run(["curl", "-sL", "-m", "60", "-A", UA, url], capture_output=True, text=True)
        if r.returncode == 0 and len(r.stdout) > 1000:
            return r.stdout
        time.sleep(2 + attempt * 3)
    raise RuntimeError(f"failed to fetch {url}")


class Body(HTMLParser):
    """Collect block-level text inside <div class="mainTxt20">."""

    BLOCKS = {"p", "h1", "h2", "h3", "h4", "h5", "h6", "li", "blockquote", "tr", "br", "div"}

    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.depth = 0  # div depth inside the body container; 0 = outside
        self.blocks = []
        self.cur = []
        self.heading = False

    def flush(self):
        t = re.sub(r"\s+", " ", "".join(self.cur)).strip()
        if t:
            self.blocks.append(("h" if self.heading else "p", t))
        self.cur = []

    def handle_starttag(self, tag, attrs):
        a = dict(attrs)
        if self.depth == 0:
            if tag == "div" and "mainTxt20" in (a.get("class") or ""):
                self.depth = 1
            return
        if tag == "div":
            self.depth += 1
        if tag in self.BLOCKS:
            self.flush()
            self.heading = tag in {"h1", "h2", "h3", "h4", "h5", "h6"}

    def handle_endtag(self, tag):
        if self.depth == 0:
            return
        if tag in self.BLOCKS:
            self.flush()
            self.heading = False
        if tag == "div":
            self.depth -= 1

    def handle_data(self, data):
        if self.depth:
            self.cur.append(data)


def chapters(book_html):
    """Return [(number, title, url)] in book order, from the table of contents."""
    out, seen = [], set()
    # TOC entries: an optional number line, then the chapter link
    for m in re.finditer(
        r'(?:>\s*([\d.]+)\s*<[^>]*>\s*(?:<[^>]*>\s*)*)?<a[^>]+href="(https://iseek\.online/ur/book-chapter/[^"]+)"[^>]*>([^<]+)<',
        book_html,
    ):
        num, url, title = m.group(1) or "", m.group(2), html.unescape(m.group(3)).strip()
        if url in seen:
            continue
        seen.add(url)
        out.append((num, title, url))
    return out


def main():
    book_url, out_dir = sys.argv[1], Path(sys.argv[2])
    skip = int(sys.argv[sys.argv.index("--skip") + 1]) if "--skip" in sys.argv else 0
    out_dir.mkdir(parents=True, exist_ok=True)
    toc = chapters(get(book_url))[skip:]
    if "--skip-silsila" in sys.argv:
        toc = [c for c in toc if c[1].strip() not in SILSILA]
    if not toc:
        sys.exit(f"no chapters found at {book_url}")
    manifest = []
    for i, (num, title, url) in enumerate(toc, 1):
        name = f"{i:03d}.txt"
        path = out_dir / name
        if path.exists() and path.read_text(encoding="utf-8").startswith(f"# {title}\n"):
            body = path.read_text(encoding="utf-8").split("\n\n")[1:]  # saved by an earlier run
            manifest.append({"file": name, "number": num, "title": title, "url": url,
                             "words": sum(len(t.lstrip("# ").split()) for t in body)})
            continue
        p = Body()
        p.feed(get(url))
        p.flush()
        if not p.blocks:
            print(f"WARN empty body: {title} {urllib.parse.unquote(url)}", file=sys.stderr)
        lines = [f"# {title}"] + [("## " + t if k == "h" else t) for k, t in p.blocks]
        path.write_text("\n\n".join(lines) + "\n", encoding="utf-8")
        manifest.append({"file": name, "number": num, "title": title, "url": url,
                         "words": sum(len(t.split()) for _, t in p.blocks)})
        print(f"{name} {num:>6} {title} ({manifest[-1]['words']} words)", flush=True)
        time.sleep(0.5)
    (out_dir / "manifest.json").write_text(json.dumps(manifest, ensure_ascii=False, indent=1), encoding="utf-8")
    print("total words:", sum(m["words"] for m in manifest))


if __name__ == "__main__":
    main()
