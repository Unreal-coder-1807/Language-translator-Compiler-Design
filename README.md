# MiniLang Analyzer and Optimizer

MiniLang Analyzer and Optimizer is a small compiler front end and optimizer. It checks MiniLang programs for errors and warnings with source locations, then translates programs without errors into three-address code (TAC) and simplifies it. A TAC interpreter runs the original and optimized code so their printed output can be compared.

## Install

Use Python 3.10 or newer. From the repository root, run this command in your Python environment. The `dev` extra includes pytest.

```sh
pip install -e .[dev]
```

[[VERIFY-I2]]

## Run

Run the example with TAC listings and optimization statistics.

```sh
minilang examples/running.ml --tac --stats
```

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
| `docs/report/` | Project report draft |

## MiniLang syntax

- Declare an integer or Boolean with an optional initializer, such as `int x;` or `bool ready = true;`. Assign a value with `x = 5;`. Declare names before using them and assign a value before reading them.
- Use `if (ready) { print(x); } else { print(0); }` for branching and `while (x > 0) { x = x - 1; }` for loops. Conditions are Boolean, and braces create a block scope.
- Use `print(expr);` to print an integer or Boolean. Start a line comment with `//`.
- Arithmetic uses `+`, `-`, `*`, `/` and `%`. Comparisons use `<`, `<=`, `>`, `>=`, `==` and `!=`. Boolean logic uses `&&`, `||` and `!`. Parentheses group expressions.

See the full grammar in the [project guide](docs/GUIDE.md), the Python interfaces and TAC format in the [contract](CONTRACT.md), and the development routine in the [team workflow](docs/WORKFLOW.md).
