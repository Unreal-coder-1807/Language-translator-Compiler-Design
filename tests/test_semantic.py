import pytest

from minilang import ast_nodes as ast
from minilang.diagnostics import Diagnostic
from minilang.parser import parse
from minilang.semantic import analyze
from tests.conftest import read_example


@pytest.mark.parametrize(
    "source, code, line, col, message",
    [
        ("\n  print(x);", "L1", 2, 9, "undeclared variable 'x'"),
        ("\n  x = 1;", "L1", 2, 3, "undeclared variable 'x'"),
        ("int x = 1;\n  int x; print(x);", "L2", 2, 3, "variable 'x' is already declared"),
        ("int x = true; print(x);", "L3", 1, 1, "cannot assign bool to int variable 'x'"),
        ("bool x;\n  x = 0; print(x);", "L3", 2, 3, "cannot assign int to bool variable 'x'"),
        ("if (5) { }", "L4", 1, 5, "condition must be bool, found int"),
        ("while (5) { }", "L4", 1, 8, "condition must be bool, found int"),
        ("int x;\nprint(x);", "L5", 2, 7, "variable 'x' is used before it is assigned"),
    ],
)
def test_isolated_error(source, code, line, col, message):
    assert analyze(parse(source)) == [Diagnostic(code, "error", message, line, col)]


def test_nested_redeclaration_preserves_outer_binding():
    program = parse("int x = 1;\n{ { bool x = true; } print(x + 1); }")
    assert analyze(program) == [
        Diagnostic("L2", "error", "variable 'x' is already declared", 2, 5)
    ]


def test_rejected_shadow_does_not_assign_the_outer_variable():
    program = parse("int x;\n{ { bool x = true; print(x); } }\nx = 1;")
    assert analyze(program) == [
        Diagnostic("L2", "error", "variable 'x' is already declared", 2, 5),
        Diagnostic("L5", "error", "variable 'x' is used before it is assigned", 2, 26),
    ]


def test_block_local_is_undeclared_after_block():
    program = parse("{ int x = 1; print(x); }\nprint(x);")
    assert analyze(program) == [Diagnostic("L1", "error", "undeclared variable 'x'", 2, 7)]


def test_sibling_scopes_can_reuse_a_name():
    program = parse("if (true) { int x = 1; print(x); } else { bool x = true; print(!x); }")
    assert analyze(program) == [
        Diagnostic("L7", "warning", "unreachable code: condition is always true", 1, 43)
    ]


@pytest.mark.parametrize(
    "statement, col", [("if (false) { x = 1; }", 21), ("while (false) { x = 1; }", 24)]
)
def test_earlier_write_to_outer_variable_counts_in_source_order(statement, col):
    assert analyze(parse(f"int x; {statement} print(x);")) == [
        Diagnostic("L7", "warning", "unreachable code: condition is always false", 1, col)
    ]


@pytest.mark.parametrize(
    "source, col",
    [("int x = x; print(x);", 9), ("int x; x = x; print(x);", 12), ("int x; x = x + 1;", 12)],
)
def test_rhs_read_precedes_its_own_write(source, col):
    assert analyze(parse(source)) == [
        Diagnostic("L5", "error", "variable 'x' is used before it is assigned", 1, col)
    ]


def test_deeply_nested_parentheses_and_prefix_operators_get_types():
    depth = 1500
    source = "print(" + "(" * depth + "!" * depth + "true" + ")" * depth + ");"
    program = parse(source)

    assert analyze(program) == []
    expr = program.statements[0].value
    for index in range(depth):
        assert isinstance(expr, ast.Unary)
        assert (expr.op, expr.type, expr.col) == ("!", "bool", depth + index + 7)
        expr = expr.operand
    assert isinstance(expr, ast.BoolLit)
    assert expr.type == "bool"


def test_types_on_every_expression_in_clean_program():
    program = parse("int n = -1; bool b = !(n < 2) || false; print(b);")
    assert analyze(program) == []
    negation, boolean, output = program.statements
    assert negation.init.type == negation.init.operand.type == "int"
    disjunction = boolean.init
    comparison = disjunction.left.operand
    assert disjunction.type == disjunction.left.type == disjunction.right.type == "bool"
    assert comparison.type == "bool"
    assert comparison.left.type == comparison.right.type == "int"
    assert output.value.type == "bool"


@pytest.mark.parametrize(
    "op, operand, result, bad_operand",
    [
        *((op, "2", "int", "false") for op in ("+", "-", "*", "/", "%")),
        *((op, "2", "bool", "false") for op in ("<", "<=", ">", ">=")),
        *((op, "2", "bool", "false") for op in ("==", "!=")),
        *((op, "true", "bool", "2") for op in ("==", "!=", "&&", "||")),
    ],
)
def test_binary_operator_types(op, operand, result, bad_operand):
    program = parse(f"print({operand} {op} {operand}); print({operand} {op} {bad_operand});")
    valid, invalid = (stmt.value for stmt in program.statements)
    errors = analyze(program)
    assert [(d.code, d.line, d.col) for d in errors] == [("L3", invalid.line, invalid.col)]
    assert valid.type == result
    assert invalid.type is None


@pytest.mark.parametrize("expression", ["!1", "-true"])
def test_invalid_unary_operator(expression):
    program = parse(f"print({expression});")
    assert [(d.code, d.line, d.col) for d in analyze(program)] == [("L3", 1, 7)]
    assert program.statements[0].value.type is None


def test_unknown_type_propagates_without_cascading_errors():
    program = parse("if (!(missing + 1)) { }")
    assert analyze(program) == [
        Diagnostic("L1", "error", "undeclared variable 'missing'", 1, 7)
    ]
    condition = program.statements[0].cond
    addition = condition.operand
    assert condition.type is addition.type is addition.left.type is None
    assert addition.right.type == "int"


def test_bad_operator_in_rhs_suppresses_assignment_error_and_counts_as_write():
    program = parse("bool x; x = 1 && 2; print(x);")
    assert analyze(program) == [
        Diagnostic("L3", "error", "operator '&&' requires bool operands, found int and int", 1, 13)
    ]


def test_both_operands_checked_and_independent_errors_sorted():
    program = parse("int x;\nif (1 + x) { print(a + b); }")
    assert [(d.code, d.line, d.col) for d in analyze(program)] == [
        ("L4", 2, 5), ("L5", 2, 9), ("L1", 2, 20), ("L1", 2, 24)
    ]


def test_errors_example_has_exact_diagnostics():
    assert analyze(parse(read_example("errors"))) == [
        Diagnostic("L1", "error", "undeclared variable 'missing'", 1, 7),
        Diagnostic("L3", "error", "operator '+' requires int operands, found bool and int", 2, 7),
        Diagnostic("L4", "error", "condition must be bool, found int", 3, 5),
    ]


@pytest.mark.parametrize("example", ["loop", "branch"])
def test_clean_example(example):
    assert analyze(parse(read_example(example))) == []
