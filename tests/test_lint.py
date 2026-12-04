from pathlib import Path

import pytest

from minilang.diagnostics import Diagnostic
from minilang.lint import const_eval, run_lint
from minilang.parser import parse
from minilang.semantic import analyze
from tests.conftest import read_example


CASES = Path(__file__).with_name("lint_cases")


@pytest.mark.parametrize("source_path", sorted(CASES.glob("*.ml")), ids=lambda path: path.stem)
def test_lint_case(source_path):
    expected = source_path.with_suffix(".expect").read_text(encoding="utf-8").splitlines()
    diagnostics = analyze(parse(source_path.read_text(encoding="utf-8")))
    assert [f"{diag.code} {diag.line}" for diag in diagnostics] == expected


@pytest.mark.parametrize(
    "example, expected",
    [("running", [("L6", 3)]), ("unreachable", [("L7", 2)]), ("loop", []), ("branch", [])],
)
def test_shared_examples(example, expected):
    diagnostics = analyze(parse(read_example(example)))
    assert [(diag.code, diag.line) for diag in diagnostics] == expected


def test_writes_only_warn_once_at_the_declaration():
    program = parse("\n  int x = 1;\n  x = 2;\n  { x = 3; }")
    assert analyze(program) == [
        Diagnostic("L6", "warning", "variable 'x' is declared but never used", 2, 3)
    ]


def test_a_read_in_a_nested_scope_uses_the_outer_binding():
    assert analyze(parse("int x = 1; { int y = x; print(y); }")) == []


def test_sibling_scopes_have_independent_read_flags():
    program = parse("{ int x = 1; print(x); }\n{ int x = 2; }")
    assert analyze(program) == [
        Diagnostic("L6", "warning", "variable 'x' is declared but never used", 2, 3)
    ]


def test_a_read_before_assignment_counts_as_a_read():
    assert [diag.code for diag in analyze(parse("int x; print(x);"))] == ["L5"]


@pytest.mark.parametrize(
    "source, condition, line, col",
    [
        ("if (1 > 2) {\n  print(1); print(2);\n}", "false", 2, 3),
        ("if (!false) { print(1); } else {\n    print(2); print(3);\n}", "true", 2, 5),
        ("while (true && false) {\n  print(1); print(2);\n}", "false", 2, 3),
        ("while (-3 / 2 == -1) { }\n  print(1);\n  print(2);", "true", 2, 3),
    ],
)
def test_l7_points_to_the_first_unreachable_statement(source, condition, line, col):
    assert analyze(parse(source)) == [
        Diagnostic("L7", "warning", f"unreachable code: condition is always {condition}", line, col)
    ]


def test_true_loop_warns_only_inside_its_own_statement_list():
    program = parse("{\n  while (true) {}\n  print(1);\n}\nprint(2);")
    assert [(diag.code, diag.line) for diag in analyze(program)] == [("L7", 3)]


def test_nested_condition_is_checked_in_a_reachable_branch():
    program = parse("if (true) {\n  while (false) {\n    print(1);\n  }\n}")
    assert [(diag.code, diag.line) for diag in analyze(program)] == [("L7", 3)]


def test_empty_unreachable_blocks_have_no_statement_to_report():
    program = parse("if (false) {} if (true) {} else {} while (false) {} while (true) {}")
    assert analyze(program) == []


def test_variable_and_non_boolean_conditions_do_not_fold_into_warnings():
    program = parse("bool b = false; if (true || b) {} else { print(0); } if (0) { print(1); }")
    assert [diag.code for diag in analyze(program)] == ["L4"]


def test_warnings_and_errors_are_sorted_by_line_then_column():
    program = parse("print(missing); int x;\nif (false) { print(other); }")
    assert [(diag.code, diag.line, diag.col) for diag in analyze(program)] == [
        ("L1", 1, 7), ("L6", 1, 17), ("L7", 2, 14), ("L1", 2, 20)
    ]


def test_run_lint_on_a_fresh_program_returns_only_warnings():
    program = parse("int x;\nif (false) { print(missing); }")
    assert [(diag.code, diag.line) for diag in run_lint(program)] == [("L6", 1), ("L7", 2)]


@pytest.mark.parametrize(
    "expression, expected",
    [
        ("-7 / 3", -2),
        ("-7 % 3", -1),
        ("1 - 1", 0),
        ("!(3 <= 3) || false", False),
        ("2 * 3 == 6 && !false", True),
        ("x + 1", None),
        ("true || x", None),
        ("1 / 0", None),
        ("1 % (3 - 3)", None),
        ("true || (1 / 0 == 0)", None),
    ],
)
def test_const_eval(expression, expected):
    expr = parse(f"print({expression});").statements[0].value
    result = const_eval(expr)
    assert result == expected
    assert type(result) is type(expected)
