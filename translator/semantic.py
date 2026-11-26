"""Semantic analysis, scoped symbol table, and static type checking."""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Optional

from .ast_nodes import (
    Assign,
    ASTNode,
    BinaryOp,
    Block,
    CallExpr,
    ExprStmt,
    ForStmt,
    FunctionDecl,
    Identifier,
    IfStmt,
    Literal,
    PrintStmt,
    Program,
    ReturnStmt,
    UnaryOp,
    VarDecl,
    WhileStmt,
)
from .errors import SemanticError


@dataclass
class Symbol:
    name: str
    kind: str  # "variable", "parameter", "function"
    type_name: str
    scope_name: str
    line: int
    param_types: list[str] = field(default_factory=list)

    def to_dict(self) -> dict[str, object]:
        return {
            "name": self.name,
            "kind": self.kind,
            "type": self.type_name,
            "scope": self.scope_name,
            "line": self.line,
            "params": self.param_types,
        }


class Scope:
    def __init__(self, name: str, parent: Optional[Scope] = None) -> None:
        self.name = name
        self.parent = parent
        self.symbols: dict[str, Symbol] = {}

    def define(self, symbol: Symbol, source: str, col: int = 1) -> None:
        if symbol.name in self.symbols:
            raise SemanticError(
                f"Redeclaration of '{symbol.name}' in scope '{self.name}'",
                symbol.line,
                col,
                source,
            )
        self.symbols[symbol.name] = symbol

    def resolve(self, name: str) -> Optional[Symbol]:
        if name in self.symbols:
            return self.symbols[name]
        if self.parent is not None:
            return self.parent.resolve(name)
        return None


