"""Build a self-contained GitHub Pages site from the root README."""

import re
import shutil
from collections import defaultdict
from dataclasses import dataclass
from datetime import date
from html import escape
from pathlib import Path
from string import Template
from urllib.parse import urljoin

from markdown_it import MarkdownIt
from markdown_it.tree import SyntaxTreeNode

WEB = Path(__file__).resolve().parent
ROOT = WEB.parent
REPO = "https://github.com/alpha-omega-security/awesome-post-quantum-support"
RECORD_COLUMNS = ("Project", "Language / ecosystem", "First supporting release")
REQUIRED_TABLES = {
    "Libraries and runtimes", "Protocol integrations", "Verification tools", "Additional algorithms"
}
RELEASE_VERSION = re.compile(
    r"^(?:Since(?: stable)?\s+)?(?:(?:\.NET|Go|JDK)\s+)?v?"
    r"(?P<number>[0-9]+(?:\.[0-9]+)*)(?:p(?P<patch>[0-9]+))?"
    r"(?:-(?P<prerelease>[0-9A-Za-z-]+(?:\.[0-9A-Za-z-]+)*))?"
    r"(?:\+[0-9A-Za-z-]+(?:\.[0-9A-Za-z-]+)*)?(?=$|[\s;,])"
)


@dataclass(frozen=True)
class ReleaseRecord:
    collection: str
    section: str
    languages: list[str]
    ecosystem: str
    release: str
    release_text: str
    evidence: str


def release_order(text):
    # Only the leading milestone represents the first supporting release.
    match = RELEASE_VERSION.match(text.strip())
    if not match:
        return ()
    numbers = [int(part) for part in match["number"].split(".")]
    while len(numbers) > 1 and numbers[-1] == 0:
        numbers.pop()
    prerelease = match["prerelease"]
    identifiers = tuple(
        (0, int(part)) if part.isdecimal() else (1, part)
        for part in prerelease.split(".")
    ) if prerelease else ()
    return tuple(numbers), not prerelease, int(match["patch"] or 0), identifiers


def render_record(label, record, grouped):
    if grouped:
        identity = (f'<span class="project-name sr">{escape(label)}</span> '
                    f'<strong>{escape(record.collection)}</strong>')
        collection_note = ""
    else:
        identity = f'<strong class="project-name">{escape(label)}</strong>'
        collection_note = f'<p class="record-collection">{escape(record.collection)}</p>'
    return (
        f'<details class="record" data-section="{record.section}" data-languages="{escape("|".join(record.languages))}">'
        f'<summary><span class="record-meta">{identity}'
        f'<span class="ecosystem">{escape(record.ecosystem)}</span></span>'
        f'<span class="release">{record.release}</span>'
        '<span class="toggle" aria-hidden="true"></span></summary>'
        f'<div class="evidence">{collection_note}{record.evidence}</div></details>'
    )


def render_project(label, records):
    if len(records) == 1:
        return render_record(label, records[0], grouped=False)
    ordered = sorted(records, key=lambda record: release_order(record.release_text), reverse=True)
    return (
        f'<details class="project-group"><summary><strong class="project-name">{escape(label)}</strong>'
        f'<span class="record-count">{len(records)} release records</span>'
        '<span class="toggle" aria-hidden="true"></span></summary>'
        f'{"".join(render_record(label, record, grouped=True) for record in ordered)}</details>'
    )


def plain(node):
    if node.type in ("text", "code_inline"):
        return node.content
    if node.type in ("hardbreak", "softbreak"):
        return " "
    return "".join(plain(child) for child in node.children)


def slug(text):
    return re.sub(r"[^\w-]+", "-", text.casefold()).strip("-")


