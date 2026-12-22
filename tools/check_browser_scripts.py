"""Check browser scripts after applying each supported interface language."""

from pathlib import Path
import subprocess

from build_portable import translate


ROOT = Path(__file__).resolve().parents[1] / "src"


def main():
    for path in sorted((ROOT / "server").glob("*.js")):
        source = path.read_text(encoding="utf-8")
        for locale in ("en", "ru"):
            print(path.name, locale, flush=True)
            subprocess.run(["node", "--check"], input=translate(source, locale).encode("utf-8"),
                           check=True)
    for path in sorted((ROOT / "portable").glob("*.js")):
        print(path.name, flush=True)
        subprocess.run(["node", "--check", str(path)], check=True)


if __name__ == "__main__":
    main()
