import pytest

from minilang import tokens
from minilang.diagnostics import Diagnostic, MiniLangSyntaxError
from minilang.lexer import tokenize
from minilang.tokens import Token


@pytest.mark.parametrize(
    ("lexeme", "kind"),
    [
        ("int", tokens.INT),
        ("bool", tokens.BOOL),
        ("if", tokens.IF),
        ("else", tokens.ELSE),
        ("while", tokens.WHILE),
        ("print", tokens.PRINT),
        ("true", tokens.TRUE),
        ("false", tokens.FALSE),
        ("name_2", tokens.IDENT),
        ("2048", tokens.INT_LITERAL),
        ("+", tokens.PLUS),
        ("-", tokens.MINUS),
        ("*", tokens.STAR),
        ("/", tokens.SLASH),
        ("%", tokens.PERCENT),
        ("<", tokens.LT),
        ("<=", tokens.LE),
        (">", tokens.GT),
        (">=", tokens.GE),
        ("==", tokens.EQ),
        ("!=", tokens.NE),
        ("&&", tokens.AND),
        ("||", tokens.OR),
        ("!", tokens.NOT),
        ("=", tokens.ASSIGN),
        ("(", tokens.LPAREN),
        (")", tokens.RPAREN),
        ("{", tokens.LBRACE),
        ("}", tokens.RBRACE),
        (";", tokens.SEMI),
    ],
)
def test_token_kind(lexeme, kind):
    assert tokenize(lexeme) == [
        Token(kind, lexeme, 1, 1),
        Token(tokens.EOF, "", 1, len(lexeme) + 1),
    ]


def test_empty_source():
    assert tokenize("") == [Token(tokens.EOF, "", 1, 1)]


def test_positions_across_lines():
    assert tokenize("int x;\r\n\t\n  x=42;\n") == [
        Token(tokens.INT, "int", 1, 1),
        Token(tokens.IDENT, "x", 1, 5),
        Token(tokens.SEMI, ";", 1, 6),
        Token(tokens.IDENT, "x", 3, 3),
        Token(tokens.ASSIGN, "=", 3, 4),
        Token(tokens.INT_LITERAL, "42", 3, 5),
        Token(tokens.SEMI, ";", 3, 7),
        Token(tokens.EOF, "", 4, 1),
    ]


def test_comments_end_at_newline_or_eof():
    assert tokenize("// @\r\n8/2// &") == [
        Token(tokens.INT_LITERAL, "8", 2, 1),
        Token(tokens.SLASH, "/", 2, 2),
        Token(tokens.INT_LITERAL, "2", 2, 3),
        Token(tokens.EOF, "", 2, 8),
    ]


@pytest.mark.parametrize(
    ("source", "line", "col"),
    [("", 1, 1), ("// one\r\n// two", 2, 7)],
)
def test_empty_and_comment_only_inputs_emit_just_eof(source, line, col):
    assert tokenize(source) == [Token(tokens.EOF, "", line, col)]


def test_keywords_require_a_full_identifier_match():
    assert tokenize("integer int int_2") == [
        Token(tokens.IDENT, "integer", 1, 1),
        Token(tokens.INT, "int", 1, 9),
        Token(tokens.IDENT, "int_2", 1, 13),
        Token(tokens.EOF, "", 1, 18),
    ]


def test_two_character_operators_take_precedence():
    assert tokenize("===<=<>= >!=!&&||") == [
        Token(tokens.EQ, "==", 1, 1),
        Token(tokens.ASSIGN, "=", 1, 3),
        Token(tokens.LE, "<=", 1, 4),
        Token(tokens.LT, "<", 1, 6),
        Token(tokens.GE, ">=", 1, 7),
        Token(tokens.GT, ">", 1, 10),
        Token(tokens.NE, "!=", 1, 11),
        Token(tokens.NOT, "!", 1, 13),
        Token(tokens.AND, "&&", 1, 14),
        Token(tokens.OR, "||", 1, 16),
        Token(tokens.EOF, "", 1, 18),
    ]


@pytest.mark.parametrize("name", ["running", "loop", "branch", "unreachable", "errors"])
def test_examples_tokenize(examples_dir, name):
    result = tokenize((examples_dir / f"{name}.ml").read_text(encoding="utf-8"))

    assert len(result) > 1
    assert result[-1].kind == tokens.EOF


@pytest.mark.parametrize("char", ["@", "&", "|", "_"])
def test_invalid_character_reports_its_location(char):
    with pytest.raises(MiniLangSyntaxError) as error:
        tokenize(f"int x;\n  {char}")

    assert error.value.diagnostic == Diagnostic(
        "E-LEX", "error", f"unexpected character {char!r}", 2, 3
    )
