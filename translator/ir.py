"""Three-Address Code (TAC) Intermediate Representation and Optimizer."""

from __future__ import annotations

from dataclasses import dataclass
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


@dataclass
class IRInstruction:
    op: str
    arg1: object = None
    arg2: object = None
    result: Optional[str] = None

    def format(self) -> str:
        if self.op == "LABEL":
            return f"{self.arg1}:"
        if self.op == "FUNC_BEGIN":
            params = ", ".join(self.arg2 or [])
            return f"func {self.arg1}({params}):"
        if self.op == "FUNC_END":
            return f"end func {self.arg1}"
        if self.op == "GOTO":
            return f"  goto {self.arg1}"
        if self.op == "IF_FALSE":
            return f"  if_false {self.arg1} goto {self.arg2}"
        if self.op == "PARAM":
            return f"  param {self.arg1}"
        if self.op == "CALL":
            if self.result:
                return f"  {self.result} = call {self.arg1}, {self.arg2}"
            return f"  call {self.arg1}, {self.arg2}"
        if self.op == "RETURN":
            if self.arg1 is None:
                return "  return"
            return f"  return {self.arg1}"
        if self.op == "PRINT":
            args = ", ".join(str(a) for a in (self.arg1 or []))
            return f"  print {args}"
        if self.op == "ASSIGN":
            return f"  {self.result} = {self.arg1}"
        if self.op == "BINOP":
            return f"  {self.result} = {self.arg1[0]} {self.arg1[1]} {self.arg2}"
        if self.op == "UNOP":
            return f"  {self.result} = {self.arg1} {self.arg2}"
        return f"  {self.op} {self.arg1} {self.arg2} -> {self.result}"


class IRGenerator:
    """Lowers the AST into Three-Address Code (TAC)."""

    def __init__(self) -> None:
        self.instructions: list[IRInstruction] = []
        self._temp_counter = 0
        self._label_counter = 0

    def generate(self, program: Program) -> list[IRInstruction]:
        functions = [s for s in program.statements if isinstance(s, FunctionDecl)]
        top_level = [s for s in program.statements if not isinstance(s, FunctionDecl)]

        for stmt in top_level:
            self._emit_stmt(stmt)
        if functions:
            self.instructions.append(IRInstruction("GOTO", "__program_end__"))
            for fn in functions:
                self._emit_function(fn)
            self.instructions.append(IRInstruction("LABEL", "__program_end__"))

        return self.instructions

    def _new_temp(self) -> str:
        self._temp_counter += 1
        return f"t{self._temp_counter}"

    def _new_label(self, prefix: str = "L") -> str:
        self._label_counter += 1
        return f"{prefix}{self._label_counter}"

    def _emit_function(self, fn: FunctionDecl) -> None:
        param_names = [p.name for p in fn.params]
        self.instructions.append(IRInstruction("FUNC_BEGIN", fn.name, param_names))
        for stmt in fn.body.statements:
            self._emit_stmt(stmt)
        self.instructions.append(IRInstruction("RETURN", None))
        self.instructions.append(IRInstruction("FUNC_END", fn.name))

    def _emit_stmt(self, node: ASTNode) -> None:
        if isinstance(node, Block):
            for inner in node.statements:
                self._emit_stmt(inner)
            return

        if isinstance(node, VarDecl):
            val = self._emit_expr(node.initializer)
            self.instructions.append(IRInstruction("ASSIGN", val, None, node.name))
            return

        if isinstance(node, Assign):
            val = self._emit_expr(node.value)
            self.instructions.append(IRInstruction("ASSIGN", val, None, node.name))
            return

        if isinstance(node, PrintStmt):
            vals = [self._emit_expr(e) for e in node.expressions]
            self.instructions.append(IRInstruction("PRINT", vals))
            return

        if isinstance(node, ReturnStmt):
            val = self._emit_expr(node.value) if node.value is not None else None
            self.instructions.append(IRInstruction("RETURN", val))
            return

        if isinstance(node, ExprStmt):
            self._emit_expr(node.expression)
            return

        if isinstance(node, IfStmt):
            end_label = self._new_label("IF_END_")
            next_label = self._new_label("IF_NEXT_")
            cond = self._emit_expr(node.condition)
            self.instructions.append(IRInstruction("IF_FALSE", cond, next_label))
            self._emit_stmt(node.then_block)
            self.instructions.append(IRInstruction("GOTO", end_label))
            self.instructions.append(IRInstruction("LABEL", next_label))

            for branch in node.elif_branches:
                b_next = self._new_label("ELIF_NEXT_")
                b_cond = self._emit_expr(branch.condition)
                self.instructions.append(IRInstruction("IF_FALSE", b_cond, b_next))
                self._emit_stmt(branch.body)
                self.instructions.append(IRInstruction("GOTO", end_label))
                self.instructions.append(IRInstruction("LABEL", b_next))

            if node.else_block is not None:
                self._emit_stmt(node.else_block)
            self.instructions.append(IRInstruction("LABEL", end_label))
            return

        if isinstance(node, WhileStmt):
            start_label = self._new_label("WHILE_START_")
            end_label = self._new_label("WHILE_END_")
            self.instructions.append(IRInstruction("LABEL", start_label))
            cond = self._emit_expr(node.condition)
            self.instructions.append(IRInstruction("IF_FALSE", cond, end_label))
            self._emit_stmt(node.body)
            self.instructions.append(IRInstruction("GOTO", start_label))
            self.instructions.append(IRInstruction("LABEL", end_label))
            return

        if isinstance(node, ForStmt):
            if node.init is not None:
                self._emit_stmt(node.init)
            start_label = self._new_label("FOR_START_")
            end_label = self._new_label("FOR_END_")
            self.instructions.append(IRInstruction("LABEL", start_label))
            if node.condition is not None:
                cond = self._emit_expr(node.condition)
                self.instructions.append(IRInstruction("IF_FALSE", cond, end_label))
            self._emit_stmt(node.body)
            if node.update is not None:
                self._emit_stmt(node.update)
            self.instructions.append(IRInstruction("GOTO", start_label))
            self.instructions.append(IRInstruction("LABEL", end_label))
            return

    def _emit_expr(self, node: ASTNode) -> str:
        if isinstance(node, Literal):
            return _format_const(node.value)
        if isinstance(node, Identifier):
            return node.name
        if isinstance(node, UnaryOp):
            operand = self._emit_expr(node.operand)
            temp = self._new_temp()
            self.instructions.append(IRInstruction("UNOP", node.op, operand, temp))
            return temp
        if isinstance(node, BinaryOp):
            left = self._emit_expr(node.left)
            right = self._emit_expr(node.right)
            temp = self._new_temp()
            self.instructions.append(
                IRInstruction("BINOP", (left, node.op), right, temp)
            )
            return temp
        if isinstance(node, CallExpr):
            arg_temps = [self._emit_expr(a) for a in node.arguments]
            for a in arg_temps:
                self.instructions.append(IRInstruction("PARAM", a))
            temp = self._new_temp()
            self.instructions.append(
                IRInstruction("CALL", node.callee, len(arg_temps), temp)
            )
            return temp
        return "0"


