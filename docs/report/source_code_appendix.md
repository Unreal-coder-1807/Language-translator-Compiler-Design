# MiniLang source code appendix

## tokens.py

```python
"""Token kinds and one-based source locations."""

from dataclasses import dataclass


@dataclass(frozen=True)
class Token:
    kind: str
    lexeme: str
    line: int
    col: int


INT = "INT"
BOOL = "BOOL"
IF = "IF"
ELSE = "ELSE"
WHILE = "WHILE"
PRINT = "PRINT"
TRUE = "TRUE"
FALSE = "FALSE"

IDENT = "IDENT"
INT_LITERAL = "INT_LITERAL"

PLUS = "PLUS"
MINUS = "MINUS"
STAR = "STAR"
SLASH = "SLASH"
PERCENT = "PERCENT"
LT = "LT"
LE = "LE"
GT = "GT"
GE = "GE"
EQ = "EQ"
NE = "NE"
AND = "AND"
OR = "OR"
NOT = "NOT"
ASSIGN = "ASSIGN"

LPAREN = "LPAREN"
RPAREN = "RPAREN"
LBRACE = "LBRACE"
RBRACE = "RBRACE"
SEMI = "SEMI"

EOF = "EOF"
```

## diagnostics.py

```python
"""Diagnostics shared by the front end and CLI."""

from dataclasses import dataclass


@dataclass(frozen=True)
class Diagnostic:
    code: str
    severity: str
    message: str
    line: int
    col: int

    def format(self) -> str:
        return f"line {self.line}, col {self.col}: {self.severity} {self.code}: {self.message}"


class MiniLangSyntaxError(Exception):
    diagnostic: Diagnostic

    def __init__(self, diagnostic: Diagnostic):
        self.diagnostic = diagnostic
        super().__init__(diagnostic.format())
```

## ast_nodes.py

```python
"""Syntax tree shared by the parser, semantic analyzer and TAC generator."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Optional


@dataclass(kw_only=True)
class Node:
    line: int = 0
    col: int = 0


@dataclass(kw_only=True)
class Expr(Node):
    type: Optional[str] = None


@dataclass
class Stmt(Node):
    pass


@dataclass
class IntLit(Expr):
    value: int


@dataclass
class BoolLit(Expr):
    value: bool


@dataclass
class VarRef(Expr):
    name: str


@dataclass
class Unary(Expr):
    op: str
    operand: Expr


@dataclass
class Binary(Expr):
    op: str
    left: Expr
    right: Expr


@dataclass
class VarDecl(Stmt):
    type_name: str
    name: str
    init: Optional[Expr]


@dataclass
class Assign(Stmt):
    name: str
    value: Expr


@dataclass
class If(Stmt):
    cond: Expr
    then_block: Block
    else_block: Optional[Block]


@dataclass
class While(Stmt):
    cond: Expr
    body: Block


@dataclass
class Print(Stmt):
    value: Expr


@dataclass
class Block(Stmt):
    statements: list[Stmt]


@dataclass
class Program(Node):
    statements: list[Stmt]
```

## tac.py

```python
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
```

## ops.py

```python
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
```

## lexer.py

