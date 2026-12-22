"""Check local GitHub document links, heading fragments and embedded images offline."""

from argparse import ArgumentParser
from functools import cache
from pathlib import Path
import re
from urllib.parse import unquote, urlsplit

ROOT = Path(__file__).resolve().parents[1]
LINK = re.compile(r'\]\(([^)]+)\)|(?:src|srcset|href)="([^"]+)"')
SKIP = {".git", ".local", ".venv", "venv", "node_modules", "artifacts", "dist", "build"}


@cache
def anchors(path):
    """Handle the simple headings and explicit anchors used by these guides."""
    text = path.read_text(encoding="utf-8")
    ids = set(re.findall(r'<a\b[^>]*\b(?:id|name)="([^"]+)"', text))
    for heading in re.findall(r"^#{1,6} +(.+)$", text, re.MULTILINE):
        slug = re.sub(r"[^\w -]", "", heading.strip().lower()).replace(" ", "-")
        ids.add(slug)
    return ids


def check(root=ROOT):
    errors = []
    count = 0
    for folder, directories, files in root.walk():
        directories[:] = sorted(set(directories) - SKIP)
        for filename in sorted(files):
            if not filename.endswith(".md"):
                continue
            document = folder / filename
            for markdown, html in LINK.findall(document.read_text(encoding="utf-8")):
                target = markdown or html
                link = urlsplit(target)
                if link.scheme in {"https", "http", "mailto"}:
                    continue
                path = (document.parent / unquote(link.path)).resolve() if link.path else document
                count += 1
                if not path.is_relative_to(root) or not path.is_file():
                    errors.append(f"{document.relative_to(root)} -> missing file {target}")
                elif link.fragment and path.suffix == ".md" and unquote(link.fragment) not in anchors(path):
                    errors.append(f"{document.relative_to(root)} -> missing section {target}")
    if errors:
        raise SystemExit("\n".join(errors))
    print(f"Verified {count} local links, sections and images.")


if __name__ == "__main__":
    parser = ArgumentParser(description=__doc__)
    parser.add_argument("root", type=Path, nargs="?", default=ROOT)
    options = parser.parse_args()
    check(options.root.resolve(strict=True))
