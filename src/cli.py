"""Command-line interface for the variant 27 converter."""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path
from typing import Optional, Sequence

from .config_language import ConfigError, evaluate, parse


def _build_parser() -> argparse.ArgumentParser:
    """Create the command-line argument parser."""
    parser = argparse.ArgumentParser(
        description="Convert variant 27 configuration text to JSON."
    )
    parser.add_argument(
        "-i",
        "--input",
        required=True,
        type=Path,
        help="path to the input configuration file",
    )
    return parser


def main(argv: Optional[Sequence[str]] = None) -> int:
    """Read a source file, convert it, and print JSON to standard output."""
    arguments = _build_parser().parse_args(argv)
    try:
        source = arguments.input.read_text(encoding="utf-8")
    except OSError as error:
        print(f"input error: {error}", file=sys.stderr)
        return 2
    try:
        result = evaluate(parse(source))
    except ConfigError as error:
        print(str(error), file=sys.stderr)
        return 2
    print(json.dumps(result, ensure_ascii=False, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