```python
"""Scan MiniLang source into tokens with one-based source positions."""

from . import tokens
from .diagnostics import Diagnostic, MiniLangSyntaxError
from .tokens import Token


KEYWORDS = {
    "int": tokens.INT,
    "bool": tokens.BOOL,
    "if": tokens.IF,
    "else": tokens.ELSE,
    "while": tokens.WHILE,
    "print": tokens.PRINT,
    "true": tokens.TRUE,
    "false": tokens.FALSE,
}

SINGLE_CHAR_TOKENS = {
    "+": tokens.PLUS,
    "-": tokens.MINUS,
    "*": tokens.STAR,
    "/": tokens.SLASH,
    "%": tokens.PERCENT,
    "<": tokens.LT,
    ">": tokens.GT,
    "!": tokens.NOT,
    "=": tokens.ASSIGN,
    "(": tokens.LPAREN,
    ")": tokens.RPAREN,
    "{": tokens.LBRACE,
    "}": tokens.RBRACE,
    ";": tokens.SEMI,
}

DOUBLE_CHAR_TOKENS = {
    "<=": tokens.LE,
    ">=": tokens.GE,
    "==": tokens.EQ,
    "!=": tokens.NE,
    "&&": tokens.AND,
    "||": tokens.OR,
}


def tokenize(source: str) -> list[Token]:
    """Return the source tokens followed by EOF, skipping whitespace and comments."""
    result: list[Token] = []
    index = 0
    line = col = 1
    length = len(source)

    while index < length:
        char = source[index]
        pair = source[index:index + 2]

        if char in "\r\n":
            # Windows line endings count as a single newline.
            index += 2 if pair == "\r\n" else 1
            line += 1
            col = 1
            continue
        if char.isspace():
            index += 1
            col += 1
            continue

        start = index
        # Recognize comments before treating a slash as an operator.
        if pair == "//":
            while index < length and source[index] not in "\r\n":
                index += 1
            col += index - start
            continue

        if char.isalpha():
            index += 1
            while index < length:
                char = source[index]
                if not (char.isalpha() or char.isdecimal() or char == "_"):
                    break
                index += 1
            kind = KEYWORDS.get(source[start:index], tokens.IDENT)
        elif char.isdecimal():
            index += 1
            while index < length and source[index].isdecimal():
                index += 1
            kind = tokens.INT_LITERAL
        # Match two-character operators before their single-character prefixes.
        elif pair in DOUBLE_CHAR_TOKENS:
            index += 2
            kind = DOUBLE_CHAR_TOKENS[pair]
        elif char in SINGLE_CHAR_TOKENS:
            index += 1
            kind = SINGLE_CHAR_TOKENS[char]
        else:
            raise MiniLangSyntaxError(
                Diagnostic("E-LEX", "error", f"unexpected character {char!r}", line, col)
            )

        result.append(Token(kind, source[start:index], line, col))
        col += index - start

    # The final cursor position also locates syntax errors at the end of input.
    result.append(Token(tokens.EOF, "", line, col))
    return result
```

## parser.py

