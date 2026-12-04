import pytest

from minilang.tac import OptResult
from minilang.tac_parser import parse_tac
from tests.equivalence import assert_equivalent, run_source


@pytest.mark.parametrize(
    ("original_code", "optimized_code"),
    [("x = 2 + 3\nprint x", "print 5"), ("unused = 1 / 0", "unused = 1 % 0")],
)
def test_assert_equivalent_accepts_matching_outcomes(original_code, optimized_code):
    original = parse_tac(original_code)
    optimized = parse_tac(optimized_code)

    def fake_optimize(instrs):
        assert instrs is original
        return OptResult(optimized, {}, len(instrs), len(optimized))

    assert_equivalent(original, fake_optimize)


@pytest.mark.parametrize(
    ("original_code", "optimized_code"),
    [("print 5", "print 6"), ("unused = 1 / 0", ""), ("", "unused = 1 / 0")],
)
def test_assert_equivalent_rejects_different_outcomes(original_code, optimized_code):
    original = parse_tac(original_code)
    optimized = parse_tac(optimized_code)

    def fake_optimize(instrs):
        return OptResult(optimized, {}, len(instrs), len(optimized))

    with pytest.raises(AssertionError):
        assert_equivalent(original, fake_optimize)


def test_run_source_respects_operator_precedence():
    assert run_source("print(2 + 3 * 4); print((2 + 3) * 4);") == ["14", "20"]
