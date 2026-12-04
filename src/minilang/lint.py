"""Report unread declarations and statically unreachable statements."""

from collections.abc import Iterator

from . import ast_nodes as ast, ops
from .diagnostics import Diagnostic
from .semantic import Symbol, _Analyzer


def const_eval(expr: ast.Expr) -> int | bool | None:
    """Evaluate literal-only expressions with MiniLang operator semantics."""
    if isinstance(expr, (ast.IntLit, ast.BoolLit)):
        return expr.value

    try:
        if isinstance(expr, ast.Unary):
            operand = const_eval(expr.operand)
            if operand is not None:
                return ops.eval_unop(expr.op, operand)
        elif isinstance(expr, ast.Binary):
            left = const_eval(expr.left)
            right = const_eval(expr.right)
            if left is not None and right is not None:
                return ops.eval_binop(expr.op, left, right)
    except ops.MiniLangRuntimeError:
        return None
    return None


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


def _reachability_warnings(
    statements: list[ast.Stmt], *, unreachable_condition: bool | None = None
) -> Iterator[Diagnostic]:
    if unreachable_condition is not None:
        if statements:
            yield _unreachable_warning(statements[0], unreachable_condition)
        return

    for index, stmt in enumerate(statements):
        if isinstance(stmt, ast.If):
            condition = _constant_condition(stmt.cond)
            yield from _reachability_warnings(
                stmt.then_block.statements, unreachable_condition=False if condition is False else None
            )
            if stmt.else_block is not None:
                yield from _reachability_warnings(
                    stmt.else_block.statements, unreachable_condition=True if condition is True else None
                )
        elif isinstance(stmt, ast.While):
            condition = _constant_condition(stmt.cond)
            yield from _reachability_warnings(
                stmt.body.statements, unreachable_condition=False if condition is False else None
            )
            if condition is True and index + 1 < len(statements):
                yield _unreachable_warning(statements[index + 1], True)
                break
        elif isinstance(stmt, ast.Block):
            yield from _reachability_warnings(stmt.statements)


def _constant_condition(expr: ast.Expr) -> int | bool | None:
    return const_eval(expr) if expr.type == "bool" else None


def _unreachable_warning(stmt: ast.Stmt, condition: bool) -> Diagnostic:
    value = "true" if condition else "false"
    return Diagnostic("L7", "warning", f"unreachable code: condition is always {value}", stmt.line, stmt.col)
