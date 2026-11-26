"""CLI, REPL, and Web UI launcher for the Programming Language Translator System."""

from __future__ import annotations

import argparse
import os
import sys
from pathlib import Path

from translator.codegen import SUPPORTED_TARGETS
from translator.pipeline import translate_source
from translator.web_ui import serve_web_ui


def _print_stages(result) -> None:
    print("=== [1] TOKENS ===")
    for tok in result.tokens:
        if tok.type.name != "EOF":
            print(f"  {tok.line}:{tok.column:<3} {tok.type.name:<12} {tok.lexeme!r}")

    print("\n=== [2] ABSTRACT SYNTAX TREE (AST) ===")
    print(result.ast_text)

    print("\n=== [3] SYMBOL TABLE ===")
    for sym in result.symbols:
        params = f" params={sym.param_types}" if sym.param_types else ""
        print(
            f"  {sym.name:<14} kind={sym.kind:<9} type={sym.type_name:<7} scope={sym.scope_name}{params}"
        )

    print("\n=== [4] THREE-ADDRESS CODE (OPTIMIZED IR) ===")
    print(result.optimized_ir_text)


def run_file(
    file_path: Path,
    target: str,
    run_vm: bool,
    show_stages: bool,
    optimize: bool,
    out_path: Path | None,
) -> int:
    if not file_path.exists():
        print(f"Error: file not found: {file_path}", file=sys.stderr)
        return 1

    source = file_path.read_text(encoding="utf-8")
    result = translate_source(
        source, target=target, optimize=optimize, execute=run_vm
    )

    if not result.success:
        assert result.error is not None
        print(result.error.format(), file=sys.stderr)
        return 1

    if show_stages:
        _print_stages(result)
        print()

    print(f"=== [5] TRANSLATED CODE ({target.upper()}) ===")
    print(result.generated_code, end="")

    if out_path is not None:
        out_path.write_text(result.generated_code, encoding="utf-8")
        print(f"\nSaved translated code to {out_path}")

    if run_vm:
        print("\n=== [6] EXECUTION OUTPUT (TAC VM) ===")
        if result.output:
            print("\n".join(result.output))
        else:
            print("(no output)")

    return 0


def run_repl(target: str) -> int:
    print(f"TransLang Interactive REPL (target={target}). Type ':quit' to exit.")
    print("Tip: Enter a full statement ending with ';', e.g. let x: int = 2 + 3 * 4; print(x);")
    while True:
        try:
            line = input("tl> ").strip()
        except (EOFError, KeyboardInterrupt):
            print()
            return 0
        if not line:
            continue
        if line in (":quit", ":exit", "exit", "quit"):
            return 0
        res = translate_source(line, target=target, optimize=True, execute=True)
        if not res.success:
            assert res.error is not None
            print(res.error.format())
            continue
        print("--- Translated ---")
        print(res.generated_code.strip())
        if res.output:
            print("--- Output ---")
            print("\n".join(res.output))


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        description="TransLang — Programming Language Translator System"
    )
    parser.add_argument(
        "file",
        nargs="?",
        help="Path to source .tl file. If omitted and no mode flag is passed, starts the Web UI.",
    )
    parser.add_argument(
        "-t",
        "--target",
        choices=SUPPORTED_TARGETS,
        default="python",
        help="Target programming language (default: python)",
    )
    parser.add_argument(
        "-r",
        "--run",
        action="store_true",
        help="Execute the program on the built-in TAC Virtual Machine",
    )
    parser.add_argument(
        "-s",
        "--stages",
        action="store_true",
        help="Print Tokens, AST, Symbol Table, and TAC IR",
    )
    parser.add_argument(
        "--no-opt",
        action="store_true",
        help="Disable IR constant folding & dead-code optimization",
    )
    parser.add_argument(
        "-o",
        "--output",
        type=Path,
        help="Write generated code to a file",
    )
    parser.add_argument(
        "--repl",
        action="store_true",
        help="Launch interactive REPL mode",
    )
    default_port = int(os.environ.get("PORT", "8000"))
    in_cloud = bool(os.environ.get("PORT") or os.environ.get("RENDER"))
    default_host = "0.0.0.0" if in_cloud else "127.0.0.1"

    parser.add_argument(
        "--web",
        action="store_true",
        help="Launch the interactive Web UI IDE",
    )
    parser.add_argument(
        "--host",
        default=default_host,
        help=f"Host address for Web UI server (default: {default_host})",
    )
    parser.add_argument(
        "--port",
        type=int,
        default=default_port,
        help=f"Port for Web UI server (default: {default_port})",
    )
    parser.add_argument(
        "--no-browser",
        action="store_true",
        help="Do not auto-open browser when starting Web UI",
    )

    args = parser.parse_args(argv)

    if args.repl:
        return run_repl(args.target)

    if args.web or args.file is None:
        serve_web_ui(
            host=args.host,
            port=args.port,
            open_browser=not (args.no_browser or in_cloud),
        )
        return 0

    return run_file(
        file_path=Path(args.file),
        target=args.target,
        run_vm=args.run,
        show_stages=args.stages,
        optimize=not args.no_opt,
        out_path=args.output,
    )


if __name__ == "__main__":
    raise SystemExit(main())
