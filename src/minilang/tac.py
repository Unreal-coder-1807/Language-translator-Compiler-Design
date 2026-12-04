"""Three-address instructions and their canonical text representation."""

from dataclasses import dataclass


@dataclass(frozen=True)
class Const:
    value: int | bool


@dataclass(frozen=True)
class Name:
    id: str


Operand = Const | Name


@dataclass(frozen=True)
class Assign:
    dest: str
    src: Operand


@dataclass(frozen=True)
class BinOp:
    dest: str
    op: str
    left: Operand
    right: Operand


@dataclass(frozen=True)
class UnOp:
    dest: str
    op: str
    operand: Operand


@dataclass(frozen=True)
class Print:
    value: Operand


@dataclass(frozen=True)
class Label:
    name: str


@dataclass(frozen=True)
class Jump:
    target: str


@dataclass(frozen=True)
class IfFalse:
    cond: Operand
    target: str


Instr = Assign | BinOp | UnOp | Print | Label | Jump | IfFalse


def _format_operand(operand: Operand) -> str:
    if isinstance(operand, Name):
        return operand.id
    return str(operand.value).lower()


def format_instr(i: Instr) -> str:
    match i:
        case Assign(dest, src):
            return f"  {dest} = {_format_operand(src)}"
        case BinOp(dest, op, left, right):
            return f"  {dest} = {_format_operand(left)} {op} {_format_operand(right)}"
        case UnOp(dest, op, operand):
            return f"  {dest} = {op}{_format_operand(operand)}"
        case Print(value):
            return f"  print {_format_operand(value)}"
        case Label(name):
            return f"{name}:"
        case Jump(target):
            return f"  goto {target}"
        case IfFalse(cond, target):
            return f"  ifFalse {_format_operand(cond)} goto {target}"
    raise TypeError(f"Unknown TAC instruction: {i!r}")


def format_tac(instrs: list[Instr]) -> str:
    return "\n".join(format_instr(i) for i in instrs)


@dataclass
class OptResult:
    instrs: list[Instr]
    stats: dict[str, int]
    before: int
    after: int
