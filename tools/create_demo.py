"""Create a standalone synthetic demo project folder for Portable, Desktop, or Server."""

import argparse
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from src.adapters.projects import ProjectStore
from src.demo import sample_plant


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", required=True, type=Path, help="Target folder for the .soma.sqlite demo project")
    args = parser.parse_args()
    target = args.output.resolve()
    target.mkdir(parents=True, exist_ok=True)
    store = ProjectStore(target)
    project = sample_plant(store)
    print(f"Created {project.name} ({project.code}) -> {store.path(project.id)}")


if __name__ == "__main__":
    main()
