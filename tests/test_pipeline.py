import pytest

from minilang import pipeline
from minilang.diagnostics import Diagnostic
from minilang.tac import Const, OptResult, Print
from tests.conftest import read_example


@pytest.mark.parametrize("name", ["running", "unreachable", "loop", "branch"])
def test_compile_examples(examples_dir, name):
    result = pipeline.compile_source(read_example(name))
    expected = (examples_dir / f"{name}.expected").read_text(encoding="utf-8").splitlines()
    assert result.ok
    assert result.output_before == result.output_after == expected
    assert result.equivalent is True
    assert result.runtime_error is None
    if name == "running":
        assert len(result.tac_before) == 7
        assert result.tac_after == [Print(Const(10))]
        assert sum(result.stats.values()) > 0


@pytest.mark.parametrize(("name", "warning"), [
    ("running", Diagnostic("L6", "warning", "unused declaration", 3, 5)),
    ("unreachable", Diagnostic("L7", "warning", "unreachable code", 2, 1)),
])
def test_frontend_warnings_pass_through_without_blocking_optimization(
    monkeypatch, examples_dir, name, warning
):
    # Part A4 owns these warning rules. Supply its diagnostics at the stage boundary.
    monkeypatch.setattr(pipeline, "analyze", lambda program: [warning])
    result = pipeline.compile_source(read_example(name))
    expected = (examples_dir / f"{name}.expected").read_text(encoding="utf-8").splitlines()
    assert result.diagnostics == [warning]
    assert result.ok and result.equivalent
    assert result.output_after == expected


@pytest.mark.parametrize(("source", "codes"), [
    (read_example("errors"), ["L1", "L3", "L4"]),
    ("print(1;", ["E-SYNTAX"]),
    ("print(@);", ["E-LEX"]),
])
def test_invalid_source_stops_before_lowering(monkeypatch, source, codes):
    def unexpected_generate(program):
        pytest.fail("invalid source reached TAC generation")

    monkeypatch.setattr(pipeline, "generate", unexpected_generate)
    result = pipeline.compile_source(source)
    assert [d.code for d in result.diagnostics] == codes
    assert all(d.severity == "error" for d in result.diagnostics)
    assert not result.ok
    assert result.tac_before == result.tac_after == []
    assert result.stats == {}
    assert result.output_before is result.output_after is result.equivalent is None
    assert result.runtime_error is None


def test_no_opt_skips_optimizer_and_runs_once(monkeypatch):
    def unexpected_optimize(instrs):
        pytest.fail("--no-opt called the optimizer")

    calls = []
    run = pipeline.run

    def record_run(instrs):
        calls.append(instrs)
        return run(instrs)

    monkeypatch.setattr(pipeline, "optimize", unexpected_optimize)
    monkeypatch.setattr(pipeline, "run", record_run)
    result = pipeline.compile_source(read_example("running"), optimize_code=False)
    assert calls == [result.tac_before]
    assert result.ok and result.equivalent
    assert result.tac_before == result.tac_after
    assert result.output_before == result.output_after == ["10"]
    assert result.stats == {}


def test_preserved_runtime_error_is_captured():
    result = pipeline.compile_source("int unused = 7 / 0; print(3);")
    assert result.ok
    assert result.runtime_error == "Zero divisor for /"
    assert result.output_before is result.output_after is None
    assert result.equivalent is True


def test_different_outputs_fail_equivalence(monkeypatch):
    monkeypatch.setattr(
        pipeline, "optimize", lambda instrs: OptResult([Print(Const(2))], {}, len(instrs), 1)
    )
    result = pipeline.compile_source("print(1);")
    assert result.output_before == ["1"]
    assert result.output_after == ["2"]
    assert result.equivalent is False


def test_runtime_error_from_optimized_run_is_captured(monkeypatch):
    def faulty_optimize(instrs):
        after = pipeline.generate(pipeline.parse("print(1 / 0);"))
        return OptResult(after, {}, len(instrs), len(after))

    monkeypatch.setattr(pipeline, "optimize", faulty_optimize)
    result = pipeline.compile_source("print(1);")
    assert result.output_before == ["1"]
    assert result.output_after is None
    assert result.runtime_error == "Zero divisor for /"
    assert result.equivalent is False
