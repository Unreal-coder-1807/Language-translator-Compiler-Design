import pytest

from minilang import ast_nodes as ast
from minilang.parser import parse
from minilang.tac import BinOp, Const, IfFalse, Label, Name, Print, format_tac
from minilang.tacgen import generate


def program(*statements: ast.Stmt) -> ast.Program:
    return ast.Program(list(statements))


def block(*statements: ast.Stmt) -> ast.Block:
    return ast.Block(list(statements))


def tac_text(*lines: str) -> str:
    return "\n".join(line if line.endswith(":") else f"  {line}" for line in lines)


def parser_is_stub() -> bool:
    try:
        parse("print(0);")
    except NotImplementedError:
        return True
    return False


RUNNING_TAC = tac_text(
    "_t1 = 2 * 3",
    "a = _t1",
    "_t2 = a + 4",
    "b = _t2",
    "unused = 99",
    "_t3 = b * 1",
    "print _t3",
)


def test_running_example():
    tree = program(
        ast.VarDecl("int", "a", ast.Binary("*", ast.IntLit(2), ast.IntLit(3))),
        ast.VarDecl("int", "b", ast.Binary("+", ast.VarRef("a"), ast.IntLit(4))),
        ast.VarDecl("int", "unused", ast.IntLit(99)),
        ast.Print(ast.Binary("*", ast.VarRef("b"), ast.IntLit(1))),
    )
    instructions = generate(tree)
    assert len(instructions) == 7
    assert format_tac(instructions) == RUNNING_TAC


def test_if_without_else():
    tree = program(
        ast.If(ast.VarRef("ready"), block(ast.Print(ast.IntLit(1))), None),
        ast.Print(ast.IntLit(2)),
    )
    assert format_tac(generate(tree)) == tac_text(
        "ifFalse ready goto L1", "print 1", "L1:", "print 2"
    )


def test_if_with_else():
    tree = program(
        ast.If(
            ast.Binary("<", ast.VarRef("x"), ast.IntLit(3)),
            block(ast.Print(ast.VarRef("x"))),
            block(ast.Print(ast.IntLit(3))),
        ),
    )
    assert format_tac(generate(tree)) == tac_text(
        "_t1 = x < 3", "ifFalse _t1 goto L1", "print x", "goto L2", "L1:", "print 3", "L2:"
    )


def test_while_recomputes_condition_after_back_jump():
    tree = program(
        ast.While(
            ast.Binary("<", ast.VarRef("i"), ast.IntLit(5)),
            block(ast.Assign("i", ast.Binary("+", ast.VarRef("i"), ast.IntLit(1)))),
        ),
    )
    assert format_tac(generate(tree)) == tac_text(
        "L1:", "_t1 = i < 5", "ifFalse _t1 goto L2", "_t2 = i + 1", "i = _t2", "goto L1", "L2:"
    )


def test_nested_expressions_lower_left_to_right():
    tree = program(
        ast.Print(
            ast.Binary(
                "*",
                ast.Binary("+", ast.IntLit(1), ast.IntLit(2)),
                ast.Binary("-", ast.IntLit(6), ast.IntLit(3)),
            )
        ),
    )
    assert format_tac(generate(tree)) == tac_text(
        "_t1 = 1 + 2", "_t2 = 6 - 3", "_t3 = _t1 * _t2", "print _t3"
    )


def test_lower_long_expression_without_recursing():
    depth = 1500
    expr = ast.VarRef("n")
    for _ in range(depth):
        expr = ast.Binary("+", expr, ast.IntLit(2))

    instructions = generate(program(ast.Print(expr)))
    assert len(instructions) == depth + 1
    assert instructions[0] == BinOp("_t1", "+", Name("n"), Const(2))
    assert instructions[-2:] == [
        BinOp(f"_t{depth}", "+", Name(f"_t{depth - 1}"), Const(2)),
        Print(Name(f"_t{depth}")),
    ]