class SemanticAnalyzer:
    """Validates scopes, declarations, function signatures, and types."""

    def __init__(self, source: str = "") -> None:
        self.source = source
        self.global_scope = Scope("global")
        self.current_scope = self.global_scope
        self.symbol_records: list[Symbol] = []
        self.expr_types: dict[int, str] = {}
        self.var_types: dict[int, str] = {}
        self._current_function: Optional[FunctionDecl] = None
        self._block_counter = 0

    def analyze(self, program: Program) -> tuple[list[Symbol], dict[int, str]]:
        # Pre-register top-level functions to allow mutual/forward recursion
        for stmt in program.statements:
            if isinstance(stmt, FunctionDecl):
                sym = Symbol(
                    name=stmt.name,
                    kind="function",
                    type_name=stmt.return_type,
                    scope_name="global",
                    line=stmt.line,
                    param_types=[p.type_name for p in stmt.params],
                )
                self.global_scope.define(sym, self.source, stmt.column)
                self.symbol_records.append(sym)

        for stmt in program.statements:
            self._visit_stmt(stmt)

        return self.symbol_records, {**self.expr_types, **self.var_types}

    def _push_scope(self, name: str) -> None:
        self.current_scope = Scope(name, self.current_scope)

    def _pop_scope(self) -> None:
        assert self.current_scope.parent is not None
        self.current_scope = self.current_scope.parent

    def _visit_stmt(self, node: ASTNode) -> None:
        if isinstance(node, FunctionDecl):
            prev_fn = self._current_function
            self._current_function = node
            self._push_scope(f"fn:{node.name}")
            for param in node.params:
                sym = Symbol(
                    name=param.name,
                    kind="parameter",
                    type_name=param.type_name,
                    scope_name=self.current_scope.name,
                    line=param.line,
                )
                self.current_scope.define(sym, self.source, param.column)
                self.symbol_records.append(sym)
            for inner in node.body.statements:
                self._visit_stmt(inner)
            self._pop_scope()
            self._current_function = prev_fn
            return

        if isinstance(node, Block):
            self._block_counter += 1
            self._push_scope(f"block#{self._block_counter}")
            for inner in node.statements:
                self._visit_stmt(inner)
            self._pop_scope()
            return

        if isinstance(node, VarDecl):
            init_type = self._visit_expr(node.initializer)
            if init_type == "void":
                raise SemanticError(
                    f"Cannot initialize variable '{node.name}' with void expression",
                    node.line,
                    node.column,
                    self.source,
                )
            final_type = node.declared_type or init_type
            if node.declared_type and not self._is_assignable(
                node.declared_type, init_type
            ):
                raise SemanticError(
                    f"Type mismatch for '{node.name}': expected '{node.declared_type}', got '{init_type}'",
                    node.line,
                    node.column,
                    self.source,
                )
            sym = Symbol(
                name=node.name,
                kind="variable",
                type_name=final_type,
                scope_name=self.current_scope.name,
                line=node.line,
            )
            self.current_scope.define(sym, self.source, node.column)
            self.symbol_records.append(sym)
            self.var_types[id(node)] = final_type
            return

        if isinstance(node, Assign):
            sym = self.current_scope.resolve(node.name)
            if sym is None:
                raise SemanticError(
                    f"Undeclared variable '{node.name}'",
                    node.line,
                    node.column,
                    self.source,
                )
            if sym.kind == "function":
                raise SemanticError(
                    f"Cannot assign to function '{node.name}'",
                    node.line,
                    node.column,
                    self.source,
                )
            val_type = self._visit_expr(node.value)
            if not self._is_assignable(sym.type_name, val_type):
                raise SemanticError(
                    f"Cannot assign '{val_type}' to '{node.name}' of type '{sym.type_name}'",
                    node.line,
                    node.column,
                    self.source,
                )
            return

        if isinstance(node, PrintStmt):
            for expr in node.expressions:
                t = self._visit_expr(expr)
                if t == "void":
                    raise SemanticError(
                        "Cannot print a 'void' expression",
                        expr.line,
                        expr.column,
                        self.source,
                    )
            return

        if isinstance(node, ReturnStmt):
            if self._current_function is None:
                raise SemanticError(
                    "'return' statement outside of function",
                    node.line,
                    node.column,
                    self.source,
                )
            expected = self._current_function.return_type
            if node.value is None:
                if expected != "void":
                    raise SemanticError(
                        f"Function '{self._current_function.name}' must return '{expected}'",
                        node.line,
                        node.column,
                        self.source,
                    )
            else:
                actual = self._visit_expr(node.value)
                if expected == "void":
                    raise SemanticError(
                        f"Void function '{self._current_function.name}' cannot return a value",
                        node.line,
                        node.column,
                        self.source,
                    )
                if not self._is_assignable(expected, actual):
                    raise SemanticError(
                        f"Return type mismatch: expected '{expected}', got '{actual}'",
                        node.line,
                        node.column,
                        self.source,
                    )
            return

        if isinstance(node, IfStmt):
            cond_type = self._visit_expr(node.condition)
            if cond_type != "bool":
                raise SemanticError(
                    f"'if' condition must be 'bool', got '{cond_type}'",
                    node.condition.line,
                    node.condition.column,
                    self.source,
                )
            self._visit_stmt(node.then_block)
            for branch in node.elif_branches:
                b_type = self._visit_expr(branch.condition)
                if b_type != "bool":
                    raise SemanticError(
                        f"'elif' condition must be 'bool', got '{b_type}'",
                        branch.condition.line,
                        branch.condition.column,
                        self.source,
                    )
                self._visit_stmt(branch.body)
            if node.else_block is not None:
                self._visit_stmt(node.else_block)
            return

        if isinstance(node, WhileStmt):
            cond_type = self._visit_expr(node.condition)
            if cond_type != "bool":
                raise SemanticError(
                    f"'while' condition must be 'bool', got '{cond_type}'",
                    node.condition.line,
                    node.condition.column,
                    self.source,
                )
            self._visit_stmt(node.body)
            return

        if isinstance(node, ForStmt):
            self._block_counter += 1
            self._push_scope(f"for#{self._block_counter}")
            if node.init is not None:
                self._visit_stmt(node.init)
            if node.condition is not None:
                cond_type = self._visit_expr(node.condition)
                if cond_type != "bool":
                    raise SemanticError(
                        f"'for' condition must be 'bool', got '{cond_type}'",
                        node.condition.line,
                        node.condition.column,
                        self.source,
                    )
            if node.update is not None:
                self._visit_stmt(node.update)
            for inner in node.body.statements:
                self._visit_stmt(inner)
            self._pop_scope()
            return

        if isinstance(node, ExprStmt):
            self._visit_expr(node.expression)
            return

    def _visit_expr(self, node: ASTNode) -> str:
        t = self._infer_expr(node)
        self.expr_types[id(node)] = t
        return t

    def _infer_expr(self, node: ASTNode) -> str:
        if isinstance(node, Literal):
            return node.type_name

        if isinstance(node, Identifier):
            sym = self.current_scope.resolve(node.name)
            if sym is None:
                raise SemanticError(
                    f"Undeclared identifier '{node.name}'",
                    node.line,
                    node.column,
                    self.source,
                )
            if sym.kind == "function":
                raise SemanticError(
                    f"Function '{node.name}' must be called with '()'",
                    node.line,
                    node.column,
                    self.source,
                )
            return sym.type_name

        if isinstance(node, UnaryOp):
            op_type = self._visit_expr(node.operand)
            if node.op == "-":
                if op_type not in ("int", "float"):
                    raise SemanticError(
                        f"Unary '-' requires numeric operand, got '{op_type}'",
                        node.line,
                        node.column,
                        self.source,
                    )
                return op_type
            if node.op == "not":
                if op_type != "bool":
                    raise SemanticError(
                        f"Unary 'not' requires 'bool' operand, got '{op_type}'",
                        node.line,
                        node.column,
                        self.source,
                    )
                return "bool"

        if isinstance(node, BinaryOp):
            lt = self._visit_expr(node.left)
            rt = self._visit_expr(node.right)
            op = node.op

            if op == "+":
                if lt == "string" and rt == "string":
                    return "string"
                if self._is_numeric(lt) and self._is_numeric(rt):
                    return "float" if "float" in (lt, rt) else "int"
                raise SemanticError(
                    f"Operator '+' not supported for '{lt}' and '{rt}'",
                    node.line,
                    node.column,
                    self.source,
                )

            if op in ("-", "*", "/"):
                if self._is_numeric(lt) and self._is_numeric(rt):
                    return "float" if "float" in (lt, rt) else "int"
                raise SemanticError(
                    f"Operator '{op}' requires numeric operands, got '{lt}' and '{rt}'",
                    node.line,
                    node.column,
                    self.source,
                )

            if op == "%":
                if lt == "int" and rt == "int":
                    return "int"
                raise SemanticError(
                    f"Operator '%' requires 'int' operands, got '{lt}' and '{rt}'",
                    node.line,
                    node.column,
                    self.source,
                )

            if op in ("<", "<=", ">", ">="):
                if self._is_numeric(lt) and self._is_numeric(rt):
                    return "bool"
                raise SemanticError(
                    f"Comparison '{op}' requires numeric operands, got '{lt}' and '{rt}'",
                    node.line,
                    node.column,
                    self.source,
                )

            if op in ("==", "!="):
                if lt == rt or (self._is_numeric(lt) and self._is_numeric(rt)):
                    return "bool"
                raise SemanticError(
                    f"Cannot compare '{lt}' and '{rt}' with '{op}'",
                    node.line,
                    node.column,
                    self.source,
                )

            if op in ("and", "or"):
                if lt == "bool" and rt == "bool":
                    return "bool"
                raise SemanticError(
                    f"Logical '{op}' requires 'bool' operands, got '{lt}' and '{rt}'",
                    node.line,
                    node.column,
                    self.source,
                )

        if isinstance(node, CallExpr):
            sym = self.current_scope.resolve(node.callee)
            if sym is None or sym.kind != "function":
                raise SemanticError(
                    f"Call to undeclared function '{node.callee}'",
                    node.line,
                    node.column,
                    self.source,
                )
            if len(node.arguments) != len(sym.param_types):
                raise SemanticError(
                    f"Function '{node.callee}' expects {len(sym.param_types)} argument(s), got {len(node.arguments)}",
                    node.line,
                    node.column,
                    self.source,
                )
            for idx, (arg, expected_t) in enumerate(
                zip(node.arguments, sym.param_types), start=1
            ):
                actual_t = self._visit_expr(arg)
                if not self._is_assignable(expected_t, actual_t):
                    raise SemanticError(
                        f"Argument {idx} of '{node.callee}' expects '{expected_t}', got '{actual_t}'",
                        arg.line,
                        arg.column,
                        self.source,
                    )
            return sym.type_name

        raise SemanticError(
            f"Unsupported AST expression '{type(node).__name__}'",
            node.line,
            node.column,
            self.source,
        )

    @staticmethod
    def _is_numeric(type_name: str) -> bool:
        return type_name in ("int", "float")

    @staticmethod
    def _is_assignable(target: str, actual: str) -> bool:
        if target == actual:
            return True
        if target == "float" and actual == "int":
            return True
        return False
