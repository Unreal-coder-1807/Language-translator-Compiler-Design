import pytest

from minilang.interpreter import run
from minilang.ops import MiniLangRuntimeError
from minilang.tac_parser import parse_tac


def test_arithmetic_in_lowered_precedence_order():
    instrs = parse_tac("""
        _t1 = 3 * 4
        _t2 = 2 + _t1
        result = _t2 - 1
        print result
        _t3 = 2 + 3
        _t4 = _t3 * 4
        print _t4
    """)
    assert run(instrs) == ["13", "20"]


def test_comparisons_and_boolean_operators():
    instrs = parse_tac("""
        less = 2 < 3
        equal = 2 == 3
        different = less != equal
        both = less && equal
        either = both || different
        negated = !either
        print less
        print equal
        print different
        print both
        print either
        print negated
    """)
    assert run(instrs) == ["true", "false", "true", "false", "true", "false"]


@pytest.mark.parametrize(("condition", "expected"), [("true", ["1", "2"]), ("false", ["2"])])
def test_if_without_else(condition, expected):
    instrs = parse_tac(f"""
        cond = {condition}
        ifFalse cond goto L1
        print 1
    L1:
        print 2
    """)
    assert run(instrs) == expected


@pytest.mark.parametrize(("condition", "expected"), [("true", "1"), ("false", "2")])
def test_if_with_else(condition, expected):
    instrs = parse_tac(f"""
        ifFalse {condition} goto L1
        print 1
        goto L2
    L1:
        print 2
    L2:
        print 3
    """)
    assert run(instrs) == [expected, "3"]


def test_loop_sum():
    instrs = parse_tac("""
        i = 0
        sum = 0
    L1:
        _t1 = i < 5
        ifFalse _t1 goto L2
        sum = sum + i
        i = i + 1
        goto L1
    L2:
        print sum
    """)
    assert run(instrs) == ["10"]


def test_print_uses_minilang_values():
    instrs = parse_tac("print true\nprint false\nprint 1\nprint 0\nprint -1")
    assert run(instrs) == ["true", "false", "1", "0", "-1"]


def test_prints_integer_larger_than_python_string_conversion_limit():
    factor = "1" + "0" * 500
    code = f"product = {factor}\n" + "product = product * product\n" * 4 + "print product"
    assert run(parse_tac(code)) == ["1" + "0" * 8000]


@pytest.mark.parametrize(
    ("left", "right", "quotient", "remainder"),
    [("-7", "3", "-2", "-1"), ("7", "-3", "-2", "1"), ("-7", "-3", "2", "-1")],
)
def test_division_and_remainder_truncate_toward_zero(left, right, quotient, remainder):
    instrs = parse_tac(f"""
        a = {left}
        b = {right}
        q = a / b
        r = a % b
        print q
        print r
    """)
    assert run(instrs) == [quotient, remainder]


def test_unary_negation():
    instrs = parse_tac("x = -5\ny = -x\nprint y")
    assert run(instrs) == ["5"]


@pytest.mark.parametrize("op", ["/", "%"])
def test_zero_divisor_raises_runtime_error(op):
    with pytest.raises(MiniLangRuntimeError, match="Zero divisor"):
        run(parse_tac(f"zero = 0\nunused = 4 {op} zero"))


@pytest.mark.parametrize("code", ["print x", "result = false && x", "result = true || x"])
def test_reading_uninitialized_name_raises_runtime_error(code):
    with pytest.raises(MiniLangRuntimeError, match="uninitialized name: x"):
        run(parse_tac(code))


@pytest.mark.parametrize("code", ["goto missing", "ifFalse false goto missing"])
def test_jump_to_missing_label_raises_runtime_error(code):
    with pytest.raises(MiniLangRuntimeError, match="missing label: missing"):
        run(parse_tac(code))


def test_conditional_jump_looks_up_target_only_when_taken():
    assert run(parse_tac("ifFalse true goto missing\nprint 1")) == ["1"]


def test_empty_program_uses_no_steps():
    assert run(parse_tac(""), max_steps=0) == []


def test_step_limit_counts_executed_instructions_including_labels():
    instrs = parse_tac("goto L1\nprint 0\nL1:\nprint 1")
    assert run(instrs, max_steps=3) == ["1"]
    with pytest.raises(MiniLangRuntimeError, match="^step limit exceeded$"):
        run(instrs, max_steps=2)


def test_infinite_loop_hits_step_limit():
    with pytest.raises(MiniLangRuntimeError, match="^step limit exceeded$"):
        run(parse_tac("L1:\ngoto L1"), max_steps=5)
