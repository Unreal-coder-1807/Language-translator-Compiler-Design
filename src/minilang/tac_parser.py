"""Parse the textual representation of three-address code."""

from .tac import Assign, BinOp, Const, IfFalse, Instr, Jump, Label, Name, Operand, Print, UnOp


_BINARY_OPS = {"+", "-", "*", "/", "%", "<", "<=", ">", ">=", "==", "!=", "&&", "||"}


def parse_tac(text: str) -> list[Instr]:
    """Read TAC instructions, reporting malformed lines by source line number."""
    instructions: list[Instr] = []
    for line_number, line in enumerate(text.splitlines(), start=1):
        line = line.strip()
        if not line or line.startswith("#"):
            continue
        try:
            instructions.append(_parse_line(line))
        except ValueError as error:
            raise ValueError(f"line {line_number}: {error}") from None
    return instructions


def _parse_line(line: str) -> Instr:
    match line.split():
        case [label] if label.endswith(":"):
            return Label(_parse_name(label[:-1]))
        case ["print", value]:
            return Print(_parse_operand(value))
        case ["goto", target]:
            return Jump(_parse_name(target))
        case ["ifFalse", condition, "goto", target]:
            return IfFalse(_parse_operand(condition), _parse_name(target))
        case [dest, "=", left, op, right] if op in _BINARY_OPS:
            return BinOp(_parse_name(dest), op, _parse_operand(left), _parse_operand(right))
        case [dest, "=", value]:
            dest = _parse_name(dest)
            # A spelling such as -5 is shared by a literal and unary negation.
            # Give the signed literal precedence.
            if value[0] in "-!" and not _is_integer(value):
                return UnOp(dest, value[0], _parse_operand(value[1:]))
            return Assign(dest, _parse_operand(value))
    raise ValueError(f"invalid TAC instruction {line!r}")


def _parse_operand(value: str) -> Operand:
    if value == "true":
        return Const(True)
    if value == "false":
        return Const(False)
    if _is_integer(value):
        return Const(int(value))
    return Name(_parse_name(value))


def _is_integer(value: str) -> bool:
    return value.removeprefix("-").isdecimal()


def _parse_name(name: str) -> str:
    if name and (name[0].isalpha() or name[0] == "_") and all(
        char.isalpha() or char.isdecimal() or char == "_" for char in name[1:]
    ):
        return name
    raise ValueError(f"invalid TAC name {name!r}")
