"""Optimization passes over MiniLang three-address code."""

from collections.abc import Callable

from . import ops
from .tac import (
    Assign, BinOp, Const, IfFalse, Instr, Jump, Label, Name, Operand, OptResult, Print, UnOp,
)


def folding(instrs: list[Instr]) -> tuple[list[Instr], int]:
    result = []
    changes = 0
    for instr in instrs:
        try:
            match instr:
                case BinOp(dest, op, Const(a), Const(b)):
                    instr = Assign(dest, Const(ops.eval_binop(op, a, b)))
                    changes += 1
                case UnOp(dest, op, Const(a)):
                    instr = Assign(dest, Const(ops.eval_unop(op, a)))
                    changes += 1
        except ops.MiniLangRuntimeError:
            # Leave the operation in place so it still fails if execution reaches it.
            pass
        result.append(instr)
    return result, changes


def propagation(instrs: list[Instr]) -> tuple[list[Instr], int]:
    known: dict[str, Const] = {}
    result = []
    changes = 0

    def resolve(operand: Operand) -> Operand:
        if isinstance(operand, Name):
            return known.get(operand.id, operand)
        return operand

    for original in instrs:
        instr = original
        match instr:
            case Assign(dest, src):
                instr = Assign(dest, resolve(src))
            case BinOp(dest, op, left, right):
                instr = BinOp(dest, op, resolve(left), resolve(right))
            case UnOp(dest, op, operand):
                instr = UnOp(dest, op, resolve(operand))
            case Print(value):
                instr = Print(resolve(value))
            case IfFalse(cond, target):
                instr = IfFalse(resolve(cond), target)

        # Read the old facts before recording the write, e.g. for x = x + 1.
        if isinstance(instr, Assign) and isinstance(instr.src, Const):
            known[instr.dest] = instr.src
        elif isinstance(instr, (Assign, BinOp, UnOp)):
            known.pop(instr.dest, None)
        elif isinstance(instr, (Label, Jump, IfFalse)):
            known.clear()

        if instr != original:
            changes += 1
        result.append(instr)
    return result, changes


def _is_int(operand: Operand, value: int) -> bool:
    return isinstance(operand, Const) and type(operand.value) is int and operand.value == value


def _simpler_operand(instr: BinOp) -> Operand | None:
    left, op, right = instr.left, instr.op, instr.right
    if _is_int(right, 1) and op in ("*", "/"):
        return left
    if _is_int(left, 1) and op == "*":
        return right
    if _is_int(right, 0) and op in ("+", "-"):
        return left
    if _is_int(left, 0) and op == "+":
        return right
    if op == "*" and (_is_int(left, 0) or _is_int(right, 0)):
        return Const(0)
    if isinstance(right, Const) and type(right.value) is bool:
        if op == "&&":
            return left if right.value else right
        if op == "||":
            return right if right.value else left
    return None


def _reachable_before_write(instrs: list[Instr], labels: dict[str, int], name: str) -> set[int]:
    """Find instructions reachable from entry without first assigning to name."""
    pending = [0]
    seen = set()
    while pending:
        index = pending.pop()
        if index == len(instrs) or index in seen:
            continue
        seen.add(index)
        instr = instrs[index]
        if isinstance(instr, (Assign, BinOp, UnOp)) and instr.dest == name:
            continue
        if isinstance(instr, (Jump, IfFalse)) and instr.target in labels:
            pending.append(labels[instr.target])
        if not isinstance(instr, Jump):
            pending.append(index + 1)
    return seen


def _initialization_check(instrs: list[Instr]) -> Callable[[Operand, int], bool]:
    """Check whether an operand is safe to read, reusing the search for each name."""
    labels = {instr.name: i for i, instr in enumerate(instrs) if isinstance(instr, Label)}
    before_write: dict[str, set[int]] = {}

    def initialized(operand: Operand, index: int) -> bool:
        if isinstance(operand, Const):
            return True
        if operand.id not in before_write:
            before_write[operand.id] = _reachable_before_write(instrs, labels, operand.id)
        return index not in before_write[operand.id]

    return initialized


def simplification(instrs: list[Instr]) -> tuple[list[Instr], int]:
    result = []
    changes = 0
    initialized = _initialization_check(instrs)
    for index, instr in enumerate(instrs):
        if isinstance(instr, BinOp):
            src = _simpler_operand(instr)
            # Replacing x * 0 with 0 would hide an error if x was never initialized.
            if isinstance(src, Const) and not (
                initialized(instr.left, index) and initialized(instr.right, index)
            ):
                src = None
            if src is not None:
                instr = Assign(instr.dest, src)
                changes += 1
        result.append(instr)
    return result, changes


def branches(instrs: list[Instr]) -> tuple[list[Instr], int]:
    labels = {instr.name: i for i, instr in enumerate(instrs) if isinstance(instr, Label)}
    result = []
    changes = 0
    for index, original in enumerate(instrs):
        instr = original
        match instr:
            case IfFalse(Const(True), _):
                changes += 1
                continue
            case IfFalse(Const(False), target):
                instr = Jump(target)
        if isinstance(instr, Jump) and labels.get(instr.target) == index + 1:
            changes += 1
            continue
        if instr != original:
            changes += 1
        result.append(instr)
    return result, changes


def _operands(instr: Instr) -> tuple[Operand, ...]:
    """Return just the values read by an instruction."""
    match instr:
        case Assign(_, value) | UnOp(_, _, value) | Print(value) | IfFalse(value, _):
            return (value,)
        case BinOp(_, _, left, right):
            return (left, right)
    return ()


def dead_code(instrs: list[Instr]) -> tuple[list[Instr], int]:
    # No instruction after a jump can execute until a label allows entry again.
    reachable = []
    skip_to_label = False
    for instr in instrs:
        if isinstance(instr, Label):
            skip_to_label = False
        if not skip_to_label:
            reachable.append(instr)
            skip_to_label = isinstance(instr, Jump)

    targets = {i.target for i in reachable if isinstance(i, (Jump, IfFalse))}
    code = [i for i in reachable if not isinstance(i, Label) or i.name in targets]

    # A write is a candidate only if no instruction reads its destination.
    reads = {op.id for i in code for op in _operands(i) if isinstance(op, Name)}
    initialized = _initialization_check(code)
    result = []
    for index, instr in enumerate(code):
        if isinstance(instr, (Assign, BinOp, UnOp)) and instr.dest not in reads:
            may_divide_by_zero = (
                isinstance(instr, BinOp) and instr.op in ("/", "%")
                and not (isinstance(instr.right, Const) and instr.right.value != 0)
            )
            if not may_divide_by_zero and all(initialized(op, index) for op in _operands(instr)):
                continue
        result.append(instr)  # Includes every reachable print.
    return result, len(instrs) - len(result)


def optimize(instrs: list[Instr]) -> OptResult:
    passes = {
        "folding": folding,
        "propagation": propagation,
        "simplification": simplification,
        "branches": branches,
        "dead_code": dead_code,
    }
    stats = dict.fromkeys(passes, 0)
    current = instrs
    while True:
        round_changes = 0
        for name, step in passes.items():
            current, changes = step(current)
            stats[name] += changes
            round_changes += changes
        if round_changes == 0:
            break
    return OptResult(current, stats, len(instrs), len(current))
