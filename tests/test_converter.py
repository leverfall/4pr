"""Проверки конструкций варианта 16 и интерфейса CLI."""

from pathlib import Path
import subprocess
import sys
import tempfile
import tomllib
import unittest

from src.compiler import compile_config
from src.lexer import ConfigError


ROOT = Path(__file__).resolve().parents[1]
EXAMPLES = {
    "network": {
        "base_port": 8000,
        "ports": [8000, 8001, 8002],
        "timeout_seconds": 10,
        "retry_delays": [20, 30],
    },
    "greenhouse": {
        "baseline": 20,
        "temperature_bands": [[18, 22], [23, 25]],
        "samples_per_hour": 12,
    },
    "audio": {
        "channels": 2,
        "bit_depth": 16,
        "frame_lengths": [256, 512, 1024],
        "bytes_per_sample": 4,
    },
}


class SyntaxTests(unittest.TestCase):
    """Проверки литералов, массивов, объявлений и диагностики."""

    def test_comments_names_binary_and_arrays(self):
        """Обработать обе формы префикса, вложенность и комментарии."""
        source = """-- начало
def Values_2 := [0b0001, -- первый элемент
                 [0B10, [], ${0b11 + 1}]]
def copy := ${Values_2}
-- конец"""
        expected = [1, [2, [], 4]]
        self.assertEqual(
            tomllib.loads(compile_config(source)),
            {"Values_2": expected, "copy": expected},
        )

    def test_empty_configuration(self):
        """Файл только с комментариями выводит пустой TOML."""
        self.assertEqual(compile_config("-- комментарий\r\n"), "")

    def test_arithmetic(self):
        """Все операции, приоритет, ассоциативность и вложенный pow()."""
        source = """def n := 0b11
def precedence := ${n + 2 * 4}
def grouped := ${(n + 2) * 4}
def subtract := ${9 - 5 - 2}
def divide := ${(0 - 7) / 2}
def powers := ${pow(2, pow(2, n - 1))}
def minimum := ${0 - 9223372036854775807 - 1}"""
        self.assertEqual(
            tomllib.loads(compile_config(source)),
            {
                "n": 3,
                "precedence": 11,
                "grouped": 20,
                "subtract": 2,
                "divide": -3,
                "powers": 16,
                "minimum": -(1 << 63),
            },
        )

    def test_errors(self):
        """Некорректные конструкции завершаются диагностикой."""
        cases = {
            "def a := 0b102": "строка 1, столбец 10",
            "def a := 0b": "недопустимый символ",
            "def _a := 0b1": "недопустимый символ",
            "def a := 1": "двоичное число",
            "def a = 0b1": "недопустимый символ",
            "def a := [0b1,]": "двоичное число",
            "def a := [0b1": r"ожидалось '\]'",
            "def a := ${1 + }": "операнд",
            "def a := ${1 + 1": "ожидалось",
            "def a := ${unknown}": "неизвестная константа",
            "def a := 0b1 def a := 0b0": "повторное объявление",
            "def a := ${5 / (3 - 3)}": "деление на ноль",
            "def a := ${pow(2, 0 - 1)}": "неотрицательную степень",
            "def a := ${pow(2, 1000000000)}": "вне диапазона",
            "def a := [] def b := ${a + 1}": "требует целых чисел",
            "def a := ${9223372036854775807 + 1}": "64-битного",
        }
        for source, message in cases.items():
            with self.subTest(source=source):
                with self.assertRaisesRegex(ConfigError, message):
                    compile_config(source)


class CliTests(unittest.TestCase):
    """Проверки реального интерфейса и выходного TOML."""

    def invoke(self, path):
        """Запустить CLI для входного файла."""
        return subprocess.run(
            [sys.executable, "-X", "utf8", "-m", "src", "-i", str(path)],
            cwd=ROOT,
            capture_output=True,
            encoding="utf-8",
            check=False,
        )

    def test_all_examples(self):
        """Все примеры транслируются в TOML с ожидаемыми значениями."""
        for name, expected in EXAMPLES.items():
            with self.subTest(example=name):
                result = self.invoke(ROOT / "examples" / f"{name}.cfg")
                self.assertEqual(result.returncode, 0, result.stderr)
                self.assertEqual(result.stderr, "")
                self.assertEqual(tomllib.loads(result.stdout), expected)

    def test_cli_error(self):
        """При ошибке ничего не выводится в stdout."""
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "broken.cfg"
            path.write_text("def a := 0b1\ndef b := [0b10, ]", encoding="utf-8")
            result = self.invoke(path)
        self.assertEqual(result.returncode, 1)
        self.assertEqual(result.stdout, "")
        self.assertIn("строка 2, столбец 17", result.stderr)

    def test_missing_file(self):
        """Ошибка открытия файла также завершает CLI кодом 1."""
        with tempfile.TemporaryDirectory() as directory:
            result = self.invoke(Path(directory) / "missing.cfg")
        self.assertEqual(result.returncode, 1)
        self.assertEqual(result.stdout, "")
        self.assertIn("missing.cfg", result.stderr)
