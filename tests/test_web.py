from pathlib import Path

import pytest

from minilang import optimizer
from minilang.web import main
from minilang.web.analysis import PASS_HELP, RULE_HELP, analyze, tac_diff


def test_running_example(examples_dir):
    result = analyze((examples_dir / "running.ml").read_text(encoding="utf-8"), optimize=True)
    assert result["ok"] is True
    assert result["equivalent"] is True
    assert result["runtime_error"] is None
    assert (result["count_before"], result["count_after"]) == (7, 1)
    assert result["tac_after"].strip() == "print 10"
    assert result["output_before"] == result["output_after"] == ["10"]
    assert result["stats"]["folding"] > 0
    assert [(item["code"], item["line"]) for item in result["diagnostics"]] == [("L6", 3)]


def test_errors_example(examples_dir):
    result = analyze((examples_dir / "errors.ml").read_text(encoding="utf-8"), optimize=True)
    assert result["ok"] is False
    assert result["equivalent"] is None
    assert result["tac_before"] == result["tac_after"] == ""
    assert (result["count_before"], result["count_after"]) == (0, 0)
    assert result["output_before"] is None and result["output_after"] is None
    assert [(item["code"], item["line"]) for item in result["diagnostics"]] == [
        ("L1", 1), ("L3", 2), ("L4", 3),
    ]


def test_syntax_error():
    result = analyze("print(;", optimize=True)
    assert result["ok"] is False
    diagnostic, = result["diagnostics"]
    assert diagnostic.keys() == {"line", "col", "severity", "code", "message"}
    assert diagnostic["code"] == "E-SYNTAX"
    assert (diagnostic["line"], diagnostic["col"], diagnostic["severity"]) == (1, 7, "error")


def test_empty_source():
    result = analyze("", optimize=True)
    assert result["ok"] is True
    assert result["diagnostics"] == []
    assert (result["count_before"], result["count_after"]) == (0, 0)
    assert result["output_before"] == result["output_after"] == []
    assert result["equivalent"] is True


def test_optimize_disabled(examples_dir):
    result = analyze((examples_dir / "running.ml").read_text(encoding="utf-8"), optimize=False)
    assert (result["count_before"], result["count_after"]) == (7, 7)
    assert result["tac_before"] == result["tac_after"]
    assert result["output_before"] == result["output_after"] == ["10"]
    assert result["stats"] == {}


def test_rule_help_covers_compiler_diagnostics(examples_dir):
    sources = [path.read_text(encoding="utf-8") for path in examples_dir.glob("*.ml")]
    sources += ["int x; int x; print(x);", "@", "print(1)"]
    codes = {item["code"] for source in sources for item in analyze(source, True)["diagnostics"]}
    assert codes == {"L1", "L2", "L3", "L4", "L5", "L6", "L7", "E-LEX", "E-SYNTAX"}
    for code in codes:
        assert RULE_HELP[code].keys() == {"title", "why", "fix"}
        assert all(RULE_HELP[code].values())


def test_pass_help_covers_optimizer_passes():
    assert PASS_HELP.keys() == optimizer.optimize([]).stats.keys()
    assert all(PASS_HELP.values())


def test_tac_diff_marks_removed_and_rewritten_running_lines(examples_dir):
    result = analyze((examples_dir / "running.ml").read_text(encoding="utf-8"), optimize=True)
    before, after = tac_diff(result["tac_before"], result["tac_after"])
    assert [tag for tag, _ in before] == ["removed"] * 6 + ["changed"]
    assert before[-1] == ("changed", "  print _t3")
    assert after == [("changed", "  print 10")]


def test_tac_diff_keeps_identical_lines():
    before, after = tac_diff("  print 1\n  print 2", "  print 1")
    assert before == [("kept", "  print 1"), ("removed", "  print 2")]
    assert after == [("kept", "  print 1")]


def test_matching_runtime_error():
    result = analyze("print(1 / 0);", optimize=True)
    assert result["ok"] is True
    assert result["equivalent"] is True
    assert result["runtime_error"] == "Zero divisor for /"
    assert result["output_before"] is None and result["output_after"] is None


def test_launcher_explains_missing_streamlit(monkeypatch, capsys):
    monkeypatch.setattr("minilang.web.find_spec", lambda name: None)
    assert main([]) == 1
    assert 'pip install -e ".[ui]"' in capsys.readouterr().err


def test_streamlit_app_smoke():
    pytest.importorskip("streamlit", minversion="1.50")
    testing = pytest.importorskip("streamlit.testing.v1")
    app_file = Path(__file__).resolve().parents[1] / "src" / "minilang" / "web" / "app.py"
    app = testing.AppTest.from_file(str(app_file), default_timeout=15).run()
    assert not app.exception

    app.selectbox[0].select("errors").run()
    app.button[0].click().run()
    assert not app.exception
    assert app.info[0].value == "Fix the errors above to see the optimized code"
    assert not app.metric

    app.selectbox[0].select("running").run()
    app.button[0].click().run()
    assert not app.exception
    assert {metric.label: metric.value for metric in app.metric} == {
        "Instructions before": "7", "Instructions after": "1", "Warnings": "1",
        "Behaviour check": "PASSED",
    }
    assert app.metric[1].delta == "-6"
    assert app.tabs[0].code[0].value == "10"
    assert app.tabs[2].label == "Source tree"

    app.toggle[0].set_value(False).run()
    app.button[0].click().run()
    assert not app.exception
    assert [heading.value for heading in app.subheader] == ["Before"]
    assert app.tabs[0].code[0].value == "10"