```python
"""Recursive-descent parser for the MiniLang grammar."""

from collections.abc import Generator
from decimal import Decimal
from typing import Any, TypeVar

from . import ast_nodes as ast, tokens
from .diagnostics import Diagnostic, MiniLangSyntaxError
from .lexer import tokenize
from .tokens import Token


_Node = TypeVar("_Node", bound=ast.Node)
# Each suspended rule receives the AST node returned by the child it requested.
_Rule = Generator["_Rule", Any, _Node]

_BINARY_LEVELS = (
    (tokens.OR,),
    (tokens.AND,),
    (tokens.EQ, tokens.NE),
    (tokens.LT, tokens.LE, tokens.GT, tokens.GE),
    (tokens.PLUS, tokens.MINUS),
    (tokens.STAR, tokens.SLASH, tokens.PERCENT),
)


def parse(source: str) -> ast.Program:
    """Tokenize source and build its AST, raising the first lexer or parser error."""
    return _finish(_Parser(tokenize(source))._program())


def _finish(rule: _Rule[_Node]) -> _Node:
    """Run grammar rules that yield child rules at unbounded nesting points."""
    parents = []
    result = None
    while True:
        try:
            child = rule.send(result)
        except StopIteration as finished:
            result = finished.value
            if not parents:
                return result
            rule = parents.pop()
        else:
            parents.append(rule)
            rule = child
            result = None


class _Parser:
    def __init__(self, token_stream: list[Token]):
        self._tokens = token_stream
        self._index = 0

    @property
    def _current(self) -> Token:
        return self._tokens[self._index]

    def _advance(self) -> Token:
        token = self._current
        self._index += 1
        return token

    def _match(self, *kinds: str) -> Token | None:
        if self._current.kind in kinds:
            return self._advance()
        return None

    def _expect(self, kind: str, message: str) -> Token:
        if self._current.kind == kind:
            return self._advance()
        raise self._syntax_error(message)

    def _syntax_error(self, message: str) -> MiniLangSyntaxError:
        token = self._current
        return MiniLangSyntaxError(
            Diagnostic("E-SYNTAX", "error", message, token.line, token.col)
        )

    def _program(self) -> _Rule[ast.Program]:
        start = self._current
        statements = []
        while self._current.kind != tokens.EOF:
            statements.append((yield from self._statement()))
        return ast.Program(statements, line=start.line, col=start.col)

    def _statement(self) -> _Rule[ast.Stmt]:
        kind = self._current.kind
        if kind in (tokens.INT, tokens.BOOL):
            return (yield from self._declaration())
        if kind == tokens.IDENT:
            return (yield from self._assignment())
        if kind == tokens.IF:
            return (yield from self._if_stmt())
        if kind == tokens.WHILE:
            return (yield from self._while_stmt())
        if kind == tokens.PRINT:
            return (yield from self._print_stmt())
        if kind == tokens.LBRACE:
            return (yield from self._block())
        raise self._syntax_error(f"expected a statement, found {self._current.lexeme!r}")

    def _declaration(self) -> _Rule[ast.VarDecl]:
        start = self._type()
        name = self._expect(tokens.IDENT, "expected a variable name after type")
        init = (yield from self._expr()) if self._match(tokens.ASSIGN) else None
        self._expect(tokens.SEMI, "expected ';' after declaration")
        return ast.VarDecl(start.lexeme, name.lexeme, init, line=start.line, col=start.col)

    def _type(self) -> Token:
        token = self._match(tokens.INT, tokens.BOOL)
        if token is None:
            raise self._syntax_error("expected 'int' or 'bool'")
        return token

    def _assignment(self) -> _Rule[ast.Assign]:
        start = self._advance()
        self._expect(tokens.ASSIGN, "expected '=' after variable name")
        value = yield from self._expr()
        self._expect(tokens.SEMI, "expected ';' after expression")
        return ast.Assign(start.lexeme, value, line=start.line, col=start.col)

    def _if_stmt(self) -> _Rule[ast.If]:
        start = self._advance()
        self._expect(tokens.LPAREN, "expected '(' after 'if'")
        cond = yield from self._expr()
        self._expect(tokens.RPAREN, "expected ')' after condition")
        then_block = yield from self._block()
        else_block = (yield from self._block()) if self._match(tokens.ELSE) else None
        return ast.If(cond, then_block, else_block, line=start.line, col=start.col)

    def _while_stmt(self) -> _Rule[ast.While]:
        start = self._advance()
        self._expect(tokens.LPAREN, "expected '(' after 'while'")
        cond = yield from self._expr()
        self._expect(tokens.RPAREN, "expected ')' after condition")
        body = yield from self._block()
        return ast.While(cond, body, line=start.line, col=start.col)

    def _print_stmt(self) -> _Rule[ast.Print]:
        start = self._advance()
        self._expect(tokens.LPAREN, "expected '(' after 'print'")
        value = yield from self._expr()
        self._expect(tokens.RPAREN, "expected ')' after print expression")
        self._expect(tokens.SEMI, "expected ';' after print statement")
        return ast.Print(value, line=start.line, col=start.col)

    def _block(self) -> _Rule[ast.Block]:
        start = self._expect(tokens.LBRACE, "expected '{' to start block")
        statements = []
        # Stop at 'else' so a missing brace is reported before the branch.
        while self._current.kind not in (tokens.RBRACE, tokens.EOF, tokens.ELSE):
            # Blocks can nest without bound, so let the driver run the child.
            statements.append((yield self._statement()))
        self._expect(tokens.RBRACE, "expected '}' to close block")
        return ast.Block(statements, line=start.line, col=start.col)

    def _expr(self, level: int = 0) -> _Rule[ast.Expr]:
        if level == len(_BINARY_LEVELS):
            return (yield from self._unary())

        # Read tighter operands first, then build this level left to right.
        start = self._current
        left = yield from self._expr(level + 1)
        while (op := self._match(*_BINARY_LEVELS[level])) is not None:
            right = yield from self._expr(level + 1)
            left = ast.Binary(op.lexeme, left, right, line=start.line, col=start.col)
        return left

    def _unary(self) -> _Rule[ast.Expr]:
        operators = []
        while (op := self._match(tokens.MINUS, tokens.NOT)) is not None:
            operators.append(op)
        expr = yield from self._primary()
        # The rightmost prefix is applied to the primary first.
        for op in reversed(operators):
            expr = ast.Unary(op.lexeme, expr, line=op.line, col=op.col)
        return expr

    def _primary(self) -> _Rule[ast.Expr]:
        token = self._current
        if self._match(tokens.INT_LITERAL):
            # Decimal conversion preserves unbounded literals on Python 3.11+.
            return ast.IntLit(int(Decimal(token.lexeme)), line=token.line, col=token.col)
        if self._match(tokens.TRUE, tokens.FALSE):
            return ast.BoolLit(token.kind == tokens.TRUE, line=token.line, col=token.col)
        if self._match(tokens.IDENT):
            return ast.VarRef(token.lexeme, line=token.line, col=token.col)
        if self._match(tokens.LPAREN):
            # Restart precedence inside parentheses without adding a Python frame.
            expr = yield self._expr()
            self._expect(tokens.RPAREN, "expected ')' after expression")
            return expr
        raise self._syntax_error("expected an expression")
```

