"""Check tracked text for likely credentials without displaying their values."""
from pathlib import Path
import re
import subprocess

ROOT = Path(__file__).resolve().parents[1]
PATTERNS = [
    ("private-key", re.compile(r"-----BEGIN (?:[A-Z0-9 ]+ )?PRIVATE KEY-----")),
    ("github-token", re.compile(r"\b(?:gh[pousr]_[A-Za-z0-9]{36,}|github_pat_[A-Za-z0-9_]{20,})\b")),
    ("aws-access-key", re.compile(r"\b(?:AKIA|ASIA)[0-9A-Z]{16}\b")),
    ("google-api-key", re.compile(r"\bAIza[0-9A-Za-z_-]{35}\b")),
    ("slack-token", re.compile(r"\bxox[baprs]-[A-Za-z0-9-]{20,}\b")),
    ("stripe-secret", re.compile(r"\b(?:sk|rk)_(?:live|test)_[A-Za-z0-9]{16,}\b")),
    ("generic-api-secret", re.compile(r"(?i)\b(?:api[_-]?key|client[_-]?secret|auth[_-]?token|access[_-]?token|secret[_-]?key)\s*[:=]\s*[\"'][^\"'\s]{16,}[\"']")),
]


def main():
    names = subprocess.check_output(["git", "ls-files", "-z"], cwd=ROOT)
    failures = 0
    for name in names.decode("utf-8").split(chr(0)):
        if not name:
            continue
        path = ROOT / name
        if path.is_symlink():
            continue
        data = path.read_bytes()
        if bytes(1) in data[:8192]:
            continue
        for number, line in enumerate(data.decode("utf-8", "replace").splitlines(), 1):
            for label, pattern in PATTERNS:
                if pattern.search(line):
                    print(f"{name}:{number} [{label}]")
                    failures += 1
    print(f"Potential credentials found: {failures}")
    return int(bool(failures))


if __name__ == "__main__":
    raise SystemExit(main())
