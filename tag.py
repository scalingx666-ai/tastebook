"""Print a tag for a name."""
from __future__ import annotations

import argparse

TAG_BY_NAME = {"alice": "A"}
DEFAULT_TAG = "B"


def tag_for(name: str) -> str:
    return TAG_BY_NAME.get(name, DEFAULT_TAG)


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Print a tag for a name.")
    parser.add_argument("name")
    args = parser.parse_args(argv)
    print(tag_for(args.name))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