def _format_const(val: object) -> str:
    if isinstance(val, bool):
        return "true" if val else "false"
    if isinstance(val, str):
        escaped = val.replace("\\", "\\\\").replace('"', '\\"').replace("\n", "\\n")
        return f'"{escaped}"'
    return repr(val)


def _parse_const(token: object) -> tuple[bool, object]:
    if not isinstance(token, str):
        return False, None
    if token == "true":
        return True, True
    if token == "false":
        return True, False
    if len(token) >= 2 and token[0] == '"' and token[-1] == '"':
        inner = token[1:-1].replace("\\n", "\n").replace('\\"', '"').replace("\\\\", "\\")
        return True, inner
    try:
        if "." in token:
            return True, float(token)
        return True, int(token)
    except ValueError:
        return False, None


def _eval_binop(op: str, lv: object, rv: object) -> tuple[bool, object]:
    try:
        if op == "+":
            return True, lv + rv  # type: ignore[operator]
        if op == "-":
            return True, lv - rv  # type: ignore[operator]
        if op == "*":
            return True, lv * rv  # type: ignore[operator]
        if op == "/":
            if rv == 0:
                return False, None
            if isinstance(lv, int) and isinstance(rv, int):
                return True, lv // rv
            return True, lv / rv  # type: ignore[operator]
        if op == "%":
            if rv == 0:
                return False, None
            return True, lv % rv  # type: ignore[operator]
        if op == "==":
            return True, lv == rv
        if op == "!=":
            return True, lv != rv
        if op == "<":
            return True, lv < rv  # type: ignore[operator]
        if op == "<=":
            return True, lv <= rv  # type: ignore[operator]
        if op == ">":
            return True, lv > rv  # type: ignore[operator]
        if op == ">=":
            return True, lv >= rv  # type: ignore[operator]
        if op == "and":
            return True, bool(lv) and bool(rv)
        if op == "or":
            return True, bool(lv) or bool(rv)
    except Exception:
        return False, None
    return False, None


