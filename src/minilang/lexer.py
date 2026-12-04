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
