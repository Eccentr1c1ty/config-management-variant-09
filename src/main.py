"""Command-line entry point for the configuration translator."""

import argparse
import sys
from pathlib import Path

from translator import ConfigError, translate


def main():
    """Read the input file, write YAML and return a process status."""
    parser = argparse.ArgumentParser(description="Транслятор в YAML")
    parser.add_argument("-i", "--input", required=True, type=Path,
                        help="путь к файлу конфигурации в UTF-8")
    args = parser.parse_args()
    try:
        result = translate(args.input.read_text(encoding="utf-8-sig"))
    except (OSError, UnicodeError, ConfigError) as error:
        print(f"{args.input}: {error}", file=sys.stderr)
        return 1
    sys.stdout.write(result)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

