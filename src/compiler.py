"""Преобразование значений учебного языка в TOML."""

from .parser import parse


def format_value(value):
    """Преобразовать целое или вложенный массив в TOML."""
    if isinstance(value, int):
        return str(value)
    return "[" + ", ".join(map(format_value, value)) + "]"


def compile_config(source):
    """Разобрать исходный текст и вывести объявления как ключи TOML."""
    return "".join(
        f"{name} = {format_value(value)}\n"
        for name, value in parse(source).items()
    )
