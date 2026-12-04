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
