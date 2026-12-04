import pytest

from minilang import ast_nodes as ast
from minilang.ast_printer import format_ast
from minilang.diagnostics import Diagnostic, MiniLangSyntaxError
from minilang.parser import parse


def test_multiplication_binds_more_tightly_than_addition():
    assert parse("print(1 + 2 * 3);").statements[0].value == ast.Binary(
        "+",
        ast.IntLit(1, line=1, col=7),
        ast.Binary(
            "*", ast.IntLit(2, line=1, col=11), ast.IntLit(3, line=1, col=15),
            line=1, col=11,
        ),
        line=1, col=7,
    )


def test_subtraction_associates_left():
    expr = parse("print(10 - 3 - 2);").statements[0].value

    assert expr.op == expr.left.op == "-"
    assert (expr.left.left.value, expr.left.right.value, expr.right.value) == (10, 3, 2)


def test_full_operator_precedence():
    expr = parse("print(true || false && 1 + 2 * -3 < 4 == false);").statements[0].value

    assert expr.op == "||"
    logical_and = expr.right
    assert logical_and.op == "&&"
    equality = logical_and.right
    assert equality.op == "=="
    comparison = equality.left
    assert comparison.op == "<"
    addition = comparison.left
    assert addition.op == "+"
    product = addition.right
    assert product.op == "*"
    assert product.right.op == "-"


@pytest.mark.parametrize("op", ["||", "&&", "==", "!=", "<", "<=", ">", ">=", "+", "-", "*", "/", "%"])
def test_binary_operators_associate_left_and_keep_source_spelling(op):
    expr = parse(f"print(a {op} b {op} c);").statements[0].value

    assert expr.op == expr.left.op == op
    assert (expr.left.left.name, expr.left.right.name, expr.right.name) == ("a", "b", "c")


def test_unary_operators_nest_right():
    expr = parse("print(!--x);").statements[0].value

    assert expr == ast.Unary(
        "!",
        ast.Unary(
            "-", ast.Unary("-", ast.VarRef("x", line=1, col=10), line=1, col=9),
            line=1, col=8,
        ),
        line=1, col=7,
    )


def test_parentheses_override_precedence():
    expr = parse("print((1 + 2) * 3);").statements[0].value

    assert expr.op == "*"
    assert expr.left.op == "+"
    assert (expr.left.left.value, expr.left.right.value, expr.right.value) == (1, 2, 3)


@pytest.mark.parametrize(
    ("source", "line", "col"),
    [("", 1, 1), ("// nothing to parse\n  ", 2, 3), ("// no newline", 1, 14)],
)
def test_empty_program_uses_eof_location(source, line, col):
    program = parse(source)
    assert program == ast.Program([], line=line, col=col)
    assert format_ast(program) == "Program"


def test_declarations_with_and_without_initializer():
    assert parse("int count;\n  bool ready = true;").statements == [
        ast.VarDecl("int", "count", None, line=1, col=1),
        ast.VarDecl("bool", "ready", ast.BoolLit(True, line=2, col=16), line=2, col=3),
    ]


def test_assignment_and_print():
    assert parse("x = 42;\n  print(x);").statements == [
        ast.Assign("x", ast.IntLit(42, line=1, col=5), line=1, col=1),
        ast.Print(ast.VarRef("x", line=2, col=9), line=2, col=3),
    ]


def test_if_with_else():
    assert parse("if (true) {} else {}").statements == [
        ast.If(
            ast.BoolLit(True, line=1, col=5),
            ast.Block([], line=1, col=11),
            ast.Block([], line=1, col=19),
            line=1, col=1,
        )
    ]


def test_if_without_else():
    assert parse("if (false) {}").statements == [
        ast.If(ast.BoolLit(False, line=1, col=5), ast.Block([], line=1, col=12), None, line=1, col=1)
    ]


def test_while():
    assert parse("  while (ready) {}").statements == [
        ast.While(ast.VarRef("ready", line=1, col=10), ast.Block([], line=1, col=17), line=1, col=3)
    ]


def test_nested_blocks_are_statements():
    assert parse("{\n  {}\n}").statements == [
        ast.Block([ast.Block([], line=2, col=3)], line=1, col=1)
    ]


