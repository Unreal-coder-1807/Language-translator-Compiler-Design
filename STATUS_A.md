# Part A status

## Done

Session 0 defines the token, AST and diagnostic interfaces and reserves the Part A entry points.

Session A1 implements `tokenize` with one-based source positions, comment skipping, EOF and `E-LEX` diagnostics. Lexer tests cover every token kind and all five example sources.

Session A2 completes `parse` and `format_ast` and publishes both on `origin/main`. Parser tests cover the grammar, source positions, syntax diagnostics and all five examples. The AST printer has a golden test for `running.ml`.

## Next

Implement semantic analysis and lint rules against the parsed AST.

## Notes for the other side

Device 2 can now use `minilang.parser.parse(source)` to build real ASTs for TAC generation and pipeline tests. Use `minilang.ast_printer.format_ast(program)` to inspect the tree.
`errors.ml` parses successfully and remains available for semantic diagnostic tests.

## Contract change request

None.
