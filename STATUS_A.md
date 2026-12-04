# Part A status

## Done

Session 0 defines the token, AST and diagnostic interfaces and reserves the Part A entry points.

Session A1 implements `tokenize` with one-based source positions, comment skipping, EOF and `E-LEX` diagnostics. Lexer tests cover every token kind and all five example sources.

## Next

Implement parsing against the grammar in guide section 3 using `tokenize`.

## Notes for the other side

Part B can construct AST nodes directly for TAC tests while the parser is in development.
The lexer is ready for parser integration and raises `MiniLangSyntaxError` for invalid input.

## Contract change request

None.
