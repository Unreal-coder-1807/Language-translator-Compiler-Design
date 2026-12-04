"""Check MiniLang declarations, assignments, expressions and conditions."""

from collections.abc import Iterator
from dataclasses import dataclass

from . import ast_nodes as ast
from .diagnostics import Diagnostic


@dataclass
class Symbol:
    """Track a declaration's type, location, writes and reads."""

    type: str
    line: int
    col: int
    assigned: bool = False
    used: bool = False


class SymbolTable:
    """Keep visible bindings and return the local declarations when a scope ends."""

    def __init__(self):
        self._scopes: list[dict[str, Symbol]] = []

    def push(self) -> None:
        """Open an empty scope."""
        self._scopes.append({})

    def pop(self) -> dict[str, Symbol]:
        """Close the current scope and return its declarations."""
        return self._scopes.pop()

    def lookup(self, name: str) -> Symbol | None:
        """Find a visible declaration, starting in the innermost scope."""
        for scope in reversed(self._scopes):
            if (symbol := scope.get(name)) is not None:
                return symbol
        return None

    def declare(self, decl: ast.VarDecl) -> Symbol | None:
        """Add a declaration unless its name is already visible."""
        if self.lookup(decl.name) is not None:
            return None
        symbol = Symbol(decl.type_name, decl.line, decl.col)
        self._scopes[-1][decl.name] = symbol
        return symbol


def analyze(program: ast.Program) -> list[Diagnostic]:
    """Annotate expression types and return L1 to L7 diagnostics in source order."""
    # Lint reuses the symbol records from this module when run on its own.
    from .lint import run_lint

    analyzer = _Analyzer()
    analyzer.visit_scope(program.statements)
    warnings = run_lint(program, closed_scopes=analyzer.closed_scopes)
    return sorted(analyzer.errors + warnings, key=lambda diag: (diag.line, diag.col))


def _postorder(expr: ast.Expr) -> Iterator[ast.Expr]:
    """Yield operands from left to right before yielding their operator."""
    pending = [(expr, False)]
    while pending:
        node, ready = pending.pop()
        if not ready and isinstance(node, ast.Binary):
            pending.extend(((node, True), (node.right, False), (node.left, False)))
        elif not ready and isinstance(node, ast.Unary):
            pending.extend(((node, True), (node.operand, False)))
        else:
            yield node


class _Analyzer:
    def __init__(self):
        self.symbols = SymbolTable()
        self.closed_scopes: list[dict[str, Symbol]] = []
        self.errors: list[Diagnostic] = []

    def _error(self, code: str, node: ast.Node, message: str) -> None:
        self.errors.append(Diagnostic(code, "error", message, node.line, node.col))

    def visit_scope(self, statements: list[ast.Stmt]) -> None:
        """Check statements in source order and save each completed scope."""
        self.symbols.push()
        # A marker closes each scope after its statements have been checked.
        pending: list[ast.Stmt | None] = [None, *reversed(statements)]
        while pending:
            stmt = pending.pop()
            if stmt is None:
                self.closed_scopes.append(self.symbols.pop())
            elif isinstance(stmt, ast.Block):
                self.symbols.push()
                pending.append(None)
                pending.extend(reversed(stmt.statements))
            else:
                self._statement(stmt, pending)

    def _statement(self, stmt: ast.Stmt, pending: list[ast.Stmt | None]) -> None:
        if isinstance(stmt, ast.VarDecl):
            symbol = self.symbols.declare(stmt)
            if symbol is None:
                self._error("L2", stmt, f"variable '{stmt.name}' is already declared")
            if stmt.init is not None:
                value_type = self._expression(stmt.init)
                self._check_assignment(stmt, stmt.type_name, value_type)
                if symbol is not None:
                    symbol.assigned = True
        elif isinstance(stmt, ast.Assign):
            symbol = self._lookup(stmt)
            # An assignment cannot initialize a read on its own right-hand side.
            value_type = self._expression(stmt.value)
            if symbol is not None:
                self._check_assignment(stmt, symbol.type, value_type)
                # L5 counts any preceding write, including one in a conditional block.
                symbol.assigned = True
        elif isinstance(stmt, ast.If):
            self._condition(stmt.cond)
            # Push the else block first so the then block is checked first.
            if stmt.else_block is not None:
                pending.append(stmt.else_block)
            pending.append(stmt.then_block)
        elif isinstance(stmt, ast.While):
            self._condition(stmt.cond)
            pending.append(stmt.body)
        elif isinstance(stmt, ast.Print):
            self._expression(stmt.value)

    def _lookup(self, node: ast.Assign | ast.VarRef) -> Symbol | None:
        symbol = self.symbols.lookup(node.name)
        if symbol is None:
            self._error("L1", node, f"undeclared variable '{node.name}'")
        return symbol

    def _check_assignment(
        self, stmt: ast.VarDecl | ast.Assign, target_type: str, value_type: str | None
    ) -> None:
        if value_type is not None and value_type != target_type:
            self._error("L3", stmt, f"cannot assign {value_type} to {target_type} variable '{stmt.name}'")

    def _condition(self, cond: ast.Expr) -> None:
        cond_type = self._expression(cond)
        if cond_type is not None and cond_type != "bool":
            self._error("L4", cond, f"condition must be bool, found {cond_type}")

    def _expression(self, expr: ast.Expr) -> str | None:
        for node in _postorder(expr):
            node.type = self._infer_type(node)
        return expr.type

    def _infer_type(self, expr: ast.Expr) -> str | None:
        if isinstance(expr, ast.IntLit):
            return "int"
        if isinstance(expr, ast.BoolLit):
            return "bool"
        if isinstance(expr, ast.VarRef):
            symbol = self._lookup(expr)
            if symbol is None:
                return None
            symbol.used = True
            if not symbol.assigned:
                self._error("L5", expr, f"variable '{expr.name}' is used before it is assigned")
            return symbol.type
        if isinstance(expr, ast.Unary):
            operand = expr.operand.type
            expected = {"-": "int", "!": "bool"}[expr.op]
            if operand is None:
                return None
            if operand == expected:
                return expected
            self._error("L3", expr, f"operator '{expr.op}' requires {expected}, found {operand}")
            return None
        if isinstance(expr, ast.Binary):
            left = expr.left.type
            right = expr.right.type
            # A child with an unknown type already has its own diagnostic.
            if left is None or right is None:
                return None
            if expr.op in ("==", "!="):
                if left == right:
                    return "bool"
                requirement = "operands of the same type"
            else:
                expected = "bool" if expr.op in ("&&", "||") else "int"
                if left == right == expected:
                    return "bool" if expr.op in ("<", "<=", ">", ">=") else expected
                requirement = f"{expected} operands"
            self._error("L3", expr, f"operator '{expr.op}' requires {requirement}, found {left} and {right}")
            return None
        raise TypeError(f"unknown expression {type(expr).__name__}")
