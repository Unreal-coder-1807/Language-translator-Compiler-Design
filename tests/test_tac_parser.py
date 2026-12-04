import pytest

from minilang.tac import Assign, BinOp, Const, IfFalse, Jump, Label, Name, Print, UnOp, format_tac
from minilang.tac_parser import parse_tac


@pytest.mark.parametrize(
    ("line", "instruction"),
    [
        ("  total = _t1", Assign("total", Name("_t1"))),
        ("  total = -12", Assign("total", Const(-12))),
        ("  _t1 = -10 % 3", BinOp("_t1", "%", Const(-10), Const(3))),
        ("  _t2 = -total", UnOp("_t2", "-", Name("total"))),
        ("  _t2 = --12", UnOp("_t2", "-", Const(-12))),
        ("  _t3 = !true", UnOp("_t3", "!", Const(True))),
        ("  print -1", Print(Const(-1))),
        ("  print café_2", Print(Name("café_2"))),
        ("L1:", Label("L1")),
        ("  goto L2", Jump("L2")),
        ("  ifFalse false goto L3", IfFalse(Const(False), "L3")),
    ],
)
def test_parse_instruction(line, instruction):
    assert parse_tac(line) == [instruction]


@pytest.mark.parametrize("op", ["+", "-", "*", "/", "%", "<", "<=", ">", ">=", "==", "!=", "&&", "||"])
def test_parse_every_binary_operator(op):
    assert parse_tac(f"  _t1 = a {op} b") == [BinOp("_t1", op, Name("a"), Name("b"))]


def test_parse_boolean_and_integer_operands_keep_their_types():
    operands = [instr.value for instr in parse_tac("print true\nprint false\nprint 1\nprint 0")]
    assert [type(operand.value) for operand in operands] == [bool, bool, int, int]


def test_ignore_comments_and_blank_lines():
    text = "\r\n# start\r\n  x = 1\r\n\t# ignore this\r\n  \r\n  print x\r\n"
    assert parse_tac(text) == [Assign("x", Const(1)), Print(Name("x"))]
    assert parse_tac("\n  # comment only\n") == []
    assert parse_tac("") == []


@pytest.mark.parametrize(
    "line",
    [
        "print",
        "print 1 extra",
        "x =",
        "x = 1 +",
        "x = 1 ** 2",
        "x = !",
        "x = 1.5",
        "x = 9name",
        "1x = 2",
        "L1::",
        "goto -2",
        "ifFalse x L1",
        "print x # extra",
    ],
)
def test_malformed_line_reports_its_physical_line_number(line):
    with pytest.raises(ValueError, match=r"^line 4:"):
        parse_tac(f"# top\n\n  print 0\n{line}\nprint 1")


def test_round_trip_long_sample():
    instructions = [
        Assign("i", Const(-3)),
        Assign("total", Const(0)),
        Assign("finished", Const(False)),
        Label("L1"),
        BinOp("_t1", "<", Name("i"), Const(5)),
        UnOp("_t2", "!", Name("finished")),
        BinOp("_t3", "&&", Name("_t1"), Name("_t2")),
        IfFalse(Name("_t3"), "L4"),
        BinOp("_t4", "==", Name("i"), Const(0)),
        IfFalse(Name("_t4"), "L2"),
        Print(Const(True)),
        Jump("L3"),
        Label("L2"),
        UnOp("_t5", "-", Name("i")),
        BinOp("_t6", "+", Name("total"), Name("_t5")),
        Assign("total", Name("_t6")),
        Label("L3"),
        BinOp("_t7", "+", Name("i"), Const(1)),
        Assign("i", Name("_t7")),
        Jump("L1"),
        Label("L4"),
        Print(Name("total")),
    ]
    assert parse_tac(format_tac(instructions)) == instructions
