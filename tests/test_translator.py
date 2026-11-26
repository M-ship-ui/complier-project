"""Unit tests for all 5 stages of the TransLang Translator System."""

from __future__ import annotations

import contextlib
import io
import unittest
from pathlib import Path

from translator.errors import LexerError, ParserError, SemanticError
from translator.pipeline import translate_source

EXAMPLES_DIR = Path(__file__).resolve().parent.parent / "examples"


class TestTranslatorPipeline(unittest.TestCase):
    def test_arithmetic_precedence_and_constant_folding(self) -> None:
        src = "let x: int = 2 + 3 * 4;\nprint(x);"
        res = translate_source(src, target="python", optimize=True, execute=True)
        self.assertTrue(res.success, res.error)
        self.assertEqual(res.output, ["14"])
        self.assertIn("x = 14", res.optimized_ir_text)
        self.assertNotIn("2 +", res.optimized_ir_text)

    def test_recursive_fibonacci_and_python_parity(self) -> None:
        src = (EXAMPLES_DIR / "fibonacci.tl").read_text(encoding="utf-8")
        res = translate_source(src, target="python", optimize=True, execute=True)
        self.assertTrue(res.success, res.error)
        self.assertIn("fib( 8 ) = 21", res.output)

        # Execute generated Python code and compare stdout
        buf = io.StringIO()
        with contextlib.redirect_stdout(buf):
            exec(compile(res.generated_code, "<generated>", "exec"), {})
        py_lines = buf.getvalue().strip().splitlines()
        self.assertEqual(py_lines, res.output)

    def test_all_targets_emit_valid_structures(self) -> None:
        src = (EXAMPLES_DIR / "loops_and_logic.tl").read_text(encoding="utf-8")

        c_res = translate_source(src, target="c", execute=True)
        self.assertTrue(c_res.success)
        self.assertIn("#include <stdio.h>", c_res.generated_code)
        self.assertIn("int main(void)", c_res.generated_code)
        self.assertEqual(
            c_res.output,
            [
                "1 is odd",
                "2 is even",
                "3 is special prime",
                "4 is even",
                "5 is odd",
            ],
        )

        js_res = translate_source(src, target="javascript")
        self.assertTrue(js_res.success)
        self.assertIn("console.log(", js_res.generated_code)

        java_res = translate_source(src, target="java")
        self.assertTrue(java_res.success)
        self.assertIn("public class Main", java_res.generated_code)
        self.assertIn("System.out.println(", java_res.generated_code)

    def test_lexical_error_reporting(self) -> None:
        res = translate_source("let x: int = 5 @ 2;")
        self.assertFalse(res.success)
        self.assertIsInstance(res.error, LexerError)
        self.assertIn("Line 1", res.error.format())

    def test_syntax_error_reporting(self) -> None:
        res = translate_source("let x: int = 10")
        self.assertFalse(res.success)
        self.assertIsInstance(res.error, ParserError)

    def test_semantic_type_mismatch_and_undeclared(self) -> None:
        res1 = translate_source('let age: int = "hello";')
        self.assertFalse(res1.success)
        self.assertIsInstance(res1.error, SemanticError)

        res2 = translate_source("print(unknown_var);")
        self.assertFalse(res2.success)
        self.assertIsInstance(res2.error, SemanticError)

    def test_function_arity_and_return_type_checks(self) -> None:
        src_bad_arity = "fn add(a: int, b: int) -> int { return a + b; }\nprint(add(1));"
        res = translate_source(src_bad_arity)
        self.assertFalse(res.success)
        self.assertIsInstance(res.error, SemanticError)
        self.assertIn("expects 2 argument(s)", res.error.message)

        src_bad_ret = 'fn f() -> int { return "bad"; }'
        res2 = translate_source(src_bad_ret)
        self.assertFalse(res2.success)
        self.assertIsInstance(res2.error, SemanticError)


if __name__ == "__main__":
    unittest.main()