def optimize_ir(instructions: list[IRInstruction]) -> list[IRInstruction]:
    """Apply constant folding, temp propagation, and unreachable-code elimination."""
    # Pass 1: Constant folding & local temporary constant propagation
    consts: dict[str, object] = {}
    folded: list[IRInstruction] = []

    for ins in instructions:
        if ins.op in ("LABEL", "FUNC_BEGIN", "FUNC_END", "CALL", "GOTO", "IF_FALSE"):
            consts.clear()
            if ins.op == "IF_FALSE" and isinstance(ins.arg1, str) and ins.arg1 in consts:
                pass
            folded.append(ins)
            continue

        if ins.op == "UNOP":
            ok, val = _parse_const(ins.arg2)
            if not ok and isinstance(ins.arg2, str) and ins.arg2 in consts:
                ok, val = True, consts[ins.arg2]
            if ok:
                res = (not bool(val)) if ins.arg1 == "not" else (-val)  # type: ignore[operator]
                c_str = _format_const(res)
                if ins.result and ins.result.startswith("t"):
                    consts[ins.result] = res
                folded.append(IRInstruction("ASSIGN", c_str, None, ins.result))
                continue
            folded.append(ins)
            continue

        if ins.op == "BINOP":
            left_tok, op = ins.arg1
            right_tok = ins.arg2
            lok, lval = _parse_const(left_tok)
            if not lok and isinstance(left_tok, str) and left_tok in consts:
                lok, lval = True, consts[left_tok]
                left_tok = _format_const(lval)
            rok, rval = _parse_const(right_tok)
            if not rok and isinstance(right_tok, str) and right_tok in consts:
                rok, rval = True, consts[right_tok]
                right_tok = _format_const(rval)

            if lok and rok:
                eok, res = _eval_binop(op, lval, rval)
                if eok:
                    c_str = _format_const(res)
                    if ins.result and ins.result.startswith("t"):
                        consts[ins.result] = res
                    folded.append(IRInstruction("ASSIGN", c_str, None, ins.result))
                    continue
            folded.append(
                IRInstruction("BINOP", (left_tok, op), right_tok, ins.result)
            )
            continue

        if ins.op == "ASSIGN":
            ok, val = _parse_const(ins.arg1)
            if not ok and isinstance(ins.arg1, str) and ins.arg1 in consts:
                ok, val = True, consts[ins.arg1]
                new_arg = _format_const(val)
            else:
                new_arg = ins.arg1
            if ins.result and ins.result.startswith("t") and ok:
                consts[ins.result] = val
            elif ins.result:
                consts.pop(ins.result, None)
            folded.append(IRInstruction("ASSIGN", new_arg, None, ins.result))
            continue

        if ins.op == "PRINT":
            new_args = [
                _format_const(consts[a]) if isinstance(a, str) and a in consts else a
                for a in (ins.arg1 or [])
            ]
            folded.append(IRInstruction("PRINT", new_args))
            continue

        if ins.op == "PARAM":
            arg = (
                _format_const(consts[ins.arg1])
                if isinstance(ins.arg1, str) and ins.arg1 in consts
                else ins.arg1
            )
            folded.append(IRInstruction("PARAM", arg))
            continue

        if ins.op == "RETURN":
            arg = (
                _format_const(consts[ins.arg1])
                if isinstance(ins.arg1, str) and ins.arg1 in consts
                else ins.arg1
            )
            folded.append(IRInstruction("RETURN", arg))
            continue

        folded.append(ins)

    # Pass 2: Dead temp assignment elimination & unreachable code after RETURN/GOTO
    used_temps: set[str] = set()
    for ins in folded:
        if ins.op == "BINOP":
            for v in (ins.arg1[0], ins.arg2):
                if isinstance(v, str) and v.startswith("t"):
                    used_temps.add(v)
        elif ins.op == "UNOP":
            if isinstance(ins.arg2, str) and ins.arg2.startswith("t"):
                used_temps.add(ins.arg2)
        elif ins.op in ("ASSIGN", "IF_FALSE", "PARAM", "RETURN"):
            if isinstance(ins.arg1, str) and ins.arg1.startswith("t"):
                used_temps.add(ins.arg1)
        elif ins.op == "PRINT":
            for v in ins.arg1 or []:
                if isinstance(v, str) and v.startswith("t"):
                    used_temps.add(v)

    cleaned: list[IRInstruction] = []
    unreachable = False
    for ins in folded:
        if ins.op in ("LABEL", "FUNC_BEGIN", "FUNC_END"):
            unreachable = False
            cleaned.append(ins)
            continue
        if unreachable:
            continue
        if (
            ins.op == "ASSIGN"
            and ins.result is not None
            and ins.result.startswith("t")
            and ins.result not in used_temps
        ):
            continue
        cleaned.append(ins)
        if ins.op in ("RETURN", "GOTO"):
            unreachable = True

    return cleaned


def format_ir(instructions: list[IRInstruction]) -> str:
    return "\n".join(ins.format() for ins in instructions)
