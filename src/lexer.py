"""Лексический анализ учебного конфигурационного языка."""

from dataclasses import dataclass
import re


TOKEN_PATTERN = re.compile(
    r"(?P<COMMENT>--[^\r\n]*)"
    r"|(?P<NEWLINE>\r\n|\r|\n)"
    r"|(?P<SPACE>[^\S\r\n]+)"
    r"|(?P<OPEN_EXPR>\$\{)"
    r"|(?P<ASSIGN>:=)"
    r"|(?P<BINARY>0[bB][01]+\b)"
    r"|(?P<DECIMAL>[0-9]+\b)"
    r"|(?P<NAME>[a-zA-Z][_a-zA-Z0-9]*)"
    r"|(?P<SYMBOL>[\[\](){},+*/-])"
    r"|(?P<INVALID>.)"
)


@dataclass(frozen=True)
class Token:
    """Лексема и её положение в исходном тексте."""

    kind: str
    text: str
    line: int
    column: int


class ConfigError(ValueError):
    """Диагностика с координатами исходной конструкции."""

    def __init__(self, token, message):
        super().__init__(
            f"строка {token.line}, столбец {token.column}: {message}"
        )


def tokenize(source):
    """Сформировать лексемы, пропуская пробелы и комментарии."""
    line = 1
    line_start = 0
    for match in TOKEN_PATTERN.finditer(source):
        kind = match.lastgroup
        if kind == "NEWLINE":
            line += 1
            line_start = match.end()
        elif kind not in {"SPACE", "COMMENT"}:
            token = Token(
                kind, match.group(), line, match.start() - line_start + 1
            )
            if kind == "INVALID":
                raise ConfigError(token, f"недопустимый символ {token.text!r}")
            yield token
    yield Token("EOF", "", line, len(source) - line_start + 1)
