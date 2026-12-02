"""Verify the translator and its command-line interface."""

import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

import yaml


ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from translator import ConfigError, translate


class TranslatorTests(unittest.TestCase):
    def test_signed_numbers_and_full_precision(self):
        self.assertEqual(yaml.safe_load(translate("+12.25")), 12.25)
        self.assertEqual(yaml.safe_load(translate("-0.50")), -0.5)
        self.assertEqual(yaml.safe_load(translate("0.0")), 0.0)
        exact = "12345678901234567890.01234567890123456789"
        self.assertEqual(translate(exact).splitlines()[0], exact)

    def test_unicode_and_escapes(self):
        self.assertEqual(yaml.safe_load(translate(r'"Да\n\"нет\""')),
                         'Да\n"нет"')
        self.assertEqual(yaml.safe_load(translate('""')), "")

    def test_comments_and_literal_markers(self):
        source = """*> before
        #| first line
        second line |# '( "*> #| |#" *> inside
        2.0 ) *> after"""
        self.assertEqual(yaml.safe_load(translate(source)),
                         ["*> #| |#", 2.0])

    def test_nested_and_empty_arrays(self):
        self.assertEqual(yaml.safe_load(translate("'(1.0 '() '(\"x\"))")),
                         [1.0, [], ["x"]])
        self.assertEqual(yaml.safe_load(translate("'()")), [])

    def test_constants_in_declarations_and_nested_arrays(self):
        source = """
        var a1 := +2.5;
        var B2 := '( @{a1} "x" );
        '( @{B2} '( @{B2} @{a1} ) )
        """
        result = translate(source)
        self.assertEqual(yaml.safe_load(result),
                         [[2.5, "x"], [[2.5, "x"], 2.5]])
        self.assertNotIn("&id", result)
        self.assertEqual(yaml.safe_load(translate('var X := "a"; @{X}')),
                         "a")

    def test_bad_syntax(self):
        cases = ("", "1", "'( 1.0", "var a := 1.0 @{a}",
                 "var _a := 1.0; @{a}", "1.0 2.0",
                 '"unclosed', '#| unclosed', r'"\q"', "@{1a}")
        for source in cases:
            with self.subTest(source=source):
                with self.assertRaisesRegex(ConfigError, "строка .*столбец"):
                    translate(source)

    def test_missing_and_duplicate_constants(self):
        for source in ("@{a}", "var a := @{b}; var b := 1.0; @{a}"):
            with self.subTest(source=source):
                with self.assertRaisesRegex(ConfigError, "не объявлена"):
                    translate(source)
        with self.assertRaisesRegex(ConfigError, "уже объявлена"):
            translate("var a := 1.0; var a := 2.0; @{a}")

    def test_constant_table_is_local_to_each_document(self):
        translate("var a := 1.0; @{a}")
        with self.assertRaises(ConfigError):
            translate("@{a}")


class CommandLineTests(unittest.TestCase):
    def run_cli(self, *args):
        return subprocess.run(
            [sys.executable, "-X", "utf8", str(ROOT / "src/main.py"), *args],
            capture_output=True, encoding="utf-8", check=False,
        )

    def test_three_examples(self):
        expected = {
            "greenhouse": ["Теплица", [22.5, 65.0], ["базилик", "мята"]],
            "audio": ["Подкаст", 48000.0, [["левый", -3.0],
                                          ["правый", -3.0]]],
            "warehouse": ["Склад", [["A1", 150.0], ["B2", 150.0]], []],
        }
        for name, result in expected.items():
            with self.subTest(name=name):
                path = ROOT / "examples" / f"{name}.cfg"
                process = self.run_cli("--input", str(path))
                self.assertEqual(process.returncode, 0, process.stderr)
                self.assertEqual(process.stderr, "")
                self.assertEqual(yaml.safe_load(process.stdout), result)

    def test_error_has_location_and_empty_stdout(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "bad.cfg"
            path.write_text("*> comment\n'( 1.0 invalid )", encoding="utf-8")
            process = self.run_cli("-i", str(path))
        self.assertEqual(process.returncode, 1)
        self.assertEqual(process.stdout, "")
        self.assertIn("строка 2, столбец 8", process.stderr)

    def test_missing_input_path(self):
        process = self.run_cli()
        self.assertEqual(process.returncode, 2)
        self.assertEqual(process.stdout, "")
        self.assertIn("--input", process.stderr)

    def test_missing_file(self):
        process = self.run_cli("-i", str(ROOT / "absent.cfg"))
        self.assertEqual(process.returncode, 1)
        self.assertEqual(process.stdout, "")
        self.assertIn("absent.cfg", process.stderr)


if __name__ == "__main__":
    unittest.main()

