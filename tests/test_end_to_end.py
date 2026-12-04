"""Check the public compiler pipeline against saved MiniLang programs."""

from pathlib import Path

import pytest

from minilang import pipeline
from minilang.tac import Const, Print


CASES = Path(__file__).with_name("e2e_cases")
WARNINGS = {"L6", "L7"}
RUNTIME_ERRORS = {"division_by_zero": "Zero divisor for /"}


@pytest.mark.parametrize("path", sorted(CASES.glob("*.ml")), ids=lambda path: path.stem)
def test_saved_program(path):
    result = pipeline.compile_source(path.read_text(encoding="utf-8"))
    diagnostics = path.with_suffix(".diag").read_text(encoding="utf-8").splitlines()
    assert [f"{d.code} {d.line}" for d in result.diagnostics] == diagnostics
    codes = [line.split()[0] for line in diagnostics]
    assert [d.severity for d in result.diagnostics] == [
        "warning" if code in WARNINGS else "error" for code in codes
    ]

    out = path.with_suffix(".out")
    if any(code not in WARNINGS for code in codes):
        assert not out.exists()
        assert not result.ok
        assert result.tac_before == result.tac_after == []
        assert result.output_before is result.output_after is result.equivalent is None
        assert result.runtime_error is None
        return

    assert result.ok
    assert result.equivalent is True
    assert result.runtime_error == RUNTIME_ERRORS.get(path.stem)
    if path.stem in RUNTIME_ERRORS:
        assert not out.exists()
        assert result.output_before is result.output_after is None
    else:
        expected = out.read_text(encoding="utf-8").splitlines()
        assert result.output_before == result.output_after == expected

    if path.stem == "single_print":
        assert len(result.tac_before) > 1
        assert result.tac_after == [Print(Const(40))]


def test_long_arithmetic_chain():
    terms = 1500
    expr = " + ".join(["n"] * terms)
    source = f"int n = 1; while (n < 2) {{ n = n + 1; }} print({expr});"
    result = pipeline.compile_source(source)
    assert result.diagnostics == []
    assert result.output_before == result.output_after == [str(2 * terms)]
    assert result.equivalent is True


def test_deeply_nested_branches():
    depth = 1500
    source = "if (true) {" * depth + "print(17);" + "}" * depth
    result = pipeline.compile_source(source)
    assert result.diagnostics == []
    assert result.output_before == result.output_after == ["17"]
    assert result.equivalent is True
