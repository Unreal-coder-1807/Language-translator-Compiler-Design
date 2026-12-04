from pathlib import Path

import pytest

from minilang import ops, optimizer
from minilang.interpreter import run
from minilang.tac import Assign, Const, OptResult, format_tac
from minilang.tac_parser import parse_tac
from tests.equivalence import assert_equivalent


CASES = Path(__file__).with_name("opt_cases")
INPUTS = sorted(path for path in CASES.glob("*.tac") if not path.name.endswith(".expected.tac"))


@pytest.mark.parametrize("path", INPUTS, ids=lambda path: path.stem)
def test_tac_case(path):
    text = path.read_text(encoding="utf-8")
    header = text.splitlines()[0]
    assert header.startswith("# pass: ")
    name = header.removeprefix("# pass: ")
    instrs = parse_tac(text)
    original = instrs.copy()
    expected = path.with_suffix(".expected.tac").read_text(encoding="utf-8").rstrip("\n")

    if name == "optimize":
        result = optimizer.optimize(instrs)
    else:
        after, changes = getattr(optimizer, name)(instrs)
        result = OptResult(after, {name: changes}, len(instrs), len(after))
        if name in ("folding", "propagation", "simplification"):
            assert changes == sum(a != b for a, b in zip(original, after, strict=True))
        else:
            assert changes == 0  # Both B4 placeholders pass their input through.
        assert_equivalent(original, lambda _: result)

    assert instrs == original
    assert format_tac(result.instrs) == expected
    assert_equivalent(original)


@pytest.mark.parametrize(("op", "a", "b"), [
    ("+", 8, 3), ("-", 8, 3), ("*", 8, -3),
    ("/", -7, 3), ("%", 7, -3), ("/", 10**60 + 5, -3),
    ("<", 2, 2), ("<=", 2, 2), (">", -1, -2), (">=", -2, -1),
    ("==", True, False), ("!=", 1, 0), ("&&", True, False), ("||", False, True),
])
def test_binary_folding_matches_ops_and_interpreter(op, a, b):
    code = f"x = {str(a).lower()} {op} {str(b).lower()}\nprint x"
    check_folded_value(code, ops.eval_binop(op, a, b))


@pytest.mark.parametrize(("op", "a"), [("-", -7), ("!", False), ("!", True)])
def test_unary_folding_matches_ops_and_interpreter(op, a):
    check_folded_value(f"x = {op}{str(a).lower()}\nprint x", ops.eval_unop(op, a))


def check_folded_value(code, expected):
    instrs = parse_tac(code)
    after, changes = optimizer.folding(instrs)
    assert changes == 1
    assert after[0] == Assign("x", Const(expected))
    assert type(after[0].src.value) is type(expected)  # Python has True == 1.
    assert run(instrs) == run(after) == [str(expected).lower()]
    assert_equivalent(instrs)


@pytest.mark.parametrize("op", ["/", "%"])
def test_zero_divisor_still_raises_even_if_result_is_unused(op):
    instrs = parse_tac(f"zero = 0\nunused = 7 {op} zero\nprint 3")
    result = optimizer.optimize(instrs)
    assert format_tac(result.instrs) == f"  zero = 0\n  unused = 7 {op} 0\n  print 3"
    assert result.stats["folding"] == 0
    with pytest.raises(ops.MiniLangRuntimeError, match="Zero divisor"):
        run(result.instrs)
    assert_equivalent(instrs)


@pytest.mark.parametrize("expr", ["x * 0", "0 * x", "x && false", "x || true"])
def test_simplification_keeps_eager_read_of_uninitialized_name(expr):
    instrs = parse_tac(f"x = {expr}\nprint x")
    assert optimizer.simplification(instrs) == (instrs, 0)
    assert_equivalent(instrs)


def test_optimize_accumulates_stats_until_stable():
    instrs = parse_tac((CASES / "multiple_rounds.tac").read_text(encoding="utf-8"))
    result = optimizer.optimize(instrs)
    assert result.stats == {
        "folding": 3, "propagation": 3, "simplification": 1, "branches": 0, "dead_code": 0,
    }
    assert result.before == result.after == 8
    stable = optimizer.optimize(result.instrs)
    assert stable.instrs == result.instrs
    assert all(count == 0 for count in stable.stats.values())
    assert_equivalent(instrs)


def test_empty_program_stops_after_one_unchanged_round(monkeypatch):
    rounds = 0
    original_pass = optimizer.dead_code

    def counted_pass(instrs):
        nonlocal rounds
        rounds += 1
        return original_pass(instrs)

    monkeypatch.setattr(optimizer, "dead_code", counted_pass)
    instrs = parse_tac("")
    assert optimizer.optimize(instrs) == OptResult(
        [], {"folding": 0, "propagation": 0, "simplification": 0, "branches": 0, "dead_code": 0}, 0, 0
    )
    assert rounds == 1
    assert_equivalent(instrs)


def test_twenty_round_cap():
    # Each propagation exposes one more addition for folding in the next round.
    instrs = parse_tac("x = 2\n" + "x = x + 2\n" * 23 + "print x")
    result = optimizer.optimize(instrs)
    assert result.stats["folding"] == 19
    assert result.stats["propagation"] == 20
    assert format_tac(result.instrs[19:22]) == "  x = 40\n  x = 40 + 2\n  x = x + 2"
    assert_equivalent(instrs)
