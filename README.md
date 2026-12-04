# MiniLang Analyzer and Optimizer

MiniLang Analyzer and Optimizer is a small compiler front end and optimizer. It checks MiniLang programs for errors and warnings with source locations, then translates programs without errors into three-address code (TAC) and simplifies it. A TAC interpreter runs the original and optimized code so their printed output can be compared.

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

Use `--ast` to see the syntax tree or `--no-opt` to run the original TAC alone. Source errors stop compilation before TAC generation. Warnings allow execution to continue.

## Run tests

```sh
pytest -q
```

## Folder layout

| Path | Contents |
| --- | --- |
| `src/minilang/` | Compiler front end, lint checks, TAC, optimizer, interpreter and CLI |
| `examples/` | MiniLang source examples and expected print output for runnable examples |
| `tests/` | Test suite and fixtures, including lint and optimizer cases |
| `docs/` | Project guide and team workflow |
| `docs/report/` | [Final report](docs/report/final_report.md) and [source code appendix](docs/report/source_code_appendix.md) |
| `screenshots/` | Directory for the CLI captures listed in the report |

## MiniLang syntax

- Declare an integer or Boolean with an optional initializer, such as `int x;` or `bool ready = true;`. Assign a value with `x = 5;`. Declare names before using them and assign a value before reading them.
- Start a name with a letter, followed by letters, digits or underscores. Each name must be unique among the currently open scopes.
- Use `if (ready) { print(x); } else { print(0); }` for branching and `while (x > 0) { x = x - 1; }` for loops. Conditions are Boolean, and braces create a block scope.
- Use `print(x);` to print an integer or Boolean. The Boolean literals are `true` and `false`. Start a line comment with `//`.
- Arithmetic uses `+`, `-`, `*`, `/` and `%`. Integer division truncates toward zero. Ordering comparisons (`<`, `<=`, `>` and `>=`) use integers, and `==` and `!=` compare values of the same type. Boolean logic uses `&&`, `||` and `!`. Both operands of a binary Boolean operator are evaluated. Parentheses group expressions.

See the full grammar in the [project guide](docs/GUIDE.md), the Python interfaces and TAC format in the [contract](CONTRACT.md), and the development routine in the [team workflow](docs/WORKFLOW.md).
