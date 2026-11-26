"""End-to-end compiler & translation pipeline orchestration."""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Optional

from .ast_nodes import format_ast
from .codegen import CodeGenerator
from .errors import TranslatorError
from .ir import IRGenerator, format_ir, optimize_ir
from .lexer import Lexer
from .parser import Parser
from .semantic import SemanticAnalyzer, Symbol
from .tokens import Token
from .vm import TACVirtualMachine


@dataclass
class TranslationResult:
    success: bool
    target: str
    tokens: list[Token] = field(default_factory=list)
    ast_text: str = ""
    symbols: list[Symbol] = field(default_factory=list)
    raw_ir_text: str = ""
    optimized_ir_text: str = ""
    generated_code: str = ""
    output: list[str] = field(default_factory=list)
    error: Optional[TranslatorError] = None

    def to_dict(self) -> dict[str, object]:
        return {
            "success": self.success,
            "target": self.target,
            "tokens": [t.to_dict() for t in self.tokens if t.type.name != "EOF"],
            "ast_text": self.ast_text,
            "symbols": [s.to_dict() for s in self.symbols],
            "raw_ir_text": self.raw_ir_text,
            "optimized_ir_text": self.optimized_ir_text,
            "generated_code": self.generated_code,
            "output": self.output,
            "error": self.error.to_dict() if self.error else None,
        }


def translate_source(
    source: str,
    target: str = "python",
    optimize: bool = True,
    execute: bool = False,
) -> TranslationResult:
    """Run Lexer -> Parser -> Semantic -> IR -> Codegen (and optional TAC VM)."""
    tokens: list[Token] = []
    ast_text = ""
    symbols: list[Symbol] = []
    raw_ir_text = ""
    optimized_ir_text = ""
    generated_code = ""
    output: list[str] = []

    try:
        tokens = Lexer(source).tokenize()
        program = Parser(tokens, source).parse()
        ast_text = format_ast(program)

        symbols, expr_types = SemanticAnalyzer(source).analyze(program)

        raw_ir = IRGenerator().generate(program)
        raw_ir_text = format_ir(raw_ir)

        final_ir = optimize_ir(raw_ir) if optimize else raw_ir
        optimized_ir_text = format_ir(final_ir)

        generated_code = CodeGenerator(expr_types).generate(program, target)

        if execute:
            output = TACVirtualMachine().execute(final_ir)

        return TranslationResult(
            success=True,
            target=target,
            tokens=tokens,
            ast_text=ast_text,
            symbols=symbols,
            raw_ir_text=raw_ir_text,
            optimized_ir_text=optimized_ir_text,
            generated_code=generated_code,
            output=output,
        )
    except TranslatorError as err:
        return TranslationResult(
            success=False,
            target=target,
            tokens=tokens,
            ast_text=ast_text,
            symbols=symbols,
            raw_ir_text=raw_ir_text,
            optimized_ir_text=optimized_ir_text,
            generated_code=generated_code,
            output=output,
            error=err,
        )