def build_page(source):
    md = MarkdownIt("commonmark", {"html": False}).enable("table")
    tree = SyntaxTreeNode(md.parse(source))
    lines = source.splitlines()
    for node in tree.walk():
        if node.type == "link":
            href = node.attrGet("href")
            if not href.startswith("#"):
                node.nester_tokens.opening.attrSet("href", urljoin(f"{REPO}/blob/main/", href))

    def render(node):
        return md.renderer.render(node.to_tokens(), md.options, {})

    sections = defaultdict(list)
    section = ""
    for node in tree.children:
        if node.type == "heading" and node.tag == "h2":
            section = plain(node)
        else:
            sections[section].append(node)

    intro = sections.pop("")
    title = plain(next(n for n in intro if n.type == "heading" and n.tag == "h1"))
    notice = ""
    description = ""
    reviewed = None
    for node in intro:
        if node.type != "paragraph":
            continue
        text = plain(node)
        if text.startswith("PRE-RELEASE:"):
            notice = f'<aside class="notice"><span aria-hidden="true">!</span>{render(node)}</aside>'
        elif text.startswith("Last catalog review:"):
            match = re.match(r"Last catalog review: (\d{4}-\d{2}-\d{2})", text)
            if match:
                reviewed = date.fromisoformat(match[1])
        elif not description:
            description = render(node)
    if not description or not reviewed:
        raise ValueError("README needs an introduction and 'Last catalog review: YYYY-MM-DD'.")

    categories = {}
    projects = defaultdict(list)
    languages = set()
    collections = []
    reference = []
    for name, nodes in sections.items():
        key = slug(name)
        record_count = 0
        prose = []
        for node in nodes:
            if node.type != "table":
                prose.append(render(node))
                continue
            head, *rest = node.children
            headers = [plain(cell) for cell in head.children[0].children]
            if headers[0] != "Project":
                prose.append(render(node))
                continue
            if (tuple(headers[:3]) != RECORD_COLUMNS or headers[-2:] != ["Primary sources", "Checked"]
                    or len(headers) < 6 or len(set(headers)) != len(headers) or not rest):
                raise ValueError(f"{name}: invalid or empty project table")
            for row in rest[0].children:
                # CommonMark silently pads/truncates ragged rows. Do not publish lost evidence.
                line = row.map[0]
                fields = re.split(r"(?<!\\)\|", lines[line].strip().strip("|"))
                if len(fields) != len(headers) or not all(f.strip() for f in fields):
                    raise ValueError(f"README.md:{line + 1}: expected {len(headers)} nonempty cells")
                cells = row.children
                project, ecosystem, release = cells[:3]
                label = plain(project)
                ecosystem_name = plain(ecosystem)
                language_list = [s.strip() for s in ecosystem_name.partition("/")[0].split(",")]
                languages.update(language_list)
                checked = date.fromisoformat(plain(cells[-1]))
                if not any(n.type == "link" for n in cells[-2].walk()):
                    raise ValueError(f"README.md:{line + 1}: missing upstream source link")
                details = []
                for heading, cell in zip(headers[3:-2], cells[3:-2]):
                    value = plain(cell)
                    # Negative/unknown cells retain their meaning without becoming algorithm hits.
                    index_label = not (value == "—" or value.startswith(("Not established", "See ")))
                    details.append(f'<div><dt data-index="{int(index_label)}">{escape(heading)}</dt>'
                                   f'<dd>{render(cell.children[0])}</dd></div>')
                evidence = (
                    f'<dl>{"".join(details)}</dl>'
                    f'<div class="source-block"><h4>Primary sources</h4>{render(cells[-2].children[0])}</div>'
                    f'<div class="record-foot"><span>Project: {render(project.children[0])}</span>'
                    f'<span>Checked <time>{checked.isoformat()}</time></span></div>'
                )
                projects[label].append(ReleaseRecord(
                    collection=name, section=key, languages=language_list, ecosystem=ecosystem_name,
                    release=render(release.children[0]), release_text=plain(release), evidence=evidence,
                ))
                record_count += 1
        if record_count:
            categories[name] = record_count
            collections.append(f'<section class="collection-note" id="{key}"><h3>{escape(name)}</h3>'
                               f'{"".join(prose)}</section>')
        else:
            reference.append(f'<details class="guide" id="{key}"><summary>{escape(name)}'
                             '<span class="toggle" aria-hidden="true"></span></summary>'
                             f'<div class="prose">{"".join(prose)}</div></details>')

    missing = REQUIRED_TABLES - categories.keys()
    if missing:
        raise ValueError("Missing project table(s): " + ", ".join(sorted(missing)))
    total = sum(categories.values())
    buttons = "".join(f'<button type="button" data-section="{slug(name)}" aria-pressed="false">'
                      f'{escape(name)} <span>{count}</span></button>' for name, count in categories.items())
    options = "".join(f'<option>{escape(lang)}</option>' for lang in sorted(languages, key=str.casefold))
    project_groups = [render_project(label, projects[label]) for label in sorted(projects, key=str.casefold)]
    return Template((WEB / "index.html").read_text("utf-8")).substitute(
        title=escape(title), repo=REPO, intro=description, notice=notice, total=total,
        projects=len(projects), sections=len(categories), date_iso=reviewed.isoformat(),
        date_label=f"{reviewed:%b} {reviewed.day}, {reviewed.year}", buttons=buttons,
        languages=options, collections="\n".join(collections), groups="\n".join(project_groups),
        reference="\n".join(reference))


if __name__ == "__main__":
    page = build_page((ROOT / "README.md").read_text("utf-8"))
    out = ROOT / "dist"
    out.mkdir(exist_ok=True)
    (out / "index.html").write_text(page, encoding="utf-8")
    shutil.copytree(WEB / "assets", out / "assets", dirs_exist_ok=True)
    print(f"Built {out / 'index.html'}")
