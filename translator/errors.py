"""Structured compiler error types with line/column source formatting."""

from __future__ import annotations


class TranslatorError(Exception):
    """Base error for all stages of the Programming Language Translator."""

    stage: str = "Compiler"

    def __init__(
        self,
        message: str,
        line: int = 1,
        column: int = 1,
        source: str = "",
    ) -> None:
        self.message = message
        self.line = line
        self.column = column
        self.source = source
        super().__init__(self.format())

    def format(self) -> str:
        header = f"[{self.stage} Error] Line {self.line}, Col {self.column}: {self.message}"
        if not self.source:
            return header
        lines = self.source.splitlines()
        if 1 <= self.line <= len(lines):
            src_line = lines[self.line - 1]
            caret_pad = " " * max(self.column - 1, 0)
            return f"{header}\n  {self.line:4d} | {src_line}\n       | {caret_pad}^"
        return header

    def to_dict(self) -> dict[str, object]:
        return {
            "stage": self.stage,
            "message": self.message,
            "line": self.line,
            "column": self.column,
            "formatted": self.format(),
        }


class LexerError(TranslatorError):
    stage = "Lexical"


class ParserError(TranslatorError):
    stage = "Syntax"


class SemanticError(TranslatorError):
    stage = "Semantic"


class VMRuntimeError(TranslatorError):
    stage = "Runtime"