def test_lower_deeply_nested_if_without_recursing():
    depth = 1500
    stmt = ast.Print(ast.IntLit(17))
    for _ in range(depth):
        stmt = ast.If(ast.BoolLit(True), block(stmt), None)

    instructions = generate(program(stmt))
    assert instructions == [
        *(IfFalse(Const(True), f"L{i}") for i in range(1, depth + 1)),
        Print(Const(17)),
        *(Label(f"L{i}") for i in range(depth, 0, -1)),
    ]


def test_declaration_without_initializer_emits_nothing():
    tree = program(ast.VarDecl("int", "x", None), ast.Assign("x", ast.IntLit(7)))
    assert format_tac(generate(tree)) == tac_text("x = 7")


def test_unary_operators():
    tree = program(
        ast.Print(ast.Unary("-", ast.VarRef("x"))),
        ast.Print(ast.Unary("!", ast.Unary("!", ast.BoolLit(False)))),
    )
    assert format_tac(generate(tree)) == tac_text(
        "_t1 = -x", "print _t1", "_t2 = !false", "_t3 = !_t2", "print _t3"
    )


def test_boolean_expressions_evaluate_both_operands():
    tree = program(
        ast.VarDecl(
            "bool",
            "matched",
            ast.Binary(
                "||",
                ast.Binary("&&", ast.BoolLit(False), ast.Unary("!", ast.VarRef("ready"))),
                ast.Binary("==", ast.VarRef("x"), ast.IntLit(1)),
            ),
        ),
        ast.Print(ast.BoolLit(True)),
    )
    assert format_tac(generate(tree)) == tac_text(
        "_t1 = !ready",
        "_t2 = false && _t1",
        "_t3 = x == 1",
        "_t4 = _t2 || _t3",
        "matched = _t4",
        "print true",
    )


def test_standalone_blocks_preserve_statement_order():
    tree = program(block(ast.Print(ast.IntLit(1)), block(ast.Print(ast.IntLit(2)))))
    assert format_tac(generate(tree)) == tac_text("print 1", "print 2")


def test_nested_control_flow_uses_distinct_labels():
    tree = program(
        ast.If(ast.BoolLit(True), block(ast.While(ast.BoolLit(False), block())), block()),
    )
    assert format_tac(generate(tree)) == tac_text(
        "ifFalse true goto L1",
        "L3:",
        "ifFalse false goto L4",
        "goto L3",
        "L4:",
        "goto L2",
        "L1:",
        "L2:",
    )


def test_counters_restart_for_every_generation():
    tree = program(ast.If(ast.Unary("!", ast.BoolLit(False)), block(), None))
    expected = tac_text("_t1 = !false", "ifFalse _t1 goto L1", "L1:")

    assert format_tac(generate(tree)) == expected
    assert format_tac(generate(tree)) == expected


@pytest.mark.skipif(parser_is_stub(), reason="Part A parser is still a stub")
@pytest.mark.parametrize(
    ("filename", "expected"),
    [
        ("running.ml", RUNNING_TAC),
        (
            "loop.ml",
            tac_text(
                "i = 0",
                "sum = 0",
                "L1:",
                "_t1 = i < 5",
                "ifFalse _t1 goto L2",
                "_t2 = sum + i",
                "sum = _t2",
                "_t3 = i + 1",
                "i = _t3",
                "goto L1",
                "L2:",
                "print sum",
            ),
        ),
        (
            "branch.ml",
            tac_text(
                "x = 7",
                "_t1 = x > 5",
                "big = _t1",
                "ifFalse big goto L1",
                "_t2 = x * 2",
                "print _t2",
                "goto L2",
                "L1:",
                "print 0",
                "L2:",
            ),
        ),
        (
            "unreachable.ml",
            tac_text("y = 3", "ifFalse false goto L1", "print y", "L1:", "print y"),
        ),
    ],
)
def test_generate_from_source_example(examples_dir, filename, expected):
    source = (examples_dir / filename).read_text(encoding="utf-8")
    assert format_tac(generate(parse(source))) == expected
