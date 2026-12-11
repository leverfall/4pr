"""Интерфейс командной строки конвертера."""

import argparse
from pathlib import Path
import sys

from .compiler import compile_config
from .lexer import ConfigError


def main():
    """Прочитать файл и вывести TOML или диагностику."""
    parser = argparse.ArgumentParser(description="Конвертер в TOML, вариант 16")
    parser.add_argument(
        "-i", "--input", required=True, type=Path, help="входной файл"
    )
    args = parser.parse_args()
    try:
        source = args.input.read_text(encoding="utf-8-sig")
        result = compile_config(source)
    except (OSError, UnicodeError, ConfigError) as error:
        parser.exit(1, f"{args.input}: {error}\n")
    sys.stdout.write(result)


if __name__ == "__main__":
    main()
