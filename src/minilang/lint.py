"""Report unread declarations and statically unreachable statements."""

from collections.abc import Iterator

from . import ast_nodes as ast, ops
from .diagnostics import Diagnostic
from .semantic import Symbol, _Analyzer, _postorder


def const_eval(expr: ast.Expr) -> int | bool | None:
    """Evaluate literal-only expressions with MiniLang operator semantics."""
    # Each operator consumes the values left on the stack by its operands.
    values: list[int | bool | None] = []
    try:
        for node in _postorder(expr):
            if isinstance(node, (ast.IntLit, ast.BoolLit)):
                value = node.value
            elif isinstance(node, ast.Unary):
                operand = values.pop()
                value = ops.eval_unop(node.op, operand) if operand is not None else None
            elif isinstance(node, ast.Binary):
                # Both sides are visited for every operator, even && and ||.
                right = values.pop()
                left = values.pop()
                value = (
                    ops.eval_binop(node.op, left, right)
                    if left is not None and right is not None
                    else None
                )
            else:
                value = None
            values.append(value)
    except ops.MiniLangRuntimeError:
        # A runtime error makes the condition unsafe to classify as true or false.
        return None
    return values.pop()


def run_lint(
    program: ast.Program, *, closed_scopes: list[dict[str, Symbol]] | None = None
) -> list[Diagnostic]:
    """Return L6 and L7 warnings, reusing semantic analysis when available."""
    if closed_scopes is None:
        analyzer = _Analyzer()
        analyzer.visit_scope(program.statements)
        closed_scopes = analyzer.closed_scopes

    warnings = [
        Diagnostic(
            "L6", "warning", f"variable '{name}' is declared but never used", symbol.line, symbol.col
        )
        for scope in closed_scopes
        for name, symbol in scope.items()
        if not symbol.used
    ]
    warnings.extend(_reachability_warnings(program.statements))
    return sorted(warnings, key=lambda diag: (diag.line, diag.col))


def _reachability_warnings(statements: list[ast.Stmt]) -> Iterator[Diagnostic]:
    # Keep a source-order cursor for each pending block. A bool marks a dead region.
    pending: list[tuple[Iterator[ast.Stmt], bool | None]] = [(iter(statements), None)]
    while pending:
        scope, unreachable_condition = pending[-1]
        stmt = next(scope, None)
        if stmt is None:
            pending.pop()
            continue
        if unreachable_condition is not None:
            # One warning at the first statement covers the entire dead region.
            pending.pop()
            yield _unreachable_warning(stmt, unreachable_condition)
            continue

        if isinstance(stmt, ast.If):
            condition = _constant_condition(stmt.cond)
            if stmt.else_block is not None:
                pending.append((iter(stmt.else_block.statements), True if condition is True else None))
            pending.append((iter(stmt.then_block.statements), False if condition is False else None))
        elif isinstance(stmt, ast.While):
            condition = _constant_condition(stmt.cond)
            if condition is True:
                # Check the loop body before warning about the rest of this list.
                pending[-1] = (scope, True)
            pending.append((iter(stmt.body.statements), False if condition is False else None))
        elif isinstance(stmt, ast.Block):
            pending.append((iter(stmt.statements), None))


def _constant_condition(expr: ast.Expr) -> int | bool | None:
    return const_eval(expr) if expr.type == "bool" else None


def _unreachable_warning(stmt: ast.Stmt, condition: bool) -> Diagnostic:
    value = "true" if condition else "false"
    return Diagnostic("L7", "warning", f"unreachable code: condition is always {value}", stmt.line, stmt.col)
