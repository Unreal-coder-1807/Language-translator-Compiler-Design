import subprocess
import sys

import pytest

from minilang import pipeline
from minilang.cli import main
from minilang.diagnostics import Diagnostic
from minilang.tac import Const, OptResult, Print


def test_running_cli_full_report(monkeypatch, examples_dir, capsys):
    warning = Diagnostic("L6", "warning", "variable 'unused' is declared but never used", 3, 5)
    monkeypatch.setattr(pipeline, "analyze", lambda program: [warning])
    assert main([str(examples_dir / "running.ml"), "--ast", "--tac", "--stats"]) == 0
    captured = capsys.readouterr()
    assert captured.err == ""
    lines = captured.out.splitlines()
    assert lines[0] == warning.format()
    sections = [
        "Program", "TAC before (7 instructions)", "  _t1 = 2 * 3",
        "TAC after (1 instructions)", "  print 10", "Optimization statistics:",
        "Program output:", "10", "Equivalence check: PASSED",
    ]
    positions = [lines.index(section) for section in sections]
    assert positions == sorted(positions)
    assert any(line.split() == ["dead_code", "6"] for line in lines)


def test_default_report_shows_counts_without_listings_or_stats(examples_dir, capsys):
    assert main([str(examples_dir / "loop.ml")]) == 0
    assert capsys.readouterr().out.splitlines() == [
        "TAC before (12 instructions)", "TAC after (12 instructions)",
        "Program output:", "10", "Equivalence check: PASSED",
    ]


def test_semantic_errors_have_no_tac(examples_dir, capsys):
    assert main([str(examples_dir / "errors.ml"), "--tac", "--stats"]) == 1
    output = capsys.readouterr().out
    assert "TAC " not in output
    assert [line.split()[5].rstrip(":") for line in output.splitlines()] == ["L1", "L3", "L4"]


def test_syntax_error_has_no_tac(tmp_path, capsys):
    path = tmp_path / "syntax.ml"
    path.write_text("print(1;", encoding="utf-8")
    assert main([str(path), "--ast", "--tac"]) == 1
    output = capsys.readouterr().out
    assert output.startswith("line 1, col 8: error E-SYNTAX:")
    assert len(output.splitlines()) == 1


def test_missing_file_returns_two(tmp_path, capsys):
    assert main([str(tmp_path / "missing.ml")]) == 2
    captured = capsys.readouterr()
    assert captured.out == ""
    assert "cannot read" in captured.err
    assert "missing.ml" in captured.err


@pytest.mark.parametrize("args", [[], ["example.ml", "--bogus"]])
def test_bad_usage_returns_two(args, capsys):
    assert main(args) == 2
    assert capsys.readouterr().err.startswith("usage: minilang")


def test_cli_no_opt_keeps_listings_and_disables_statistics(examples_dir, capsys):
    assert main([str(examples_dir / "running.ml"), "--no-opt", "--tac", "--stats"]) == 0
    output = capsys.readouterr().out
    assert "TAC before (7 instructions)" in output
    assert "TAC after (7 instructions)" in output
    assert output.count("  _t1 = 2 * 3") == 2
    assert "Optimization disabled." in output
    assert output.endswith("Program output:\n10\nEquivalence check: PASSED\n")


def test_runtime_error_is_reported_without_crashing(tmp_path, capsys):
    path = tmp_path / "zero.ml"
    path.write_text("print(1 / 0);", encoding="utf-8")
    assert main([str(path)]) == 1
    captured = capsys.readouterr()
    assert captured.err == ""
    assert "Runtime error: Zero divisor for /" in captured.out
    assert captured.out.endswith("Equivalence check: PASSED\n")


def test_cli_fails_when_optimization_changes_output(monkeypatch, examples_dir, capsys):
    def change_output(instrs):
        return OptResult([Print(Const(99))], {}, len(instrs), 1)

    monkeypatch.setattr(pipeline, "optimize", change_output)
    assert main([str(examples_dir / "running.ml")]) == 1
    assert capsys.readouterr().out.endswith("Program output:\n99\nEquivalence check: FAILED\n")


def test_module_entry_point(examples_dir):
    result = subprocess.run(
        [sys.executable, "-m", "minilang.cli", str(examples_dir / "branch.ml")],
        capture_output=True, text=True, check=False,
    )
    assert result.returncode == 0
    assert result.stderr == ""
    assert result.stdout.endswith("Program output:\n14\nEquivalence check: PASSED\n")
