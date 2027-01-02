#!/usr/bin/env python3
"""Check docs/ja/design-map.md and docs/en/design-map.md.

Offline checks (run by `make design-map`):
  - shape: the first 7 tables in order: index, routes, then five aspect tables with 4 columns;
    any later table must have no empty cell and a link in every row
  - every aspect table has the same routes, in the same order, as the routes table
  - the routes table links every stage, candidate and branch document on disk and every
    app/candidate-*/README.md, so a new record without a row fails
  - no empty cell; columns 3 and 4 of an aspect table each carry a link; column 2 carries a link
    or the no-record marker
  - the JA and EN pages have the same tables, rows, and link targets per cell (fragments, the
    /docs/en/ vs /docs/ja/ segment, and README.en.md vs README.md are ignored)
  - sibling links have the form https://github.com/<owner>/<repo>/blob/main/<path>

`--verify-siblings DIR` (needs local clones under DIR, not part of `make all`) checks that each
sibling link's path exists on the clone's origin/main. `--selftest` runs the checker against
generated fixtures.
"""

from __future__ import annotations

import argparse
import re
import subprocess
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
LINK = re.compile(r"\[[^\]]*\]\(([^)\s]+)\)")
SIBLING = re.compile(r"^https://github\.com/([^/]+)/([^/]+)/blob/main/(.+?)(#.*)?$")
NO_RECORD = ("記録はありません", "記録の記載はありません", "no record")
N_TABLES = 7
# A repository renamed on GitHub keeps a redirect, and a local clone can still name the old repository
# in its origin URL. Map the current name (as linked from the pages) to the name the clone reports.
CLONE_ALIASES = {"fsx-for-ontap-lakehouse-integrations": "fsxn-lakehouse-integrations"}
ASPECT_COLS = 4


def tables(text: str) -> list[list[list[str]]]:
    """Markdown tables (outside code fences) as lists of rows of cell strings; separators dropped."""
    out: list[list[list[str]]] = []
    cur: list[list[str]] = []
    fenced = False
    for line in text.splitlines() + [""]:
        if line.lstrip().startswith("```"):
            fenced = not fenced
        if not fenced and line.startswith("|"):
            cells = [c.strip() for c in line.strip().strip("|").split("|")]
            if not all(re.fullmatch(r":?-{3,}:?", c) for c in cells):
                cur.append(cells)
        elif cur:
            out.append(cur)
            cur = []
    return out


def targets(cell: str) -> set[str]:
    found = set()
    for url in LINK.findall(cell):
        url = (
            url.split("#")[0]
            .replace("/docs/en/", "/docs/ja/")
            .replace("README.en.md", "README.md")
        )
        found.add(url)
    return found


def disk_records(root: Path) -> set[str]:
    docs = root / "docs" / "ja"
    names = {
        p.name
        for pat in ("stage-*.md", "candidate-*.md", "branch-*.md")
        for p in docs.glob(pat)
    }
    names |= {
        f"app/{p.parent.name}/README.md"
        for p in (root / "app").glob("candidate-*/README.md")
    }
    return names


def check_page(path: Path, root: Path) -> tuple[list[str], list[list[list[str]]]]:
    errors: list[str] = []
    tbs = tables(path.read_text(encoding="utf-8"))
    if len(tbs) < N_TABLES:
        return [f"{path}: expected at least {N_TABLES} tables, found {len(tbs)}"], tbs
    routes = tbs[1]
    route_names = [r[0] for r in routes[1:]]
    linked = " ".join(c for r in routes[1:] for c in r)
    for name in sorted(disk_records(root)):
        if name not in linked:
            errors.append(f"{path}: routes table does not link {name}")
    for i, tb in enumerate(tbs[2:N_TABLES], start=2):
        if any(len(r) != ASPECT_COLS for r in tb):
            errors.append(
                f"{path}: table {i} must have {ASPECT_COLS} columns in every row"
            )
            continue
        if [r[0] for r in tb[1:]] != route_names:
            errors.append(f"{path}: table {i} rows differ from the routes table")
        for r in tb[1:]:
            label = f"{path}: table {i} row '{r[0]}'"
            if any(not c for c in r):
                errors.append(f"{label} has an empty cell")
            if not LINK.search(r[2]) or not LINK.search(r[3]):
                errors.append(f"{label} needs a link in columns 3 and 4")
            if not LINK.search(r[1]) and not any(m in r[1] for m in NO_RECORD):
                errors.append(f"{label} column 2 needs a link or a no-record statement")
    for i, tb in enumerate(tbs[N_TABLES:], start=N_TABLES):
        for r in tb[1:]:
            if any(not c for c in r) or not any(LINK.search(c) for c in r):
                errors.append(
                    f"{path}: table {i} row '{r[0]}' needs no empty cell and a link"
                )
    for tb in tbs:
        for r in tb:
            for c in r:
                for url in LINK.findall(c):
                    if url.startswith("https://github.com/") and not SIBLING.match(url):
                        errors.append(f"{path}: sibling link not /blob/main/: {url}")
    return errors, tbs


def parity(ja: list, en: list) -> list[str]:
    errors = []
    if len(ja) != len(en):
        return ["JA and EN differ in table count"]
    for i, (a, b) in enumerate(zip(ja, en, strict=True)):
        if [len(r) for r in a] != [len(r) for r in b]:
            errors.append(f"table {i}: JA and EN differ in rows or columns")
            continue
        for x, (ra, rb) in enumerate(zip(a, b, strict=True)):
            for y, (ca, cb) in enumerate(zip(ra, rb, strict=True)):
                if targets(ca) != targets(cb):
                    errors.append(
                        f"table {i} row {x} col {y}: link targets differ between JA and EN"
                    )
    return errors


