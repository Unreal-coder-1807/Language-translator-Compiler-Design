from importlib import import_module

import pytest

from minilang import tac
from minilang.diagnostics import Diagnostic, MiniLangSyntaxError
from minilang.ops import MiniLangRuntimeError, eval_binop, eval_unop


def test_diagnostic_format():
    diagnostic = Diagnostic("L6", "warning", "variable 'unused' is declared but never used", 3, 5)
    assert diagnostic.format() == "line 3, col 5: warning L6: variable 'unused' is declared but never used"


def test_syntax_error_carries_diagnostic():
    diagnostic = Diagnostic("E-SYNTAX", "error", "expected ';'", 1, 9)
    error = MiniLangSyntaxError(diagnostic)
    assert error.diagnostic is diagnostic
    assert str(error) == diagnostic.format()


def test_format_tac():
    instrs = [
        tac.Label("L1"),
        tac.Assign("flag", tac.Const(True)),
        tac.BinOp("_t1", "+", tac.Name("x"), tac.Const(-2)),
        tac.UnOp("_t2", "-", tac.Name("_t1")),
        tac.IfFalse(tac.Name("flag"), "L2"),
        tac.Print(tac.Const(False)),
        tac.Jump("L1"),
        tac.Label("L2"),
    ]
    expected = (
        "L1:\n"
        "  flag = true\n"
        "  _t1 = x + -2\n"
        "  _t2 = -_t1\n"
        "  ifFalse flag goto L2\n"
        "  print false\n"
        "  goto L1\n"
        "L2:"
    )
    assert tac.format_tac(instrs) == expected
    assert [tac.format_instr(i) for i in instrs] == expected.splitlines()
    assert tac.format_tac([]) == ""


@pytest.mark.parametrize(("a", "b", "quotient", "remainder"), [
    (7, 3, 2, 1),
    (-7, 3, -2, -1),
    (7, -3, -2, 1),
    (-7, -3, 2, -1),
    (-1, 3, 0, -1),
    (-(3 * 10**400 + 2), 3, -(10**400), -2),
])
def test_integer_division_and_remainder(a, b, quotient, remainder):
    assert eval_binop("/", a, b) == quotient
    assert eval_binop("%", a, b) == remainder


@pytest.mark.parametrize("op", ["/", "%"])
def test_zero_divisor(op):
    with pytest.raises(MiniLangRuntimeError):
        eval_binop(op, 1, 0)


@pytest.mark.parametrize(("op", "expected"), [("+", 9), ("-", 3), ("*", 18)])
def test_arithmetic(op, expected):
    assert eval_binop(op, 6, 3) == expected


@pytest.mark.parametrize(("op", "a", "b", "expected"), [
    ("<", 2, 2, False), ("<=", 2, 2, True),
    (">", 4, 4, False), (">=", 4, 4, True),
    ("==", 3, 3, True), ("!=", True, True, False),
    ("&&", True, False, False), ("||", False, True, True),
])
def test_boolean_results(op, a, b, expected):
    assert eval_binop(op, a, b) is expected


def test_unary_operators():
    assert eval_unop("-", 7) == -7
    assert eval_unop("!", False) is True
    assert eval_unop("!", True) is False


@pytest.mark.parametrize("module", [
    "lexer", "parser", "ast_printer", "semantic", "lint", "tacgen",
    "tac_parser", "optimizer", "interpreter", "pipeline", "cli",
])
def test_phase_import(module):
    import_module(f"minilang.{module}")
