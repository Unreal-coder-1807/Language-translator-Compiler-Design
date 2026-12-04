"""Render a MiniLang AST as an indented tree."""

from collections.abc import Sequence
from decimal import Decimal

from . import ast_nodes as ast


def format_ast(program: ast.Program) -> str:
    """Return one line per node, with two spaces per level."""
    lines = []
    pending: list[tuple[ast.Node, int]] = [(program, 0)]
    while pending:
        node, depth = pending.pop()
        label, children = _describe(node)
        lines.append(f"{'  ' * depth}{label}")
        # Push the last child first so the stack visits children in source order.
        pending.extend((child, depth + 1) for child in reversed(children))
    return "\n".join(lines)


def _describe(node: ast.Node) -> tuple[str, Sequence[ast.Node]]:
    match node:
        case ast.Program(statements) | ast.Block(statements):
            return type(node).__name__, statements
        case ast.VarDecl(type_name, name, init):
            return f"VarDecl {type_name} {name}", (init,) if init is not None else ()
        case ast.Assign(name, value):
            return f"Assign {name}", (value,)
        case ast.If(cond, then_block, None):
            return "If", (cond, then_block)
        case ast.If(cond, then_block, else_block):
            return "If", (cond, then_block, else_block)
        case ast.While(cond, body):
            return "While", (cond, body)
        case ast.Print(value):
            return "Print", (value,)
        case ast.Binary(op, left, right):
            return f"Binary {op}", (left, right)
        case ast.Unary(op, operand):
            return f"Unary {op}", (operand,)
        case ast.VarRef(name):
            return f"VarRef {name}", ()
        case ast.IntLit(value):
            # Decimal also lets the printer render integers of any size.
            return f"IntLit {Decimal(value)}", ()
        case ast.BoolLit(value):
            return "BoolLit true" if value else "BoolLit false", ()
    raise TypeError(f"unsupported AST node {type(node).__name__}")
