"""Tests for every construction in the variant 27 language."""

import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

from src.config_language import ConfigError, evaluate, parse


class LanguageTests(unittest.TestCase):
    """Cover literals, nesting, definitions, and constant expressions."""

    def test_integer_literals(self) -> None:
        """Signed and unsigned integer literals are converted."""
        source = "(define positive 12); (define negative -7);"
        self.assertEqual(evaluate(parse(source)), {
            "positive": 12,
            "negative": -7,
        })

    def test_strings_and_nested_arrays(self) -> None:
        """Strings and arrays can be nested to arbitrary supported depth."""
        source = '(define data array("ready", 4, array(-2, "ok")));'
        expected = {"data": ["ready", 4, [-2, "ok"]]}
        self.assertEqual(evaluate(parse(source)), expected)

    def test_arithmetic_operations(self) -> None:
        """Addition, subtraction, multiplication, and power are evaluated."""
        source = (
            "(define base 2);"
            "(define sum ?{+ base 3});"
            "(define difference ?{- base 5});"
            "(define product ?{* base 4});"
            "(define power ?{pow base 3});"
        )
        expected = {
            "base": 2,
            "sum": 5,
            "difference": -3,
            "product": 8,
            "power": 8,
        }
        self.assertEqual(evaluate(parse(source)), expected)

    def test_pow_function_form(self) -> None:
        """The documented pow function form is accepted."""
        source = "(define result ?{pow(3, 2)});"
        self.assertEqual(evaluate(parse(source)), {"result": 9})

    def test_forward_reference(self) -> None:
        """Definitions may refer to a later definition."""
        source = "(define total ?{+ count 2}); (define count 5);"
        self.assertEqual(evaluate(parse(source)), {"total": 7, "count": 5})

    def test_unknown_reference(self) -> None:
        """Unknown constants produce a useful evaluation error."""
        with self.assertRaisesRegex(ConfigError, "unknown constant 'missing'"):
            evaluate(parse("(define result ?{+ missing 1});"))

    def test_cycle_detection(self) -> None:
        """Cyclic constant references are rejected."""
        source = "(define first ?{+ second 1}); (define second ?{+ first 1});"
        with self.assertRaisesRegex(ConfigError, "cyclic constant reference"):
            evaluate(parse(source))

    def test_duplicate_definition(self) -> None:
        """Duplicate names are rejected before evaluation."""
        source = "(define value 1); (define value 2);"
        with self.assertRaisesRegex(ConfigError, "defined more than once"):
            evaluate(parse(source))

    def test_syntax_error(self) -> None:
        """Malformed definitions are reported as syntax errors."""
        with self.assertRaisesRegex(ConfigError, "syntax error"):
            parse("(define broken array(1, 2);")

    def test_cli_reads_file_and_prints_json(self) -> None:
        """The command line interface reads an input file and prints JSON."""
        source = '(define title "Dashboard"); (define size 3);'
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "config.cfg"
            path.write_text(source, encoding="utf-8")
            command = [
                sys.executable,
                "-m",
                "src.cli",
                "--input",
                str(path),
            ]
            result = subprocess.run(
                command,
                check=False,
                capture_output=True,
                text=True,
            )
        self.assertEqual(result.returncode, 0)
        self.assertEqual(
            json.loads(result.stdout),
            {"title": "Dashboard", "size": 3},
        )
        self.assertEqual(result.stderr, "")


if __name__ == "__main__":
    unittest.main()
