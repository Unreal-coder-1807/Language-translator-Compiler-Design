# Development workflow

## START (every session)

1. Run `git pull --rebase origin main` from the repository root.
2. If dependencies changed, run `pip install -e ".[dev]"` in your development environment.
3. Run `pytest -q`. If main fails, stop and tell the user before changing anything.
4. Read `CONTRACT.md`, `STATUS_A.md`, `STATUS_B.md` and the sections of `docs/GUIDE.md` named in your session prompt.
5. Edit only the files assigned to your part in the ownership table.

## FINISH (every session)

1. Run `pytest -q`. All tests must pass.
2. Update your own status file with completed work, next steps and notes for the other developer.
3. Stage only your own files with `git add` and commit with the message `<SESSION-ID>: <summary>`.
4. Run `git pull --rebase origin main`, then rerun `pytest -q`. If a rebase conflicts in a file you do not own, run `git rebase --abort` and tell the user.
5. Once the tests pass, run `git push origin main`. Never force-push.

## Contract changes

Leave the frozen files intact during Part A and Part B sessions. If an interface is wrong or incomplete, describe the proposed change under **Contract change request** in your status file. Finish the rest of your work and tell the user so both developers can agree on the change and one person can apply it.

## Ownership

| Owner | Files |
| --- | --- |
| Shared contract, frozen after Session 0 | `CONTRACT.md`, `pyproject.toml`, `docs/GUIDE.md`, `docs/WORKFLOW.md`, `src/minilang/{tokens,diagnostics,ast_nodes,tac,ops}.py`, `examples/`, `tests/conftest.py`, `tests/test_contract.py` |
| Part A (Device 1) | `src/minilang/{lexer,parser,ast_printer,semantic,lint}.py`, `tests/{test_lexer,test_parser,test_semantic,test_lint}.py`, `tests/lint_cases/`, `docs/report/part_a.md`, `STATUS_A.md` |
| Part B (Device 2) | `src/minilang/{tacgen,tac_parser,optimizer,interpreter,pipeline,cli}.py`, `tests/{test_tacgen,test_tac_parser,test_optimizer,test_interpreter,test_equivalence}.py`, `tests/opt_cases/`, `docs/report/part_b.md`, `STATUS_B.md` |
| Integration (both, in I1 and I2 only) | `tests/test_end_to_end.py`, `tests/e2e_cases/`, `README.md`, `docs/report/final_report.md`, `screenshots/` |
