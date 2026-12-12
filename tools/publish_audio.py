"""Publish finished books' chapter MP3s to GitHub Pages, several books per repository.

Repositories are ksa-audiobooks-1, -2, ... in the azeemi-kutub organization, each kept under
LIMIT_MB (GitHub Pages allows 1 GB per site). A chapter is served at
https://azeemi-kutub.github.io/<repo>/<book-id>/<NNN>.mp3. Which repo a book is in is recorded
in app/src/audio-repos.json, which the app reads; a book never moves once placed.

Safe to rerun: only new or remade chapters are uploaded, one push per book.
Usage: python3 tools/publish_audio.py [book-id ...]   (default: every book in the app's data)
"""
import json
import os
import subprocess
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
DATA = ROOT / "app/public/data"
MEDIA = ROOT / "media/audio"
CLONES = ROOT / "media/repos"
MAP = ROOT / "app/src/audio-repos.json"
ORG = "azeemi-kutub"
NAME = "ksa-audiobooks-"
LIMIT_MB = 750  # leaves room for remade chapters
CRED = ["-c", "credential.helper=", "-c", "credential.helper=!gh auth git-credential",
        "-c", "http.postBuffer=157286400"]


def run(*cmd, check=True, cwd=ROOT):
    r = subprocess.run(cmd, cwd=cwd, capture_output=True, text=True)
    if check and r.returncode:
        raise RuntimeError(f"{' '.join(cmd[:6])}...: {(r.stderr or r.stdout).strip()[-500:]}")
    return r


def ensure_repo(repo):
    """Local working copy and public GitHub repository."""
    d = CLONES / repo
    if run("gh", "api", f"repos/{ORG}/{repo}", check=False).returncode:
        run("gh", "repo", "create", f"{ORG}/{repo}", "--public",
            "--description", "Urdu audiobooks of Khawaja Shamsuddin Azeemi (audio for azeemi-kutub.github.io)",
            "--homepage", "https://azeemi-kutub.github.io/")
        print(f"created {ORG}/{repo}", flush=True)
    if not (d / ".git").exists():
        url = f"https://github.com/{ORG}/{repo}.git"
        d.mkdir(parents=True, exist_ok=True)
        run("git", "init", "-q", "-b", "main", cwd=d)
        run("git", "remote", "add", "origin", url, cwd=d)
        if run("git", *CRED, "ls-remote", "--heads", "origin", "main", cwd=d).stdout.strip():
            run("git", *CRED, "pull", "-q", "origin", "main", cwd=d)
    # this project's identity, not the global one
    for k in ("user.name", "user.email"):
        run("git", "config", k, run("git", "config", "--local", k).stdout.strip(), cwd=d)
    run("git", "config", "commit.gpgsign", "false", cwd=d)
    return d


def push(d):
    for attempt in range(6):
        r = run("git", *CRED, "push", "-q", "origin", "main", cwd=d, check=False)
        if r.returncode == 0:
            return
        print(f"  push retry: {r.stderr.strip()[-200:]}", flush=True)
        time.sleep(30 * (attempt + 1))
    raise RuntimeError(f"push failed: {d.name}")


def ensure_pages(repo):
    if run("gh", "api", f"repos/{ORG}/{repo}/pages", check=False).returncode:
        run("gh", "api", "-X", "POST", f"repos/{ORG}/{repo}/pages",
            "-f", "source[branch]=main", "-f", "source[path]=/")


def main():
    catalog = {b["id"]: b for b in json.loads((DATA / "books.json").read_text(encoding="utf-8"))}
    where = json.loads(MAP.read_text()) if MAP.exists() else {}
    ready = {}
    for bid in sys.argv[1:] or catalog:
        book = catalog[bid]
        if bid not in where:  # first repository with room
            i = 1
            while sum(catalog[b]["bytes"] for b, r in where.items() if r == f"{NAME}{i}") + book["bytes"] > LIMIT_MB * 1e6:
                i += 1
            repo = f"{NAME}{i}"
        else:
            repo = where[bid]
        d = ready.get(repo) or ensure_repo(repo)
        ready[repo] = d
        (d / bid).mkdir(exist_ok=True)
        wanted = {p.name: p for p in (MEDIA / bid).glob("*.mp3")}
        for old in (d / bid).glob("*.mp3"):
            if old.name not in wanted or not os.path.samefile(old, wanted[old.name]):
                old.unlink()
        for name, p in wanted.items():
            if not (d / bid / name).exists():
                os.link(p, d / bid / name)  # hard link: no extra disk
        (d / ".nojekyll").touch()
        books = [b for b in catalog if where.get(b) == repo or b == bid]
        (d / "README.md").write_text(
            "# Urdu audiobooks of Khawaja Shamsuddin Azeemi\n\n"
            "Chapter audio for [Azeemi Kutub](https://azeemi-kutub.github.io/), where the books can be "
            "read and heard.\nThe voice is computer generated.\n\n"
            + "".join(f"- {catalog[b]['title']} (`{b}/`), {catalog[b]['count']} chapters\n" for b in books),
            encoding="utf-8")
        run("git", "add", "-A", cwd=d)
        if run("git", "diff", "--cached", "--quiet", cwd=d, check=False).returncode:
            run("git", "commit", "-q", "-m", f"Audio: {bid}", cwd=d)
        t0 = time.time()
        push(d)
        ensure_pages(repo)
        where[bid] = repo
        MAP.write_text(json.dumps(where, indent=2) + "\n")
        print(f"{bid} -> {repo} ({book['bytes'] / 1e6:.0f} MB, {time.time() - t0:.0f}s)", flush=True)


def wait_live(limit=900):
    """GitHub takes a few minutes to put a push online; return the books still missing."""
    where = json.loads(MAP.read_text())
    for _ in range(limit // 15):
        missing = [b for b, r in where.items() if run(
            "curl", "-s", "-m", "30", "-I", "-o", "/dev/null", "-w", "%{http_code}",
            f"https://{ORG}.github.io/{r}/{b}/{max(p.name for p in (MEDIA / b).glob('*.mp3'))}",
            check=False).stdout != "200"]
        if not missing:
            return []
        time.sleep(15)
    return missing


if __name__ == "__main__":
    main()
    late = wait_live()
    print(f"not online yet: {late}" if late else "all audio online", flush=True)
    sys.exit(1 if late else 0)
