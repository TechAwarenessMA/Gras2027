#!/usr/bin/env python3
"""Copy an open source HTML5 game from GitHub into games/<slug>/ and list it.

    python3 scripts/add_game.py OWNER/REPO --title "Game Name" --category puzzle \
        [--slug game-name] [--branch gh-pages] [--dir dist] [--entry index.html] \
        [--license MIT] [--author "Someone"] [--description "..."] [--controls "..."]

Only add games whose license allows it (MIT, Apache, BSD, GPL, MPL, CC0, CC-BY...).
The game's LICENSE file is kept next to it and the source is credited on the
game page and on /credits.html. Afterwards run:

    python3 scripts/test_games.py <slug>     # checks it loads, saves a screenshot
    python3 scripts/build.py                 # rebuilds the pages
"""
import argparse
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
from datetime import date

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SKIP_DIRS = {".git", ".github", "node_modules", ".vscode", ".idea", "__MACOSX"}
SKIP_EXT = {".psd", ".blend", ".xcf", ".ai", ".sketch", ".zip", ".7z", ".rar", ".exe", ".apk", ".map"}
LICENSE_NAMES = ("LICENSE", "LICENSE.md", "LICENSE.txt", "LICENCE", "LICENCE.md", "COPYING", "COPYING.txt",
                 "license", "license.md", "license.txt", "UNLICENSE", "LICENSE-MIT", "MIT-LICENSE.txt")


def slugify(text):
    return re.sub(r"[^a-z0-9]+", "-", text.lower()).strip("-")


def vendor(repo, branch, subdir, slug):
    """Clone repo@branch (shallow) and copy subdir into games/<slug>. Returns (commit, license_file)."""
    dest = os.path.join(ROOT, "games", slug)
    if os.path.exists(dest):
        raise SystemExit("games/%s already exists" % slug)
    tmp = tempfile.mkdtemp(prefix="addgame-")
    try:
        cmd = ["git", "clone", "--quiet", "--depth", "1"]
        if branch:
            cmd += ["--branch", branch]
        cmd += ["https://github.com/%s.git" % repo, tmp]
        env = dict(os.environ, GIT_TERMINAL_PROMPT="0", GIT_LFS_SKIP_SMUDGE="1")
        subprocess.run(cmd, check=True, env=env, stdout=subprocess.DEVNULL, stderr=subprocess.PIPE, timeout=600)
        commit = subprocess.run(["git", "-C", tmp, "rev-parse", "HEAD"], capture_output=True, text=True).stdout.strip()
        src = os.path.normpath(os.path.join(tmp, subdir or ""))
        if not src.startswith(tmp) or not os.path.isdir(src):
            raise SystemExit("%s has no folder %r on that branch" % (repo, subdir))

        def ignore(folder, names):
            out = [n for n in names if n in SKIP_DIRS or os.path.splitext(n)[1].lower() in SKIP_EXT]
            out += [n for n in names if os.path.islink(os.path.join(folder, n))]
            return out

        shutil.copytree(src, dest, ignore=ignore)
        lic = next((n for n in LICENSE_NAMES if os.path.isfile(os.path.join(dest, n))), None)
        if not lic:
            lic = next((n for n in LICENSE_NAMES if os.path.isfile(os.path.join(tmp, n))), None)
            if lic:
                shutil.copy2(os.path.join(tmp, lic), os.path.join(dest, lic))
        return commit, lic
    finally:
        shutil.rmtree(tmp, ignore_errors=True)


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("repo", help="GitHub repo as owner/name")
    ap.add_argument("--title", required=True)
    ap.add_argument("--category", required=True)
    ap.add_argument("--slug")
    ap.add_argument("--branch", default="")
    ap.add_argument("--dir", default="")
    ap.add_argument("--entry", default="index.html")
    ap.add_argument("--license", default="")
    ap.add_argument("--author", default="")
    ap.add_argument("--description", default="")
    ap.add_argument("--controls", default="")
    ap.add_argument("--tags", default="")
    ap.add_argument("--featured", action="store_true")
    args = ap.parse_args()

    data_path = os.path.join(ROOT, "data", "games.json")
    data = json.load(open(data_path, encoding="utf-8"))
    slug = args.slug or slugify(args.title)
    if any(g["slug"] == slug for g in data["games"]):
        sys.exit("A game with the slug %r is already listed" % slug)
    if args.category not in {c["id"] for c in data["categories"]}:
        sys.exit("Unknown category %r. Use one of: %s" % (args.category, ", ".join(c["id"] for c in data["categories"])))

    commit, lic_file = vendor(args.repo, args.branch, args.dir, slug)
    entry = os.path.join(ROOT, "games", slug, args.entry)
    if not os.path.isfile(entry):
        shutil.rmtree(os.path.join(ROOT, "games", slug))
        sys.exit("No %s in that folder of %s, nothing added" % (args.entry, args.repo))
    with open(os.path.join(ROOT, "games", slug, "SOURCE.txt"), "w") as f:
        f.write("Source: https://github.com/%s\nBranch: %s\nFolder: %s\nCommit: %s\nLicense: %s%s\n"
                % (args.repo, args.branch or "(default)", args.dir or "/", commit, args.license or "see license file",
                   " (%s)" % lic_file if lic_file else ""))

    game = {"slug": slug, "title": args.title, "path": "games/%s/%s" % (slug, args.entry),
            "category": args.category, "cats": [args.category], "tags": [t for t in args.tags.split(",") if t],
            "description": args.description, "controls": args.controls,
            "author": args.author, "license": args.license, "source": "https://github.com/" + args.repo,
            "added": date.today().isoformat()}
    if args.featured:
        game["featured"] = True
    data["games"].append(game)
    with open(data_path, "w", encoding="utf-8") as f:
        json.dump(data, f, indent=1, ensure_ascii=False)
        f.write("\n")
    print("Added %s -> games/%s (%s)%s" % (args.title, slug, args.repo,
                                           "" if lic_file else "  [no license file found in repo!]"))


if __name__ == "__main__":
    main()
