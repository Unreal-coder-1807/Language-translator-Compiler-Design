"""Recursive-descent parser for the MiniLang grammar."""

from collections.abc import Callable
from decimal import Decimal

from . import ast_nodes as ast, tokens
from .diagnostics import Diagnostic, MiniLangSyntaxError
from .lexer import tokenize
from .tokens import Token


def parse(source: str) -> ast.Program:
    return _Parser(tokenize(source))._program()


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

    def _program(self) -> ast.Program:
        start = self._current
        statements = []
        while self._current.kind != tokens.EOF:
            statements.append(self._statement())
        return ast.Program(statements, line=start.line, col=start.col)

    def _statement(self) -> ast.Stmt:
        kind = self._current.kind
        if kind in (tokens.INT, tokens.BOOL):
            return self._declaration()
        if kind == tokens.IDENT:
            return self._assignment()
        if kind == tokens.IF:
            return self._if_stmt()
        if kind == tokens.WHILE:
            return self._while_stmt()
        if kind == tokens.PRINT:
            return self._print_stmt()
        if kind == tokens.LBRACE:
            return self._block()
        raise self._syntax_error(f"expected a statement, found {self._current.lexeme!r}")

    def _declaration(self) -> ast.VarDecl:
        start = self._type()
        name = self._expect(tokens.IDENT, "expected a variable name after type")
        init = self._expr() if self._match(tokens.ASSIGN) else None
        self._expect(tokens.SEMI, "expected ';' after declaration")
        return ast.VarDecl(start.lexeme, name.lexeme, init, line=start.line, col=start.col)

    def _type(self) -> Token:
        token = self._match(tokens.INT, tokens.BOOL)
        if token is None:
            raise self._syntax_error("expected 'int' or 'bool'")
        return token

    def _assignment(self) -> ast.Assign:
        start = self._advance()
        self._expect(tokens.ASSIGN, "expected '=' after variable name")
        value = self._expr()
        self._expect(tokens.SEMI, "expected ';' after expression")
        return ast.Assign(start.lexeme, value, line=start.line, col=start.col)

    def _if_stmt(self) -> ast.If:
        start = self._advance()
        self._expect(tokens.LPAREN, "expected '(' after 'if'")
        cond = self._expr()
        self._expect(tokens.RPAREN, "expected ')' after condition")
        then_block = self._block()
        else_block = self._block() if self._match(tokens.ELSE) else None
        return ast.If(cond, then_block, else_block, line=start.line, col=start.col)

    def _while_stmt(self) -> ast.While:
        start = self._advance()
        self._expect(tokens.LPAREN, "expected '(' after 'while'")
        cond = self._expr()
        self._expect(tokens.RPAREN, "expected ')' after condition")
        body = self._block()
        return ast.While(cond, body, line=start.line, col=start.col)

    def _print_stmt(self) -> ast.Print:
        start = self._advance()
        self._expect(tokens.LPAREN, "expected '(' after 'print'")
        value = self._expr()
        self._expect(tokens.RPAREN, "expected ')' after print expression")
        self._expect(tokens.SEMI, "expected ';' after print statement")
        return ast.Print(value, line=start.line, col=start.col)

    def _block(self) -> ast.Block:
        start = self._expect(tokens.LBRACE, "expected '{' to start block")
        statements = []
        while self._current.kind not in (tokens.RBRACE, tokens.EOF, tokens.ELSE):
            statements.append(self._statement())
        self._expect(tokens.RBRACE, "expected '}' to close block")
        return ast.Block(statements, line=start.line, col=start.col)

    def _expr(self) -> ast.Expr:
        return self._or_expr()

    def _or_expr(self) -> ast.Expr:
        return self._binary(self._and_expr, tokens.OR)

    def _and_expr(self) -> ast.Expr:
        return self._binary(self._equality, tokens.AND)

    def _equality(self) -> ast.Expr:
        return self._binary(self._relational, tokens.EQ, tokens.NE)

    def _relational(self) -> ast.Expr:
        return self._binary(self._additive, tokens.LT, tokens.LE, tokens.GT, tokens.GE)

    def _additive(self) -> ast.Expr:
        return self._binary(self._term, tokens.PLUS, tokens.MINUS)

    def _term(self) -> ast.Expr:
        return self._binary(self._unary, tokens.STAR, tokens.SLASH, tokens.PERCENT)

    def _binary(self, operand: Callable[[], ast.Expr], *kinds: str) -> ast.Expr:
        start = self._current
        left = operand()
        while (op := self._match(*kinds)) is not None:
            right = operand()
            left = ast.Binary(op.lexeme, left, right, line=start.line, col=start.col)
        return left

    def _unary(self) -> ast.Expr:
        op = self._match(tokens.MINUS, tokens.NOT)
        if op is not None:
            return ast.Unary(op.lexeme, self._unary(), line=op.line, col=op.col)
        return self._primary()

    def _primary(self) -> ast.Expr:
        token = self._current
        if self._match(tokens.INT_LITERAL):
            # Decimal conversion preserves unbounded literals on Python 3.11+.
            return ast.IntLit(int(Decimal(token.lexeme)), line=token.line, col=token.col)
        if self._match(tokens.TRUE, tokens.FALSE):
            return ast.BoolLit(token.kind == tokens.TRUE, line=token.line, col=token.col)
        if self._match(tokens.IDENT):
            return ast.VarRef(token.lexeme, line=token.line, col=token.col)
        if self._match(tokens.LPAREN):
            expr = self._expr()
            self._expect(tokens.RPAREN, "expected ')' after expression")
            return expr
        raise self._syntax_error("expected an expression")
