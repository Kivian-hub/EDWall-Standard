"""Check relative links and embedded images in the release documentation."""

from pathlib import Path
import re

root = Path(__file__).resolve().parents[1]
targets = re.compile(r'\]\(([^)]+)\)|(?:src|srcset|href)="([^"]+)"')
missing = []
for document in sorted(root.rglob("*.md")):
    if ".local" in document.parts:
        continue
    for markdown, html in targets.findall(document.read_text(encoding="utf-8")):
        target = (markdown or html).split("#", 1)[0]
        if not target or target.startswith(("http://", "https://")):
            continue
        path = (document.parent / target).resolve()
        if not path.is_relative_to(root) or not path.is_file():
            missing.append(f"{document.relative_to(root)} -> {target}")

if missing:
    raise SystemExit("\n".join(missing))
print("Documentation links and images verified.")