## ast_printer.py

```python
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
```

## semantic.py

```python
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
```

## lint.py

```python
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
```

## tacgen.py

```python
"""Lower a MiniLang syntax tree to three-address code."""

from itertools import count

from . import ast_nodes as ast
from .tac import Assign, BinOp, Const, IfFalse, Instr, Jump, Label, Name, Operand, Print, UnOp


_Pending = list[ast.Stmt | Jump | Label]


def generate(program: ast.Program) -> list[Instr]:
    """Generate TAC with fresh temporary and label numbering."""
    return _Generator().lower_program(program)


class _Generator:
    def __init__(self) -> None:
        self.instructions: list[Instr] = []
        self.temps = count(1)
        self.labels = count(1)

    def _new_temp(self) -> str:
        return f"_t{next(self.temps)}"

    def _new_label(self) -> str:
        return f"L{next(self.labels)}"

    def lower_program(self, program: ast.Program) -> list[Instr]:
        self._lower_statements(program.statements)
        return self.instructions

    def _lower_statements(self, statements: list[ast.Stmt]) -> None:
        # Keep block contents and the jumps/labels that follow them in source order.
        pending: _Pending = list(reversed(statements))
        while pending:
            statement = pending.pop()
            match statement:
                case ast.VarDecl():
                    self._lower_var_decl(statement)
                case ast.Assign():
                    self._lower_assign(statement)
                case ast.Print():
                    self._lower_print(statement)
                case ast.If():
                    self._lower_if(statement, pending)
                case ast.While():
                    self._lower_while(statement, pending)
                case ast.Block():
                    pending.extend(reversed(statement.statements))
                case Jump() | Label():
                    self.instructions.append(statement)
                case _:
                    raise TypeError(f"Unknown MiniLang statement: {statement!r}")

    def _lower_var_decl(self, statement: ast.VarDecl) -> None:
        if statement.init is not None:
            value = self._lower_expr(statement.init)
            self.instructions.append(Assign(statement.name, value))

    def _lower_assign(self, statement: ast.Assign) -> None:
        value = self._lower_expr(statement.value)
        self.instructions.append(Assign(statement.name, value))

    def _lower_print(self, statement: ast.Print) -> None:
        value = self._lower_expr(statement.value)
        self.instructions.append(Print(value))

    def _lower_if(self, statement: ast.If, pending: _Pending) -> None:
        condition = self._lower_expr(statement.cond)
        else_block = statement.else_block
        false_label = self._new_label()
        self.instructions.append(IfFalse(condition, false_label))
        if else_block is None:
            pending.extend((Label(false_label), statement.then_block))
        else:
            end_label = self._new_label()
            pending.extend(reversed((
                statement.then_block, Jump(end_label), Label(false_label), else_block, Label(end_label),
            )))

    def _lower_while(self, statement: ast.While, pending: _Pending) -> None:
        start_label = self._new_label()
        end_label = self._new_label()

        self.instructions.append(Label(start_label))
        condition = self._lower_expr(statement.cond)
        self.instructions.append(IfFalse(condition, end_label))
        pending.extend(reversed((statement.body, Jump(start_label), Label(end_label))))

    def _lower_expr(self, expr: ast.Expr) -> Operand:
        # Visit operands left to right, then emit the operator once both are ready.
        pending = [(expr, False)]
        values: list[Operand] = []
        while pending:
            node, ready = pending.pop()
            match node:
                case ast.IntLit() | ast.BoolLit():
                    values.append(Const(node.value))
                case ast.VarRef():
                    values.append(Name(node.name))
                case ast.Unary() if not ready:
                    pending.extend(((node, True), (node.operand, False)))
                case ast.Binary() if not ready:
                    pending.extend(((node, True), (node.right, False), (node.left, False)))
                case ast.Unary():
                    dest = self._new_temp()
                    self.instructions.append(UnOp(dest, node.op, values.pop()))
                    values.append(Name(dest))
                case ast.Binary():
                    right = values.pop()
                    left = values.pop()
                    dest = self._new_temp()
                    self.instructions.append(BinOp(dest, node.op, left, right))
                    values.append(Name(dest))
                case _:
                    raise TypeError(f"Unknown MiniLang expression: {node!r}")
        return values.pop()
```

