"""Compare research records with the catalog or list upstream releases for review."""

import argparse
import csv
import json
import sqlite3
import subprocess
import sys
from collections import defaultdict
from contextlib import closing, nullcontext
from datetime import date
from pathlib import Path
from urllib.parse import urlsplit

from markdown_it import MarkdownIt
from markdown_it.tree import SyntaxTreeNode

from build import REQUIRED_TABLES, ROOT, plain
import publisher_channels


def repository(url):
    parts = urlsplit(url or "")
    path = parts.path.strip("/").split("/")
    if parts.hostname == "github.com" and len(path) >= 2:
        return "https://github.com/" + "/".join(path[:2]).removesuffix(".git").lower()
    return (url or "").rstrip("/")


def catalog(source):
    tree = SyntaxTreeNode(MarkdownIt("commonmark").enable("table").parse(source))
    rows = defaultdict(list)
    section = ""
    for node in tree.children:
        if node.type == "heading" and node.tag == "h2":
            section = plain(node)
        if node.type != "table" or section not in REQUIRED_TABLES:
            continue
        head, body = node.children
        if plain(head.children[0].children[0]) != "Project":
            continue
        for row in body.children:
            project = row.children[0]
            url = next(n.attrGet("href") for n in project.walk() if n.type == "link")
            checked = date.fromisoformat(plain(row.children[-1]))
            rows[repository(url)].append((plain(project), section, checked.isoformat()))
    return rows


def align(rows, database, writer):
    writer.writerow(["stream", "record", "subject", "repository", "repository_role", "match",
                     "catalog_rows", "scope", "operation", "evidence", "finding", "input", "pointer"])
    with closing(sqlite3.connect(database.resolve().as_uri() + "?mode=ro", uri=True)) as db:
        records = db.execute("""
            SELECT stream, local_id, label, repo, repo_role, scope, operation, evidence,
                   finding, input, pointer FROM records ORDER BY stream, local_id
        """)
        for stream, record, subject, repo, role, *evidence in records:
            matches = rows.get(repository(repo), [])
            match = "matched URL" if matches else "unmatched URL"
            if not repo:
                match = "no URL"
            labels = sorted({f"{name} ({section})" for name, section, _ in matches})
            writer.writerow([stream, record, subject, repo, role, match, " / ".join(labels), *evidence])


def releases(rows, writer, state=None, publishers_only=False):
    writer.writerow(["repository", "oldest_row_check", "status", "tag", "published", "url"])
    success = True
    for repo, entries in sorted(rows.items()):
        checked = min(entry[2] for entry in entries)
        mapped = repo in publisher_channels.CHANNELS
        if mapped and not publisher_channels.compare(repo, checked, writer, state):
            success = False
        if publishers_only:
            continue
        if not repo.startswith("https://github.com/"):
            if not mapped:
                writer.writerow([repo, checked, "check upstream manually", "", "", repo])
            continue
        slug = repo.removeprefix("https://github.com/")
        # Include backports and prereleases. GitHub's latest release can omit both.
        result = subprocess.run(
            ["gh", "api", "--paginate", f"repos/{slug}/releases?per_page=100", "--jq",
             '.[] | select(.draft == false) | {tag_name,published_at,prerelease,html_url} | @json'],
            capture_output=True, text=True)
        if result.returncode:
            print(f"{repo}: {result.stderr.strip()}", file=sys.stderr)
            writer.writerow([repo, checked, "lookup failed", "", "", repo])
            success = False
            continue
        published = [json.loads(line) for line in result.stdout.splitlines()]
        recent = [item for item in published if item["published_at"][:10] >= checked]
        for item in sorted(recent, key=lambda r: r["published_at"]):
            kind = "prerelease" if item["prerelease"] else "release"
            writer.writerow([repo, checked, kind, item["tag_name"], item["published_at"], item["html_url"]])
        if published and not recent:
            writer.writerow([repo, checked, "no releases since check", "", "", repo])
        if not published and not mapped:
            tags = subprocess.run(
                ["gh", "api", f"repos/{slug}/tags?per_page=1", "--jq", ".[0].name // empty"],
                capture_output=True, text=True)
            if tags.returncode:
                print(f"{repo}: {tags.stderr.strip()}", file=sys.stderr)
                writer.writerow([repo, checked, "tag lookup failed", "", "", repo])
                success = False
            else:
                writer.writerow([repo, checked, "no GitHub releases; check tags or registry",
                                 tags.stdout.strip(), "", repo + "/tags"])
    return success


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--readme", type=Path, default=ROOT / "README.md")
    commands = parser.add_subparsers(dest="command", required=True)
    commands.add_parser("align", help="match research repository URLs to catalog rows").add_argument(
        "database", type=Path, help="path to the research integration/map.sqlite")
    release = commands.add_parser("releases", help="check GitHub releases and publisher indexes")
    release.add_argument("--publisher-state", type=Path, help="create or update a local publisher version baseline")
    release.add_argument("--publishers-only", action="store_true", help="skip GitHub and check mapped channels only")
    args = parser.parse_args()
    if args.command == "releases" and args.publishers_only and not args.publisher_state:
        parser.error("--publishers-only requires --publisher-state")
    rows = catalog(args.readme.read_text(encoding="utf-8"))
    if not rows:
        parser.error("no catalog rows found")
    writer = csv.writer(sys.stdout, lineterminator="\n")
    if args.command == "align":
        align(rows, args.database, writer)
    else:
        context = publisher_channels.publisher_state(args.publisher_state) if args.publisher_state else nullcontext()
        with context as state:
            previous = dict(state or {})
            success = releases(rows, writer, state, args.publishers_only)
            if not success and state is not None:
                # Keep first observations, but report additions to existing baselines again on retry.
                state.update(previous)
        if not success:
            sys.exit(1)


if __name__ == "__main__":
    main()
