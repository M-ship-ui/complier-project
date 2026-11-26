"""Abstract Syntax Tree (AST) node definitions and tree formatter."""

from __future__ import annotations

from dataclasses import dataclass, field, fields, is_dataclass
from typing import Optional


@dataclass
class ASTNode:
    line: int = field(kw_only=True, default=1)
    column: int = field(kw_only=True, default=1)


# --- Statements & Declarations ---


@dataclass
class Program(ASTNode):
    statements: list[ASTNode]


@dataclass
class Block(ASTNode):
    statements: list[ASTNode]


@dataclass
class Param(ASTNode):
    name: str
    type_name: str


@dataclass
class FunctionDecl(ASTNode):
    name: str
    params: list[Param]
    return_type: str
    body: Block


@dataclass
class VarDecl(ASTNode):
    name: str
    declared_type: Optional[str]
    initializer: ASTNode


@dataclass
class Assign(ASTNode):
    name: str
    value: ASTNode


@dataclass
class PrintStmt(ASTNode):
    expressions: list[ASTNode]


@dataclass
class ReturnStmt(ASTNode):
    value: Optional[ASTNode]


@dataclass
class ElifBranch(ASTNode):
    condition: ASTNode
    body: Block


@dataclass
class IfStmt(ASTNode):
    condition: ASTNode
    then_block: Block
    elif_branches: list[ElifBranch]
    else_block: Optional[Block]


@dataclass
class WhileStmt(ASTNode):
    condition: ASTNode
    body: Block


@dataclass
class ForStmt(ASTNode):
    init: Optional[ASTNode]
    condition: Optional[ASTNode]
    update: Optional[ASTNode]
    body: Block


@dataclass
class ExprStmt(ASTNode):
    expression: ASTNode


# --- Expressions ---


@dataclass
class BinaryOp(ASTNode):
    op: str
    left: ASTNode
    right: ASTNode


@dataclass
class UnaryOp(ASTNode):
    op: str
    operand: ASTNode


@dataclass
class CallExpr(ASTNode):
    callee: str
    arguments: list[ASTNode]


@dataclass
class Identifier(ASTNode):
    name: str


@dataclass
class Literal(ASTNode):
    value: object
    type_name: str


def format_ast(node: object, indent: int = 0) -> str:
    """Return a clean indented textual representation of the AST."""
    pad = "  " * indent
    if isinstance(node, list):
        return "\n".join(format_ast(item, indent) for item in node)
    if not is_dataclass(node):
        return f"{pad}{node!r}"

    name = type(node).__name__
    scalar_parts: list[str] = []
    child_fields: list[tuple[str, object]] = []

    for f in fields(node):
        if f.name in ("line", "column"):
            continue
        val = getattr(node, f.name)
        if is_dataclass(val) or (
            isinstance(val, list) and any(is_dataclass(x) for x in val)
        ):
            child_fields.append((f.name, val))
        elif isinstance(val, list) and len(val) == 0:
            child_fields.append((f.name, val))
        else:
            scalar_parts.append(f"{f.name}={val!r}")

    header = f"{pad}{name}"
    if scalar_parts:
        header += f"({', '.join(scalar_parts)})"

    lines = [header]
    for fname, val in child_fields:
        if isinstance(val, list):
            if not val:
                continue
            lines.append(f"{pad}  {fname}:")
            for item in val:
                lines.append(format_ast(item, indent + 2))
        else:
            lines.append(f"{pad}  {fname}:")
            lines.append(format_ast(val, indent + 2))
    return "\n".join(lines)