def run(root: Path) -> list[str]:
    ja_path, en_path = root / "docs/ja/design-map.md", root / "docs/en/design-map.md"
    errors: list[str] = []
    parsed = {}
    for p in (ja_path, en_path):
        if not p.exists():
            errors.append(f"missing {p}")
            continue
        e, t = check_page(p, root)
        errors += e
        parsed[p] = t
    if len(parsed) == 2 and not errors:
        errors += parity(parsed[ja_path], parsed[en_path])
    return errors


def sibling_urls(root: Path) -> set[str]:
    urls = set()
    for lang in ("ja", "en"):
        p = root / "docs" / lang / "design-map.md"
        if p.exists():
            urls |= {
                u
                for u in LINK.findall(p.read_text(encoding="utf-8"))
                if SIBLING.match(u)
            }
    return urls


def verify_siblings(root: Path, base: Path) -> list[str]:
    clones: dict[str, Path] = {}
    for d in base.iterdir():
        if (d / ".git").exists():
            r = subprocess.run(
                ["git", "-C", str(d), "remote", "get-url", "origin"],
                check=False,
                capture_output=True,
                text=True,
            )
            if r.returncode == 0:
                clones[
                    r.stdout.strip().removesuffix(".git").rsplit("/", 1)[-1].lower()
                ] = d
    errors = []
    for url in sorted(sibling_urls(root)):
        _owner, repo, rel, _ = SIBLING.match(url).groups()
        if repo.lower() == root.name.lower():
            continue
        clone = clones.get(repo.lower()) or clones.get(
            CLONE_ALIASES.get(repo.lower(), "")
        )
        if clone is None:
            errors.append(f"no local clone of {repo} under {base}: {url}")
            continue
        ok = subprocess.run(
            ["git", "-C", str(clone), "cat-file", "-e", f"origin/main:{rel}"],
            check=False,
            capture_output=True,
        )
        if ok.returncode != 0:
            errors.append(f"not on origin/main of {repo}: {rel}")
    return errors


def selftest() -> int:
    hub = "https://github.com/Yoshiki0705/Hub/blob/main/docs/ja/a.md"

    def aspect(
        first: str,
        c2: str = "[s](stage-0.md)",
        c3: str | None = None,
        c4: str | None = None,
    ) -> str:
        c3 = f"[h]({hub})" if c3 is None else c3
        c4 = f"[n]({hub})" if c4 is None else c4
        return f"| 経路 | a | b | c |\n|---|---|---|---|\n| {first} | {c2} | {c3} | {c4} |\n\n"

    def page(lang: str, **kw) -> str:
        head = "| q | w |\n|---|---|\n| x | y |\n\n"
        routes = "| 経路 | a | b | c | d |\n|---|---|---|---|---|\n| R | e | f | [s](stage-0.md) [c](../../app/candidate-x/README.md) | g |\n\n"
        return (
            head
            + routes
            + "".join(aspect("R", **(kw if n == 0 else {})) for n in range(5))
        )

    with tempfile.TemporaryDirectory() as tmp:
        root = Path(tmp)
        (root / "docs/ja").mkdir(parents=True)
        (root / "docs/en").mkdir(parents=True)
        (root / "docs/ja/stage-0.md").write_text("x")
        (root / "app/candidate-x").mkdir(parents=True)
        (root / "app/candidate-x/README.md").write_text("x")

        def errs(ja: str, en: str | None = None) -> list[str]:
            (root / "docs/ja/design-map.md").write_text(ja)
            (root / "docs/en/design-map.md").write_text(en if en is not None else ja)
            return run(root)

        good = page("ja")
        extra = "\n| 層 | 読む場所 |\n|---|---|\n| a | [x](https://example.test) |\n"
        extra_bad = "\n| 層 | 読む場所 |\n|---|---|\n| a | none |\n"
        cases = {
            "good page passes": (errs(good) == [], True),
            "empty cell fails": (bool(errs(page("ja", c2=""))), True),
            "column 3 without link fails": (bool(errs(page("ja", c3="none"))), True),
            "no-record statement passes": (
                errs(page("ja", c2="記録はありません")) == [],
                True,
            ),
            "JA and EN link drift fails": (
                bool(errs(good, page("en", c4="[n](https://x.test/b)"))),
                True,
            ),
            "missing route row fails": (
                bool(
                    errs(
                        good.replace(
                            "| R | [s](stage-0.md)", "| Z | [s](stage-0.md)", 1
                        )
                    )
                ),
                True,
            ),
        }
        cases["a later table with a link passes"] = (errs(good + extra) == [], True)
        cases["a later table row without a link fails"] = (
            bool(errs(good + extra_bad)),
            True,
        )
        (root / "docs/ja/stage-9-new.md").write_text("x")
        cases["a new stage document without a row fails"] = (bool(errs(good)), True)
        bad = [k for k, (got, want) in cases.items() if got != want]
    for k in cases:
        print(("FAIL " if k in bad else "ok   ") + k)
    return 1 if bad else 0


def main() -> int:
    ap = argparse.ArgumentParser(
        description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter
    )
    ap.add_argument(
        "--verify-siblings",
        metavar="DIR",
        help="check sibling links against local clones' origin/main",
    )
    ap.add_argument("--selftest", action="store_true")
    args = ap.parse_args()
    if args.selftest:
        return selftest()
    errors = run(ROOT)
    if args.verify_siblings:
        errors += verify_siblings(ROOT, Path(args.verify_siblings).expanduser())
    for e in errors:
        print(f"design-map: {e}", file=sys.stderr)
    if not errors:
        print("design-map: ok")
    return 1 if errors else 0


if __name__ == "__main__":
    sys.exit(main())
