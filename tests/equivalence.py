"""Shared helpers for checking optimizer behavior in tests."""

from collections.abc import Callable

from minilang import optimizer
from minilang.interpreter import run
from minilang.ops import MiniLangRuntimeError
from minilang.parser import parse
from minilang.tac import Instr, OptResult
from minilang.tacgen import generate


def assert_equivalent(
    instrs: list[Instr],
    optimize: Callable[[list[Instr]], OptResult] | None = None,
) -> None:
    """Assert that optimization preserves printed lines or the runtime error type."""
    if optimize is None:
        optimize = optimizer.optimize
    original = _outcome(instrs)
    optimized = _outcome(optimize(instrs).instrs)
    assert optimized == original


def _outcome(instrs: list[Instr]) -> list[str] | type[MiniLangRuntimeError]:
    try:
        return run(instrs)
    except MiniLangRuntimeError as error:
        return type(error)


def run_source(source: str) -> list[str]:
    """Parse, lower and execute MiniLang source."""
    return run(generate(parse(source)))
