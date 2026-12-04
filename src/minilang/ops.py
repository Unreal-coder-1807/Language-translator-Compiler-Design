"""Shared operator semantics for checked MiniLang expressions."""


class MiniLangRuntimeError(Exception):
    """An error during MiniLang evaluation."""


def eval_binop(op: str, a, b):
    match op:
        case "+":
            return a + b
        case "-":
            return a - b
        case "*":
            return a * b
        case "/" | "%":
            if b == 0:
                raise MiniLangRuntimeError(f"Zero divisor for {op}")
            # Compute the quotient in integers to preserve arbitrary precision.
            quotient = abs(a) // abs(b)
            if (a < 0) != (b < 0):
                quotient = -quotient
            return quotient if op == "/" else a - quotient * b
        case "<":
            return a < b
        case "<=":
            return a <= b
        case ">":
            return a > b
        case ">=":
            return a >= b
        case "==":
            return a == b
        case "!=":
            return a != b
        case "&&":
            return a and b
        case "||":
            return a or b
    raise MiniLangRuntimeError(f"Unknown binary operator: {op}")


def eval_unop(op: str, a):
    match op:
        case "-":
            return -a
        case "!":
            return not a
    raise MiniLangRuntimeError(f"Unknown unary operator: {op}")
