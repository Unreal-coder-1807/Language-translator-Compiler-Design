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
