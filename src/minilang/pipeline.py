"""Compile MiniLang source and compare its TAC execution before and after optimization."""

from dataclasses import dataclass, field

from .diagnostics import Diagnostic, MiniLangSyntaxError
from .interpreter import run
from .ops import MiniLangRuntimeError
from .optimizer import optimize
from .parser import parse
from .semantic import analyze
from .tac import Instr
from .tacgen import generate


@dataclass
class CompileResult:
    """The result of compilation, with execution errors reported separately."""

    diagnostics: list[Diagnostic] = field(default_factory=list)
    ok: bool = False
    tac_before: list[Instr] = field(default_factory=list)
    tac_after: list[Instr] = field(default_factory=list)
    stats: dict[str, int] = field(default_factory=dict)
    output_before: list[str] | None = None
    output_after: list[str] | None = None
    equivalent: bool | None = None
    runtime_error: str | None = None


def _execute(instrs: list[Instr]) -> tuple[list[str] | None, str | None]:
    try:
        return run(instrs), None
    except MiniLangRuntimeError as error:
        return None, str(error)


def compile_source(source: str, optimize_code: bool = True) -> CompileResult:
    try:
        program = parse(source)
    except MiniLangSyntaxError as error:
        return CompileResult(diagnostics=[error.diagnostic])

    diagnostics = analyze(program)
    if any(d.severity == "error" for d in diagnostics):
        return CompileResult(diagnostics=diagnostics)

    before = generate(program)
    output_before, error_before = _execute(before)
    if optimize_code:
        optimized = optimize(before)
        after, stats = optimized.instrs, optimized.stats
        output_after, error_after = _execute(after)
    else:
        after, stats = before.copy(), {}
        output_after, error_after = output_before, error_before

    return CompileResult(
        diagnostics=diagnostics,
        ok=True,
        tac_before=before,
        tac_after=after,
        stats=stats,
        output_before=output_before,
        output_after=output_after,
        equivalent=(output_before, error_before) == (output_after, error_after),
        runtime_error=error_before if error_before is not None else error_after,
    )