## tac_parser.py

```python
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
```

## optimizer.py

```python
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
```

## interpreter.py

```python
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
```

## pipeline.py

```python
"""Compile MiniLang source and compare its TAC execution before and after optimization."""

from dataclasses import dataclass, field

from .diagnostics import Diagnostic, MiniLangSyntaxError
from .interpreter import run
from .ops import MiniLangRuntimeError
from .optimizer import optimize
from .parser import parse
from .semantic import analyze
from .tac import Instr
from .tacgen import generate


@dataclass
class CompileResult:
    """The result of compilation, with execution errors reported separately."""

    diagnostics: list[Diagnostic] = field(default_factory=list)
    ok: bool = False
    tac_before: list[Instr] = field(default_factory=list)
    tac_after: list[Instr] = field(default_factory=list)
    stats: dict[str, int] = field(default_factory=dict)
    output_before: list[str] | None = None
    output_after: list[str] | None = None
    equivalent: bool | None = None
    runtime_error: str | None = None


def _execute(instrs: list[Instr]) -> tuple[list[str] | None, str | None]:
    try:
        return run(instrs), None
    except MiniLangRuntimeError as error:
        return None, str(error)


def compile_source(source: str, optimize_code: bool = True) -> CompileResult:
    try:
        program = parse(source)
    except MiniLangSyntaxError as error:
        return CompileResult(diagnostics=[error.diagnostic])

    diagnostics = analyze(program)
    if any(d.severity == "error" for d in diagnostics):
        return CompileResult(diagnostics=diagnostics)

    before = generate(program)
    output_before, error_before = _execute(before)
    if optimize_code:
        optimized = optimize(before)
        after, stats = optimized.instrs, optimized.stats
        output_after, error_after = _execute(after)
    else:
        after, stats = before.copy(), {}
        output_after, error_after = output_before, error_before

    return CompileResult(
        diagnostics=diagnostics,
        ok=True,
        tac_before=before,
        tac_after=after,
        stats=stats,
        output_before=output_before,
        output_after=output_after,
        equivalent=(output_before, error_before) == (output_after, error_after),
        runtime_error=error_before if error_before is not None else error_after,
    )
```

## cli.py

```python
"""Command-line interface for the MiniLang compiler."""

import argparse
import sys
from pathlib import Path

from .ast_printer import format_ast
from .diagnostics import MiniLangSyntaxError
from .parser import parse
from .pipeline import compile_source
from .tac import format_tac


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(prog="minilang", description="Analyze and optimize MiniLang.")
    parser.add_argument("file", metavar="FILE", type=Path, help="MiniLang source file")
    parser.add_argument("--no-opt", action="store_true", help="skip optimization")
    parser.add_argument("--tac", action="store_true", help="show TAC listings")
    parser.add_argument("--ast", action="store_true", help="show the abstract syntax tree")
    parser.add_argument("--stats", action="store_true", help="show per-pass change counts")
    try:
        args = parser.parse_args(argv)
    except SystemExit as exit_status:
        return exit_status.code

    try:
        source = args.file.read_text(encoding="utf-8")
    except (OSError, UnicodeError) as error:
        print(f"minilang: cannot read {args.file}: {error}", file=sys.stderr)
        return 2

    result = compile_source(source, optimize_code=not args.no_opt)
    for diagnostic in result.diagnostics:
        print(diagnostic.format())

    if args.ast:
        try:
            print(format_ast(parse(source)))
        except MiniLangSyntaxError:
            pass  # The pipeline already reported the parse error.

    if not result.ok:
        return 1

    for stage, instrs in (("before", result.tac_before), ("after", result.tac_after)):
        print(f"TAC {stage} ({len(instrs)} instructions)")
        if args.tac and instrs:
            print(format_tac(instrs))

    if args.stats:
        print("Optimization statistics:")
        if result.stats:
            width = max(len(name) for name in result.stats)
            print(f"{'Pass':<{width}}  Changes")
            for name, changes in result.stats.items():
                print(f"{name:<{width}}  {changes:>7}")
        else:
            print("Optimization disabled.")

    print("Program output:")
    for line in result.output_after or []:
        print(line)
    if result.runtime_error is not None:
        print(f"Runtime error: {result.runtime_error}")
    print("Equivalence check: PASSED" if result.equivalent else "Equivalence check: FAILED")
    return 0 if result.runtime_error is None and result.equivalent else 1


if __name__ == "__main__":
    sys.exit(main())
```
