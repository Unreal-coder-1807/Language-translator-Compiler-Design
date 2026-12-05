# MiniLang Analyzer and Optimizer

MiniLang Analyzer and Optimizer is a small compiler front end and optimizer. The lexer and parser build an abstract syntax tree (AST). Semantic analysis checks names and types and reports seven lint rules with source locations. The compiler lowers programs without errors to three-address code (TAC) and runs five optimization passes until the TAC stops changing. A TAC interpreter compares the printed output or runtime errors of the original and optimized code.

## Install

Use Python 3.10 or newer. From the repository root, run this command in your Python environment. The `dev` extra includes pytest.

```sh
pip install -e .[dev]
```

## Run

Run the example with TAC listings and optimization statistics.

```sh
minilang examples/running.ml --tac --stats
```

The example reports an unread variable on line 3 and reduces seven TAC instructions to `print 10`. The last three lines show the program's output and the result of comparing both executions.

```text
Program output:
10
Equivalence check: PASSED
```

| Flag | Behavior |
| --- | --- |
| `-h`, `--help` | Show usage and exit. |
| `--ast` | Show the abstract syntax tree when the source parses. |
| `--tac` | Show both TAC listings in addition to their instruction counts. |
| `--stats` | Show the number of instruction rewrites or removals per pass. |
| `--no-opt` | Skip optimization and run the original TAC once. Both reported instruction counts are the same. |

Warnings allow execution to continue. Source errors stop compilation before TAC generation. The CLI exits with status 1 for a source error, runtime error or failed equivalence check, and status 2 for invalid arguments or a file-reading error. Two matching runtime errors pass equivalence and still produce exit status 1.

## Local web UI

Install the optional Streamlit extra from the repository root, then launch the interface.

```sh
pip install -e ".[ui]"
minilang-ui
```

The launcher opens the browser at `http://127.0.0.1:8501/`. Use `minilang-ui --port 8080` to choose another port. Press **Ctrl+C** in the terminal to stop the server.

Choose **running** from **Examples** and click **Analyze**. With **Optimize** enabled, the results show **7** instructions before, **1** after, and **PASSED** for the behaviour check. **Program output** shows `10`.

Edit the source and click **Analyze** again to see diagnostics with source locations and suggested fixes. The before listing strikes through removed instructions. Use **Optimization passes** for the change counts and **Source tree** to inspect the parsed program.

## Run tests

```sh
pytest -q
```

## Folder layout

| Path | Contents |
| --- | --- |
| `src/minilang/` | Compiler front end, lint checks, TAC, optimizer, interpreter and CLI |
| `examples/` | MiniLang source examples and expected print output for runnable examples |
| `tests/` | Test suite and fixtures for lint, optimization and end-to-end compilation |
| `docs/` | Project guide and team workflow |
| `docs/report/` | [Final report](docs/report/final_report.md) and [source code appendix](docs/report/source_code_appendix.md) |
| `screenshots/` | Directory for the CLI captures listed in the report |

## MiniLang syntax

- Declare an integer or Boolean with an optional initializer, such as `int x;` or `bool ready = true;`. Assign a value with `x = 5;`. Declare names before using them and assign a value before reading them.
- Start a name with a letter, followed by letters, digits or underscores. Each name must be unique among the currently open scopes.
- Use `if (ready) { print(x); } else { print(0); }` for branching and `while (x > 0) { x = x - 1; }` for loops. The `else` block is optional. Conditions are Boolean, and braces create a block scope.
- Use `print(x);` to print an integer or Boolean. The Boolean literals are `true` and `false`. Start a line comment with `//`.
- Arithmetic uses `+`, `-`, `*`, `/` and `%`, with unary `-` for negation. Integer division truncates toward zero. Ordering comparisons (`<`, `<=`, `>` and `>=`) use integers, and `==` and `!=` compare values of the same type. Boolean logic uses `&&`, `||` and `!`. Both operands of a binary Boolean operator are evaluated. Parentheses group expressions.

See the full grammar in the [project guide](docs/GUIDE.md), the Python interfaces and TAC format in the [contract](CONTRACT.md), and the development routine in the [team workflow](docs/WORKFLOW.md).

## Limitations

- The language supports integers and Booleans. Functions, arrays, strings and floating-point values are outside its scope. Execution uses the TAC interpreter.
- The read-before-assignment check follows source order. A write inside a skipped branch can satisfy that check and still leave a later read uninitialized at runtime.
- Constant propagation clears known values at labels and jumps. Loop-specific optimizations such as unrolling are outside the current optimizer's scope.
- Each interpreter run has a budget of 1,000,000 TAC instructions, including labels. Equivalence compares the outcomes of those bounded runs.
