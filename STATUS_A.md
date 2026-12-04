# Part A status

## Done

Session 0 defines the token, AST and diagnostic interfaces and reserves the Part A entry points.

Session A1 implements `tokenize` with one-based source positions, comment skipping, EOF and `E-LEX` diagnostics. Lexer tests cover every token kind and all five example sources.

Session A2 completes `parse` and `format_ast` and publishes both on `origin/main`. Parser tests cover the grammar, source positions, syntax diagnostics and all five examples. The AST printer has a golden test for `running.ml`.

Session A3 implements L1–L5 in `analyze`. It annotates expressions, checks block scopes and reports errors in source order. All 162 tests pass, including 39 semantic cases. `errors.ml` produces L1, L3 and L4 on lines 1, 2 and 3. Both `loop.ml` and `branch.ml` pass semantic analysis.

## Next

In A4, add L6 for unread declarations and L7 for unreachable code. `SymbolTable.pop()` returns the scope's declarations with their positions and read flags for L6.

## Notes for the other side

Device 2 can now use `minilang.parser.parse(source)` to build real ASTs for TAC generation and pipeline tests. Use `minilang.ast_printer.format_ast(program)` to inspect the tree.
Device 2 can call `minilang.semantic.analyze(program)` on the parsed tree before TAC generation. It fills expression types in place and returns diagnostics. L5 counts a preceding assignment inside a branch or loop even when that block may never execute.

## Contract change request

None.
