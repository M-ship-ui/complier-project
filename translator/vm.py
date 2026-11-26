"""Virtual Machine that executes Three-Address Code (TAC) IR instructions."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Optional

from .errors import VMRuntimeError
from .ir import IRInstruction, _eval_binop, _parse_const


@dataclass
class _CallFrame:
    return_ip: int
    locals: dict[str, object]
    target_var: Optional[str]


class TACVirtualMachine:
    """Stack-frame VM executing Three-Address Code with an infinite-loop guard."""

    def __init__(self, max_steps: int = 200_000) -> None:
        self.max_steps = max_steps

    def execute(self, instructions: list[IRInstruction]) -> list[str]:
        labels: dict[str, int] = {}
        functions: dict[str, tuple[int, list[str]]] = {}

        for idx, ins in enumerate(instructions):
            if ins.op == "LABEL":
                labels[str(ins.arg1)] = idx
            elif ins.op == "FUNC_BEGIN":
                functions[str(ins.arg1)] = (idx + 1, list(ins.arg2 or []))

        globals_env: dict[str, object] = {}
        call_stack: list[_CallFrame] = []
        param_queue: list[object] = []
        output: list[str] = []

        def current_env() -> dict[str, object]:
            return call_stack[-1].locals if call_stack else globals_env

        def resolve_val(operand: object) -> object:
            ok, const_val = _parse_const(operand)
            if ok:
                return const_val
            name = str(operand)
            if call_stack and name in call_stack[-1].locals:
                return call_stack[-1].locals[name]
            if name in globals_env:
                return globals_env[name]
            raise VMRuntimeError(f"Undefined runtime symbol '{name}'")

        ip = 0
        steps = 0
        n = len(instructions)

        while ip < n:
            steps += 1
            if steps > self.max_steps:
                raise VMRuntimeError(
                    f"Execution stopped: exceeded {self.max_steps} VM steps (possible infinite loop)"
                )

            ins = instructions[ip]
            op = ins.op

            if op in ("LABEL", "FUNC_BEGIN", "FUNC_END"):
                ip += 1
                continue

            if op == "GOTO":
                ip = labels[str(ins.arg1)]
                continue

            if op == "IF_FALSE":
                cond = resolve_val(ins.arg1)
                if not bool(cond):
                    ip = labels[str(ins.arg2)]
                    continue
                ip += 1
                continue

            if op == "ASSIGN":
                val = resolve_val(ins.arg1)
                assert ins.result is not None
                current_env()[ins.result] = val
                ip += 1
                continue

            if op == "UNOP":
                operand = resolve_val(ins.arg2)
                res = (not bool(operand)) if ins.arg1 == "not" else (-operand)  # type: ignore[operator]
                assert ins.result is not None
                current_env()[ins.result] = res
                ip += 1
                continue

            if op == "BINOP":
                left_tok, bin_op = ins.arg1
                lv = resolve_val(left_tok)
                rv = resolve_val(ins.arg2)
                if bin_op in ("/", "%") and rv == 0:
                    raise VMRuntimeError("Division or modulo by zero")
                ok, res = _eval_binop(bin_op, lv, rv)
                if not ok:
                    raise VMRuntimeError(f"Runtime failure evaluating '{bin_op}'")
                assert ins.result is not None
                current_env()[ins.result] = res
                ip += 1
                continue

            if op == "PARAM":
                param_queue.append(resolve_val(ins.arg1))
                ip += 1
                continue

            if op == "CALL":
                fn_name = str(ins.arg1)
                arg_count = int(ins.arg2)
                fn_entry, param_names = functions[fn_name]
                call_args = param_queue[-arg_count:] if arg_count > 0 else []
                if arg_count > 0:
                    del param_queue[-arg_count:]
                local_vars = dict(zip(param_names, call_args))
                call_stack.append(
                    _CallFrame(
                        return_ip=ip + 1,
                        locals=local_vars,
                        target_var=ins.result,
                    )
                )
                ip = fn_entry
                continue

            if op == "RETURN":
                ret_val = resolve_val(ins.arg1) if ins.arg1 is not None else None
                if not call_stack:
                    break
                frame = call_stack.pop()
                if frame.target_var is not None:
                    current_env()[frame.target_var] = ret_val
                ip = frame.return_ip
                continue

            if op == "PRINT":
                vals = [resolve_val(a) for a in (ins.arg1 or [])]
                formatted = " ".join(_format_runtime_val(v) for v in vals)
                output.append(formatted)
                ip += 1
                continue

            ip += 1

        return output


def _format_runtime_val(val: object) -> str:
    if isinstance(val, bool):
        return "true" if val else "false"
    if val is None:
        return "null"
    return str(val)
