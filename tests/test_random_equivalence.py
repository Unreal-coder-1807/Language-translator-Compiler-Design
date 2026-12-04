"""Exercise optimizer equivalence on reproducible, terminating MiniLang programs."""

from random import Random
from textwrap import indent

import pytest

from minilang.pipeline import compile_source


SEEDS = Random(12005).sample(range(1_000_000), 200)


def make_program(seed: int) -> str:
    rng = Random(seed)
    counter_count = 0

    def integer(names):
        left = rng.choice(names)
        op = rng.choice(("+", "-", "*", "/", "%"))
        if op in ("/", "%"):
            right = str(rng.choice((-3, -1, 1, 2, 5)))
        elif op == "*":
            right = str(rng.randint(-2, 2))
        else:
            right = rng.choice((*names, str(rng.randint(-5, 5))))
        return f"({left} {op} {right})"

    def condition(names):
        op = rng.choice(("<", ">=", "==", "!="))
        comparison = f"({integer(names)} {op} {rng.randint(-5, 5)})"
        return rng.choice((
            "flag", "!flag", comparison, f"flag && {comparison}", f"!flag || {comparison}",
        ))

    def block(names, depth):
        kinds = ("assign", "print", "if", "while") if depth else ("assign", "print")
        body = [statement(rng.choice(kinds), names, depth) for _ in range(rng.randint(1, 3))]
        return indent("\n".join(body), "    ")

    def statement(kind, names, depth):
        nonlocal counter_count
        if kind == "assign":
            target = rng.choice(("x", "y", "flag"))
            expr = condition(names) if target == "flag" else integer(names)
            return f"{target} = {expr};"
        if kind == "print":
            expr = rng.choice((integer, condition))(names)
            return f"print({expr});"
        if kind == "if":
            return (f"if ({condition(names)}) {{\n{block(names, depth - 1)}\n}} else {{\n"
                    f"{block(names, depth - 1)}\n}}")
        # Generated assignments can read counters but only this increment writes them.
        counter_count += 1
        counter = f"i{counter_count}"
        limit = rng.randint(0, 4)
        body = block((*names, counter), depth - 1)
        return (f"int {counter} = 0;\nwhile ({counter} < {limit}) {{\n{body}\n"
                f"    {counter} = {counter} + 1;\n}}")

    lines = [
        f"int x = {rng.randint(-8, 8)};",
        f"int y = {rng.randint(-8, 8)};",
        f"bool flag = {rng.choice(('true', 'false'))};",
    ]
    kinds = ["assign", "if", "while", "print"]
    rng.shuffle(kinds)
    lines.extend(statement(kind, ("x", "y"), 2) for kind in kinds)
    lines.extend(("print(x);", "print(y);", "print(flag);"))
    return "\n".join(lines)


@pytest.mark.parametrize("seed", SEEDS)
def test_random_equivalence(seed):
    source = make_program(seed)
    result = compile_source(source)
    assert result.ok, (result.diagnostics, source)
    assert result.runtime_error is None, (result.runtime_error, source)
    assert result.output_before, source
    assert result.output_before == result.output_after, source
    assert result.equivalent is True, source
