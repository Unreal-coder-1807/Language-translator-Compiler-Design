"""Command-line interface for the MiniLang compiler."""

import argparse
import sys
from pathlib import Path

from .ast_printer import format_ast
from .diagnostics import MiniLangSyntaxError
from .parser import parse
from .pipeline import compile_source
from .tac import format_tac


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(prog="minilang", description="Analyze and optimize MiniLang.")
    parser.add_argument("file", metavar="FILE", type=Path, help="MiniLang source file")
    parser.add_argument("--no-opt", action="store_true", help="skip optimization")
    parser.add_argument("--tac", action="store_true", help="show TAC listings")
    parser.add_argument("--ast", action="store_true", help="show the abstract syntax tree")
    parser.add_argument("--stats", action="store_true", help="show per-pass change counts")
    try:
        args = parser.parse_args(argv)
    except SystemExit as exit_status:
        return exit_status.code

    try:
        source = args.file.read_text(encoding="utf-8")
    except (OSError, UnicodeError) as error:
        print(f"minilang: cannot read {args.file}: {error}", file=sys.stderr)
        return 2

    result = compile_source(source, optimize_code=not args.no_opt)
    for diagnostic in result.diagnostics:
        print(diagnostic.format())

    if args.ast:
        try:
            print(format_ast(parse(source)))
        except MiniLangSyntaxError:
            pass  # The pipeline already reported the parse error.

    if not result.ok:
        return 1

    for stage, instrs in (("before", result.tac_before), ("after", result.tac_after)):
        print(f"TAC {stage} ({len(instrs)} instructions)")
        if args.tac and instrs:
            print(format_tac(instrs))

    if args.stats:
        print("Optimization statistics:")
        if result.stats:
            width = max(len(name) for name in result.stats)
            print(f"{'Pass':<{width}}  Changes")
            for name, changes in result.stats.items():
                print(f"{name:<{width}}  {changes:>7}")
        else:
            print("Optimization disabled.")

    print("Program output:")
    for line in result.output_after or []:
        print(line)
    if result.runtime_error is not None:
        print(f"Runtime error: {result.runtime_error}")
    print("Equivalence check: PASSED" if result.equivalent else "Equivalence check: FAILED")
    return 0 if result.runtime_error is None and result.equivalent else 1


if __name__ == "__main__":
    sys.exit(main())
