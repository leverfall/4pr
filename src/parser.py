"""Синтаксический анализ и вычисление констант."""

import operator

from .lexer import ConfigError, tokenize


INTEGER_MIN = -(1 << 63)
INTEGER_MAX = (1 << 63) - 1
PRECEDENCE = {"+": 1, "-": 1, "*": 2, "/": 2}
OPERATORS = {"+": operator.add, "-": operator.sub, "*": operator.mul}


def checked_integer(number, token):
    """Проверить переносимый для TOML диапазон целых чисел."""
    if not INTEGER_MIN <= number <= INTEGER_MAX:
        raise ConfigError(token, "число вне 64-битного диапазона TOML")
    return number


def literal(token):
    """Преобразовать ограниченный по размеру числовой литерал."""
    if token.kind == "BINARY":
        digits, base, max_digits = token.text[2:], 2, 63
    else:
        digits, base, max_digits = token.text, 10, 19
    digits = digits.lstrip("0") or "0"
    if len(digits) > max_digits:
        raise ConfigError(token, "число вне 64-битного диапазона TOML")
    return checked_integer(int(digits, base), token)


def require_integer(value, token):
    """Отклонить массив в качестве арифметического операнда."""
    if not isinstance(value, int):
        raise ConfigError(token, "операция требует целых чисел")
    return value


def divide(left, right, token):
    """Разделить целые числа с округлением к нулю."""
    if right == 0:
        raise ConfigError(token, "деление на ноль")
    quotient = abs(left) // abs(right)
    return -quotient if (left < 0) != (right < 0) else quotient


def power(base, exponent, token):
    """Возвести в неотрицательную целую степень."""
    if exponent < 0:
        raise ConfigError(token, "pow() требует неотрицательную степень")
    if abs(base) > 1 and exponent > INTEGER_MAX.bit_length():
        raise ConfigError(token, "результат pow() вне диапазона TOML")
    return checked_integer(pow(base, exponent), token)


class Parser:
    """Разобрать объявления и вычислить их в порядке следования."""

    def __init__(self, source):
        self.tokens = iter(tokenize(source))
        self.current = next(self.tokens)
        self.constants = {}

    def take(self):
        """Считать текущую лексему."""
        token = self.current
        if token.kind != "EOF":
            self.current = next(self.tokens)
        return token

    def accept(self, text):
        """Считать лексему, если её текст совпадает."""
        if self.current.text == text:
            return self.take()
        return None

    def expect(self, text):
        """Считать обязательную лексему."""
        token = self.accept(text)
        if token is None:
            raise ConfigError(self.current, f"ожидалось {text!r}")
        return token

    def parse(self):
        """Считать все объявления до конца файла."""
        while self.current.kind != "EOF":
            self.expect("def")
            if self.current.kind != "NAME":
                raise ConfigError(self.current, "ожидалось имя константы")
            name = self.take()
            if name.text in self.constants:
                raise ConfigError(name, f"повторное объявление {name.text!r}")
            self.expect(":=")
            self.constants[name.text] = self.value()
        return self.constants

    def value(self):
        """Считать литерал, массив либо подстановку выражения."""
        token = self.current
        if token.kind == "BINARY":
            return literal(self.take())
        if self.accept("["):
            return self.array()
        if self.accept("${"):
            result = self.expression()
            self.expect("}")
            return result
        raise ConfigError(token, "ожидалось двоичное число, массив или ${...}")

    def array(self):
        """Считать элементы массива, включая вложенные значения."""
        if self.accept("]"):
            return ()
        items = [self.value()]
        while self.accept(","):
            items.append(self.value())
        self.expect("]")
        return tuple(items)

    def expression(self, minimum=1):
        """Вычислить инфиксное выражение с обычным приоритетом."""
        left = self.primary()
        while PRECEDENCE.get(self.current.text, 0) >= minimum:
            token = self.take()
            right = self.expression(PRECEDENCE[token.text] + 1)
            left = require_integer(left, token)
            right = require_integer(right, token)
            if token.text == "/":
                result = divide(left, right, token)
            else:
                result = OPERATORS[token.text](left, right)
            left = checked_integer(result, token)
        return left

    def primary(self):
        """Считать число, имя, вызов pow() или скобки."""
        token = self.current
        if token.kind in {"BINARY", "DECIMAL"}:
            return literal(self.take())
        if self.accept("("):
            result = self.expression()
            self.expect(")")
            return result
        if token.kind == "NAME":
            return self.named_operand(self.take())
        raise ConfigError(token, "ожидался операнд выражения")

    def named_operand(self, token):
        """Разрешить ссылку или вычислить вызов pow()."""
        if token.text == "pow" and self.accept("("):
            base = require_integer(self.expression(), token)
            self.expect(",")
            exponent = require_integer(self.expression(), token)
            self.expect(")")
            return power(base, exponent, token)
        if token.text not in self.constants:
            raise ConfigError(token, f"неизвестная константа {token.text!r}")
        return self.constants[token.text]


def parse(source):
    """Разобрать конфигурацию с диагностикой слишком глубокой вложенности."""
    parser = Parser(source)
    try:
        return parser.parse()
    except RecursionError as error:
        raise ConfigError(
            parser.current, "слишком глубокая вложенность"
        ) from error
