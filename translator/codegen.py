"""Multi-target code generator (Python, C, JavaScript, Java)."""

from __future__ import annotations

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

SUPPORTED_TARGETS = ("python", "c", "javascript", "java")


class CodeGenerator:
    """Translates a semantically validated AST into target language source code."""

    def __init__(self, expr_types: dict[int, str]) -> None:
        self.expr_types = expr_types

    def generate(self, program: Program, target: str) -> str:
        target = target.lower().strip()
        if target not in SUPPORTED_TARGETS:
            raise ValueError(
                f"Unsupported target '{target}'. Choose from: {', '.join(SUPPORTED_TARGETS)}"
            )
        if target == "python":
            return self._gen_python(program)
        if target == "c":
            return self._gen_c(program)
        if target == "javascript":
            return self._gen_js(program)
        return self._gen_java(program)

    # ---------------- Python ----------------

    def _gen_python(self, program: Program) -> str:
        lines: list[str] = ["# Translated to Python by TransLang Compiler", ""]
        for stmt in program.statements:
            lines.extend(self._py_stmt(stmt, 0))
        return "\n".join(lines).rstrip() + "\n"

    def _py_stmt(self, node: ASTNode, indent: int) -> list[str]:
        pad = "    " * indent
        if isinstance(node, FunctionDecl):
            params = ", ".join(
                f"{p.name}: {self._py_type(p.type_name)}" for p in node.params
            )
            ret = self._py_type(node.return_type)
            out = [f"{pad}def {node.name}({params}) -> {ret}:"]
            out.extend(self._py_block(node.body, indent + 1))
            out.append("")
            return out
        if isinstance(node, Block):
            return self._py_block(node, indent)
        if isinstance(node, VarDecl):
            t = self.expr_types.get(id(node))
            expr = self._py_expr(node.initializer)
            if t:
                return [f"{pad}{node.name}: {self._py_type(t)} = {expr}"]
            return [f"{pad}{node.name} = {expr}"]
        if isinstance(node, Assign):
            return [f"{pad}{node.name} = {self._py_expr(node.value)}"]
        if isinstance(node, PrintStmt):
            args = ", ".join(self._py_expr(e) for e in node.expressions)
            return [f"{pad}print({args})"]
        if isinstance(node, ReturnStmt):
            if node.value is None:
                return [f"{pad}return"]
            return [f"{pad}return {self._py_expr(node.value)}"]
        if isinstance(node, ExprStmt):
            return [f"{pad}{self._py_expr(node.expression)}"]
        if isinstance(node, IfStmt):
            out = [f"{pad}if {self._py_expr(node.condition)}:"]
            out.extend(self._py_block(node.then_block, indent + 1))
            for b in node.elif_branches:
                out.append(f"{pad}elif {self._py_expr(b.condition)}:")
                out.extend(self._py_block(b.body, indent + 1))
            if node.else_block is not None:
                out.append(f"{pad}else:")
                out.extend(self._py_block(node.else_block, indent + 1))
            return out
        if isinstance(node, WhileStmt):
            out = [f"{pad}while {self._py_expr(node.condition)}:"]
            out.extend(self._py_block(node.body, indent + 1))
            return out
        if isinstance(node, ForStmt):
            out: list[str] = []
            if node.init is not None:
                out.extend(self._py_stmt(node.init, indent))
            cond = self._py_expr(node.condition) if node.condition else "True"
            out.append(f"{pad}while {cond}:")
            out.extend(self._py_block(node.body, indent + 1, allow_empty=False))
            if node.update is not None:
                out.extend(self._py_stmt(node.update, indent + 1))
            if not node.body.statements and node.update is None:
                out.append(f"{pad}    pass")
            return out
        return []

    def _py_block(
        self, block: Block, indent: int, allow_empty: bool = True
    ) -> list[str]:
        if not block.statements:
            return ["    " * indent + "pass"] if allow_empty else []
        out: list[str] = []
        for s in block.statements:
            out.extend(self._py_stmt(s, indent))
        return out

    def _py_expr(self, node: ASTNode) -> str:
        if isinstance(node, Literal):
            if node.type_name == "bool":
                return "True" if node.value else "False"
            if node.type_name == "string":
                return repr(node.value)
            return str(node.value)
        if isinstance(node, Identifier):
            return node.name
        if isinstance(node, UnaryOp):
            op = "not " if node.op == "not" else "-"
            return f"({op}{self._py_expr(node.operand)})"
        if isinstance(node, BinaryOp):
            op = node.op
            if (
                op == "/"
                and self.expr_types.get(id(node.left)) == "int"
                and self.expr_types.get(id(node.right)) == "int"
            ):
                op = "//"
            return f"({self._py_expr(node.left)} {op} {self._py_expr(node.right)})"
        if isinstance(node, CallExpr):
            args = ", ".join(self._py_expr(a) for a in node.arguments)
            return f"{node.callee}({args})"
        return ""

    @staticmethod
    def _py_type(t: str) -> str:
        return {
            "int": "int",
            "float": "float",
            "bool": "bool",
            "string": "str",
            "void": "None",
        }.get(t, "object")

    # ---------------- C ----------------

    def _gen_c(self, program: Program) -> str:
        lines: list[str] = [
            "/* Translated to C by TransLang Compiler */",
            "#include <stdio.h>",
            "#include <stdbool.h>",
            "",
        ]
        functions = [s for s in program.statements if isinstance(s, FunctionDecl)]
        top_level = [s for s in program.statements if not isinstance(s, FunctionDecl)]

        for fn in functions:
            lines.extend(self._c_stmt(fn, 0))
            lines.append("")

        lines.append("int main(void) {")
        for stmt in top_level:
            lines.extend(self._c_stmt(stmt, 1))
        lines.append("    return 0;")
        lines.append("}")
        return "\n".join(lines) + "\n"

    def _c_stmt(self, node: ASTNode, indent: int) -> list[str]:
        pad = "    " * indent
        if isinstance(node, FunctionDecl):
            params = ", ".join(
                f"{self._c_type(p.type_name)} {p.name}" for p in node.params
            ) or "void"
            ret = self._c_type(node.return_type)
            out = [f"{pad}{ret} {node.name}({params}) {{"]
            for s in node.body.statements:
                out.extend(self._c_stmt(s, indent + 1))
            out.append(f"{pad}}}")
            return out
        if isinstance(node, Block):
            out = [f"{pad}{{"]
            for s in node.statements:
                out.extend(self._c_stmt(s, indent + 1))
            out.append(f"{pad}}}")
            return out
        if isinstance(node, VarDecl):
            t = self._c_type(self.expr_types.get(id(node), "int"))
            return [f"{pad}{t} {node.name} = {self._c_expr(node.initializer)};"]
        if isinstance(node, Assign):
            return [f"{pad}{node.name} = {self._c_expr(node.value)};"]
        if isinstance(node, PrintStmt):
            if not node.expressions:
                return [f'{pad}printf("\\n");']
            fmts: list[str] = []
            args: list[str] = []
            for e in node.expressions:
                t = self.expr_types.get(id(e), "int")
                if t == "float":
                    fmts.append("%g")
                    args.append(self._c_expr(e))
                elif t == "string":
                    fmts.append("%s")
                    args.append(self._c_expr(e))
                elif t == "bool":
                    fmts.append("%s")
                    args.append(f'({self._c_expr(e)} ? "true" : "false")')
                else:
                    fmts.append("%d")
                    args.append(self._c_expr(e))
            fmt_str = " ".join(fmts) + "\\n"
            return [f'{pad}printf("{fmt_str}", {", ".join(args)});']
        if isinstance(node, ReturnStmt):
            if node.value is None:
                return [f"{pad}return;"]
            return [f"{pad}return {self._c_expr(node.value)};"]
        if isinstance(node, ExprStmt):
            return [f"{pad}{self._c_expr(node.expression)};"]
        if isinstance(node, IfStmt):
            out = [f"{pad}if ({self._c_expr(node.condition)}) {{"]
            for s in node.then_block.statements:
                out.extend(self._c_stmt(s, indent + 1))
            out.append(f"{pad}}}")
            for b in node.elif_branches:
                out.append(f"{pad}else if ({self._c_expr(b.condition)}) {{")
                for s in b.body.statements:
                    out.extend(self._c_stmt(s, indent + 1))
                out.append(f"{pad}}}")
            if node.else_block is not None:
                out.append(f"{pad}else {{")
                for s in node.else_block.statements:
                    out.extend(self._c_stmt(s, indent + 1))
                out.append(f"{pad}}}")
            return out
        if isinstance(node, WhileStmt):
            out = [f"{pad}while ({self._c_expr(node.condition)}) {{"]
            for s in node.body.statements:
                out.extend(self._c_stmt(s, indent + 1))
            out.append(f"{pad}}}")
            return out
        if isinstance(node, ForStmt):
            init = self._c_inline_stmt(node.init) if node.init else ""
            cond = self._c_expr(node.condition) if node.condition else ""
            upd = self._c_inline_stmt(node.update) if node.update else ""
            out = [f"{pad}for ({init}; {cond}; {upd}) {{"]
            for s in node.body.statements:
                out.extend(self._c_stmt(s, indent + 1))
            out.append(f"{pad}}}")
            return out
        return []

    def _c_inline_stmt(self, node: ASTNode) -> str:
        if isinstance(node, VarDecl):
            t = self._c_type(self.expr_types.get(id(node), "int"))
            return f"{t} {node.name} = {self._c_expr(node.initializer)}"
        if isinstance(node, Assign):
            return f"{node.name} = {self._c_expr(node.value)}"
        if isinstance(node, ExprStmt):
            return self._c_expr(node.expression)
        return ""

    def _c_expr(self, node: ASTNode) -> str:
        if isinstance(node, Literal):
            if node.type_name == "bool":
                return "true" if node.value else "false"
            if node.type_name == "string":
                escaped = (
                    str(node.value)
                    .replace("\\", "\\\\")
                    .replace('"', '\\"')
                    .replace("\n", "\\n")
                )
                return f'"{escaped}"'
            return str(node.value)
        if isinstance(node, Identifier):
            return node.name
        if isinstance(node, UnaryOp):
            op = "!" if node.op == "not" else "-"
            return f"({op}{self._c_expr(node.operand)})"
        if isinstance(node, BinaryOp):
            op_map = {"and": "&&", "or": "||"}
            op = op_map.get(node.op, node.op)
            return f"({self._c_expr(node.left)} {op} {self._c_expr(node.right)})"
        if isinstance(node, CallExpr):
            args = ", ".join(self._c_expr(a) for a in node.arguments)
            return f"{node.callee}({args})"
        return ""

    @staticmethod
    def _c_type(t: str) -> str:
        return {
            "int": "int",
            "float": "double",
            "bool": "bool",
            "string": "const char*",
            "void": "void",
        }.get(t, "int")

    # ---------------- JavaScript ----------------

    def _gen_js(self, program: Program) -> str:
        lines: list[str] = ["// Translated to JavaScript by TransLang Compiler", ""]
        for stmt in program.statements:
            lines.extend(self._js_stmt(stmt, 0))
        return "\n".join(lines).rstrip() + "\n"

    def _js_stmt(self, node: ASTNode, indent: int) -> list[str]:
        pad = "  " * indent
        if isinstance(node, FunctionDecl):
            params = ", ".join(p.name for p in node.params)
            out = [f"{pad}function {node.name}({params}) {{"]
            for s in node.body.statements:
                out.extend(self._js_stmt(s, indent + 1))
            out.append(f"{pad}}}")
            out.append("")
            return out
        if isinstance(node, Block):
            out = [f"{pad}{{"]
            for s in node.statements:
                out.extend(self._js_stmt(s, indent + 1))
            out.append(f"{pad}}}")
            return out
        if isinstance(node, VarDecl):
            return [f"{pad}let {node.name} = {self._js_expr(node.initializer)};"]
        if isinstance(node, Assign):
            return [f"{pad}{node.name} = {self._js_expr(node.value)};"]
        if isinstance(node, PrintStmt):
            args = ", ".join(self._js_expr(e) for e in node.expressions)
            return [f"{pad}console.log({args});"]
        if isinstance(node, ReturnStmt):
            if node.value is None:
                return [f"{pad}return;"]
            return [f"{pad}return {self._js_expr(node.value)};"]
        if isinstance(node, ExprStmt):
            return [f"{pad}{self._js_expr(node.expression)};"]
        if isinstance(node, IfStmt):
            out = [f"{pad}if ({self._js_expr(node.condition)}) {{"]
            for s in node.then_block.statements:
                out.extend(self._js_stmt(s, indent + 1))
            out.append(f"{pad}}}")
            for b in node.elif_branches:
                out.append(f"{pad}else if ({self._js_expr(b.condition)}) {{")
                for s in b.body.statements:
                    out.extend(self._js_stmt(s, indent + 1))
                out.append(f"{pad}}}")
            if node.else_block is not None:
                out.append(f"{pad}else {{")
                for s in node.else_block.statements:
                    out.extend(self._js_stmt(s, indent + 1))
                out.append(f"{pad}}}")
            return out
        if isinstance(node, WhileStmt):
            out = [f"{pad}while ({self._js_expr(node.condition)}) {{"]
            for s in node.body.statements:
                out.extend(self._js_stmt(s, indent + 1))
            out.append(f"{pad}}}")
            return out
        if isinstance(node, ForStmt):
            init = self._js_inline_stmt(node.init) if node.init else ""
            cond = self._js_expr(node.condition) if node.condition else ""
            upd = self._js_inline_stmt(node.update) if node.update else ""
            out = [f"{pad}for ({init}; {cond}; {upd}) {{"]
            for s in node.body.statements:
                out.extend(self._js_stmt(s, indent + 1))
            out.append(f"{pad}}}")
            return out
        return []

    def _js_inline_stmt(self, node: ASTNode) -> str:
        if isinstance(node, VarDecl):
            return f"let {node.name} = {self._js_expr(node.initializer)}"
        if isinstance(node, Assign):
            return f"{node.name} = {self._js_expr(node.value)}"
        if isinstance(node, ExprStmt):
            return self._js_expr(node.expression)
        return ""

    def _js_expr(self, node: ASTNode) -> str:
        if isinstance(node, Literal):
            if node.type_name == "bool":
                return "true" if node.value else "false"
            if node.type_name == "string":
                escaped = (
                    str(node.value)
                    .replace("\\", "\\\\")
                    .replace('"', '\\"')
                    .replace("\n", "\\n")
                )
                return f'"{escaped}"'
            return str(node.value)
        if isinstance(node, Identifier):
            return node.name
        if isinstance(node, UnaryOp):
            op = "!" if node.op == "not" else "-"
            return f"({op}{self._js_expr(node.operand)})"
        if isinstance(node, BinaryOp):
            op_map = {"and": "&&", "or": "||", "==": "===", "!=": "!=="}
            op = op_map.get(node.op, node.op)
            expr = f"({self._js_expr(node.left)} {op} {self._js_expr(node.right)})"
            if (
                node.op == "/"
                and self.expr_types.get(id(node.left)) == "int"
                and self.expr_types.get(id(node.right)) == "int"
            ):
                return f"Math.trunc{expr}"
            return expr
        if isinstance(node, CallExpr):
            args = ", ".join(self._js_expr(a) for a in node.arguments)
            return f"{node.callee}({args})"
        return ""

    # ---------------- Java ----------------

    def _gen_java(self, program: Program) -> str:
        lines: list[str] = [
            "// Translated to Java by TransLang Compiler",
            "public class Main {",
        ]
        functions = [s for s in program.statements if isinstance(s, FunctionDecl)]
        top_level = [s for s in program.statements if not isinstance(s, FunctionDecl)]

        for fn in functions:
            lines.extend(self._java_stmt(fn, 1))
            lines.append("")

        lines.append("    public static void main(String[] args) {")
        for stmt in top_level:
            lines.extend(self._java_stmt(stmt, 2))
        lines.append("    }")
        lines.append("}")
        return "\n".join(lines) + "\n"

    def _java_stmt(self, node: ASTNode, indent: int) -> list[str]:
        pad = "    " * indent
        if isinstance(node, FunctionDecl):
            params = ", ".join(
                f"{self._java_type(p.type_name)} {p.name}" for p in node.params
            )
            ret = self._java_type(node.return_type)
            out = [f"{pad}public static {ret} {node.name}({params}) {{"]
            for s in node.body.statements:
                out.extend(self._java_stmt(s, indent + 1))
            out.append(f"{pad}}}")
            return out
        if isinstance(node, Block):
            out = [f"{pad}{{"]
            for s in node.statements:
                out.extend(self._java_stmt(s, indent + 1))
            out.append(f"{pad}}}")
            return out
        if isinstance(node, VarDecl):
            t = self._java_type(self.expr_types.get(id(node), "int"))
            return [f"{pad}{t} {node.name} = {self._java_expr(node.initializer)};"]
        if isinstance(node, Assign):
            return [f"{pad}{node.name} = {self._java_expr(node.value)};"]
        if isinstance(node, PrintStmt):
            if not node.expressions:
                return [f"{pad}System.out.println();"]
            joined = ' + " " + '.join(
                f"String.valueOf({self._java_expr(e)})" for e in node.expressions
            )
            return [f"{pad}System.out.println({joined});"]
        if isinstance(node, ReturnStmt):
            if node.value is None:
                return [f"{pad}return;"]
            return [f"{pad}return {self._java_expr(node.value)};"]
        if isinstance(node, ExprStmt):
            return [f"{pad}{self._java_expr(node.expression)};"]
        if isinstance(node, IfStmt):
            out = [f"{pad}if ({self._java_expr(node.condition)}) {{"]
            for s in node.then_block.statements:
                out.extend(self._java_stmt(s, indent + 1))
            out.append(f"{pad}}}")
            for b in node.elif_branches:
                out.append(f"{pad}else if ({self._java_expr(b.condition)}) {{")
                for s in b.body.statements:
                    out.extend(self._java_stmt(s, indent + 1))
                out.append(f"{pad}}}")
            if node.else_block is not None:
                out.append(f"{pad}else {{")
                for s in node.else_block.statements:
                    out.extend(self._java_stmt(s, indent + 1))
                out.append(f"{pad}}}")
            return out
        if isinstance(node, WhileStmt):
            out = [f"{pad}while ({self._java_expr(node.condition)}) {{"]
            for s in node.body.statements:
                out.extend(self._java_stmt(s, indent + 1))
            out.append(f"{pad}}}")
            return out
        if isinstance(node, ForStmt):
            init = self._java_inline_stmt(node.init) if node.init else ""
            cond = self._java_expr(node.condition) if node.condition else ""
            upd = self._java_inline_stmt(node.update) if node.update else ""
            out = [f"{pad}for ({init}; {cond}; {upd}) {{"]
            for s in node.body.statements:
                out.extend(self._java_stmt(s, indent + 1))
            out.append(f"{pad}}}")
            return out
        return []

    def _java_inline_stmt(self, node: ASTNode) -> str:
        if isinstance(node, VarDecl):
            t = self._java_type(self.expr_types.get(id(node), "int"))
            return f"{t} {node.name} = {self._java_expr(node.initializer)}"
        if isinstance(node, Assign):
            return f"{node.name} = {self._java_expr(node.value)}"
        if isinstance(node, ExprStmt):
            return self._java_expr(node.expression)
        return ""

    def _java_expr(self, node: ASTNode) -> str:
        if isinstance(node, Literal):
            if node.type_name == "bool":
                return "true" if node.value else "false"
            if node.type_name == "string":
                escaped = (
                    str(node.value)
                    .replace("\\", "\\\\")
                    .replace('"', '\\"')
                    .replace("\n", "\\n")
                )
                return f'"{escaped}"'
            return str(node.value)
        if isinstance(node, Identifier):
            return node.name
        if isinstance(node, UnaryOp):
            op = "!" if node.op == "not" else "-"
            return f"({op}{self._java_expr(node.operand)})"
        if isinstance(node, BinaryOp):
            if (
                node.op in ("==", "!=")
                and self.expr_types.get(id(node.left)) == "string"
            ):
                base = f"{self._java_expr(node.left)}.equals({self._java_expr(node.right)})"
                return f"!{base}" if node.op == "!=" else base
            op_map = {"and": "&&", "or": "||"}
            op = op_map.get(node.op, node.op)
            return f"({self._java_expr(node.left)} {op} {self._java_expr(node.right)})"
        if isinstance(node, CallExpr):
            args = ", ".join(self._java_expr(a) for a in node.arguments)
            return f"{node.callee}({args})"
        return ""

    @staticmethod
    def _java_type(t: str) -> str:
        return {
            "int": "int",
            "float": "double",
            "bool": "boolean",
            "string": "String",
            "void": "void",
        }.get(t, "int")
