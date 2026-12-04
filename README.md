# MiniLang Analyzer and Optimizer

MiniLang checks small integer and Boolean programs and optimizes their three-address code. Session 0 provides the shared data types, operator semantics, examples and contract tests for the two developers.

With Python 3.10 or newer, run these commands from the repository root in a virtual environment.

```sh
pip install -e ".[dev]"
pytest -q
```

For the language grammar, read [the project guide](docs/GUIDE.md). For the Python interfaces and TAC format, read [the contract](CONTRACT.md). Each development session follows [the team workflow](docs/WORKFLOW.md).
