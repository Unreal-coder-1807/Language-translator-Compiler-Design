"""Execute MiniLang three-address code and collect printed lines."""

from decimal import Decimal

from . import ops
from .tac import Assign, BinOp, Const, IfFalse, Instr, Jump, Label, Operand, Print, UnOp


def run(instrs: list[Instr], max_steps: int = 1_000_000) -> list[str]:
    """Run the instructions with a fresh environment and an instruction budget."""
    env: dict[str, int | bool] = {}
    labels = {instr.name: index for index, instr in enumerate(instrs) if isinstance(instr, Label)}
    lines: list[str] = []

    def read(operand: Operand) -> int | bool:
        if isinstance(operand, Const):
            return operand.value
        try:
            return env[operand.id]
        except KeyError:
            raise ops.MiniLangRuntimeError(f"uninitialized name: {operand.id}") from None

    def label_index(target: str) -> int:
        try:
            return labels[target]
        except KeyError:
            raise ops.MiniLangRuntimeError(f"missing label: {target}") from None

    pc = 0
    steps = 0
    while pc < len(instrs):
        if steps >= max_steps:
            raise ops.MiniLangRuntimeError("step limit exceeded")
        instr = instrs[pc]
        steps += 1
        pc += 1

        match instr:
            case Assign(dest, src):
                env[dest] = read(src)
            case BinOp(dest, op, left, right):
                env[dest] = ops.eval_binop(op, read(left), read(right))
            case UnOp(dest, op, operand):
                env[dest] = ops.eval_unop(op, read(operand))
            case Print(operand):
                value = read(operand)
                if isinstance(value, bool):
                    lines.append(str(value).lower())
                else:
                    # Decimal converts even integers above Python's str(int) digit limit.
                    lines.append(str(Decimal(value)))
            case Label():
                pass
            case Jump(target):
                pc = label_index(target)
            case IfFalse(cond, target):
                if not read(cond):
                    pc = label_index(target)

    return lines
