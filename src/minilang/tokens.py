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
