# Report screenshot commands

From the repository root, activate the virtual environment with the dev dependencies installed. Run each command separately and save a screenshot of the command and its terminal output under `screenshots/`.

| Terminal command | Screenshot filename |
| --- | --- |
| `minilang examples/running.ml --tac --stats` | `01_running.png` |
| `minilang examples/loop.ml --tac --stats` | `02_loop.png` |
| `minilang examples/branch.ml --tac --stats` | `03_branch.png` |
| `minilang examples/unreachable.ml --tac --stats` | `04_unreachable.png` |
| `minilang examples/errors.ml --tac --stats` | `05_errors.png` |
| `pytest -q` | `06_tests_passing.png` |
| `minilang-ui` (choose **running** and click **Analyze** in the browser) | `07_ui_running.png` |

`errors.ml` is expected to exit with code 1 after printing its three semantic errors.

For the web UI screenshot, first run `pip install -e ".[ui]"`. Capture the browser with the **PASSED** behaviour check, **7** instructions before, **1** after, and the program output `10`.

For the running example with the AST included, use `minilang examples/running.ml --tac --stats --ast`. The captured output is in [running_ast.txt](outputs/running_ast.txt).