def test_node_locations_start_at_their_first_tokens():
    program = parse(
        "// heading\r\n"
        "  {\r\n"
        "    if (\r\n"
        "      !(a + 2) || false\r\n"
        "    ) {\r\n"
        "      print((a + 2) * 3);\r\n"
        "    }\r\n"
        "  }\r\n"
    )
    outer_block = program.statements[0]
    branch = outer_block.statements[0]
    logical_or = branch.cond
    negation = logical_or.left
    then_block = branch.then_block
    printed = then_block.statements[0]
    product = printed.value

    assert (program.line, program.col) == (2, 3)
    assert (outer_block.line, outer_block.col) == (2, 3)
    assert (branch.line, branch.col) == (3, 5)
    assert (logical_or.line, logical_or.col) == (4, 7)
    assert (negation.line, negation.col) == (4, 7)
    assert negation.operand == ast.Binary(
        "+", ast.VarRef("a", line=4, col=9), ast.IntLit(2, line=4, col=13), line=4, col=9
    )
    assert logical_or.right == ast.BoolLit(False, line=4, col=19)
    assert (then_block.line, then_block.col) == (5, 7)
    assert (printed.line, printed.col) == (6, 7)
    assert (product.line, product.col) == (6, 13)
    assert (product.left.line, product.left.col) == (6, 14)


@pytest.mark.parametrize(
    ("name", "statement_count"),
    [("running", 4), ("loop", 4), ("branch", 3), ("unreachable", 3), ("errors", 3)],
)
def test_examples_parse(examples_dir, name, statement_count):
    source = (examples_dir / f"{name}.ml").read_text(encoding="utf-8")

    assert len(parse(source).statements) == statement_count


@pytest.mark.parametrize(
    ("source", "message", "line", "col"),
    [
        ("x = 1\n  print();", "expected ';' after expression", 2, 3),
        ("int x;\n  print(1)", "expected ';' after print statement", 2, 11),
        ("if (true {\n}", "expected ')' after condition", 1, 10),
        ("\n  else {}", "expected a statement, found 'else'", 2, 3),
        ("{\n  print(1);\n", "expected '}' to close block", 3, 1),
        ("{\n  print(1);", "expected '}' to close block", 2, 12),
        ("if (true) { else {}", "expected '}' to close block", 1, 13),
        ("if (true) print(1);", "expected '{' to start block", 1, 11),
        ("while (false) print(1);", "expected '{' to start block", 1, 15),
        ("if (true) {} else print(1);", "expected '{' to start block", 1, 19),
        ("print((1 + 2;", "expected ')' after expression", 1, 13),
        ("print(1 + );", "expected an expression", 1, 11),
    ],
)
def test_syntax_error_reports_the_first_offending_token(source, message, line, col):
    with pytest.raises(MiniLangSyntaxError) as error:
        parse(source)

    assert error.value.diagnostic == Diagnostic("E-SYNTAX", "error", message, line, col)


def test_lexical_error_propagates():
    with pytest.raises(MiniLangSyntaxError) as error:
        parse("int x;\n  @")

    assert error.value.diagnostic == Diagnostic("E-LEX", "error", "unexpected character '@'", 2, 3)


def test_missing_parenthesis_at_eof_after_deep_expression():
    depth = 1500
    with pytest.raises(MiniLangSyntaxError) as error:
        parse("print(1);\nprint(" + "(" * depth + "1" + ")" * (depth - 1))

    assert error.value.diagnostic == Diagnostic(
        "E-SYNTAX", "error", "expected ')' after expression", 2, 2 * depth + 7
    )


def test_unbounded_integer_literal_parses_and_formats():
    digits = "9" * 5000
    program = parse(f"print({digits});")

    assert program.statements[0].value.value == 10**5000 - 1
    assert format_ast(program) == f"Program\n  Print\n    IntLit {digits}"


def test_format_ast_running_example(examples_dir):
    source = (examples_dir / "running.ml").read_text(encoding="utf-8")

    assert format_ast(parse(source)) == (
        "Program\n"
        "  VarDecl int a\n"
        "    Binary *\n"
        "      IntLit 2\n"
        "      IntLit 3\n"
        "  VarDecl int b\n"
        "    Binary +\n"
        "      VarRef a\n"
        "      IntLit 4\n"
        "  VarDecl int unused\n"
        "    IntLit 99\n"
        "  Print\n"
        "    Binary *\n"
        "      VarRef b\n"
        "      IntLit 1"
    )


def test_format_ast_covers_control_flow_and_optional_children():
    program = parse("bool x; if (!x) { x = true; } else { while (false) {} }")

    assert format_ast(program) == (
        "Program\n"
        "  VarDecl bool x\n"
        "  If\n"
        "    Unary !\n"
        "      VarRef x\n"
        "    Block\n"
        "      Assign x\n"
        "        BoolLit true\n"
        "    Block\n"
        "      While\n"
        "        BoolLit false\n"
        "        Block"
    )
