from types import SimpleNamespace

import pytest

from minilang import gui


def test_analyze_running_example(examples_dir):
    source = (examples_dir / "running.ml").read_text(encoding="utf-8")
    result = gui.analyze(source, optimize=True)

    assert result["ok"] is True
    assert (result["count_before"], result["count_after"]) == (7, 1)
    assert len(result["tac_before"].splitlines()) == 7
    assert result["tac_after"] == "  print 10"
    assert result["output_before"] == result["output_after"] == ["10"]
    assert result["stats"]["dead_code"] > 0
    assert result["equivalent"] is True
    assert result["runtime_error"] is None
    (warning,) = result["diagnostics"]
    assert warning == {
        "line": 3,
        "col": 1,
        "severity": "warning",
        "code": "L6",
        "message": "variable 'unused' is declared but never used",
    }


def test_analyze_errors_example(examples_dir):
    source = (examples_dir / "errors.ml").read_text(encoding="utf-8")
    result = gui.analyze(source, optimize=True)

    assert result["ok"] is False
    assert [
        (item["line"], item["code"], item["severity"])
        for item in result["diagnostics"] if item["severity"] == "error"
    ] == [(1, "L1", "error"), (2, "L3", "error"), (3, "L4", "error")]
    assert result["tac_before"] == result["tac_after"] == ""
    assert result["count_before"] == result["count_after"] == 0
    assert result["equivalent"] is None


def test_analyze_syntax_error():
    result = gui.analyze("print(1;", optimize=True)

    assert result["ok"] is False
    (diagnostic,) = result["diagnostics"]
    assert (diagnostic["line"], diagnostic["col"]) == (1, 8)
    assert diagnostic["code"] == "E-SYNTAX"


def test_analyze_empty_source():
    result = gui.analyze("", optimize=True)

    assert result["ok"] is True
    assert result["diagnostics"] == []
    assert result["count_before"] == result["count_after"] == 0
    assert result["output_before"] == result["output_after"] == []
    assert result["equivalent"] is True


def test_analyze_without_optimization(examples_dir):
    source = (examples_dir / "running.ml").read_text(encoding="utf-8")
    result = gui.analyze(source, optimize=False)

    assert result["count_before"] == result["count_after"] == 7
    assert result["tac_before"] == result["tac_after"]
    assert result["stats"] == {}
    assert result["output_before"] == result["output_after"] == ["10"]


def test_analyze_runtime_error():
    result = gui.analyze("print(1 / 0);", optimize=True)

    assert result["ok"] is True
    assert result["equivalent"] is True
    assert result["runtime_error"] == "Zero divisor for /"
    assert result["output_before"] is result["output_after"] is None


@pytest.fixture
def tk_root():
    tk = pytest.importorskip("tkinter")
    try:
        root = tk.Tk()
    except tk.TclError as error:
        pytest.skip(f"Tk cannot create a root window: {error}")
    try:
        yield root
    finally:
        root.destroy()


def test_app_loads_and_runs_example(tk_root, monkeypatch, tmp_path):
    monkeypatch.chdir(tmp_path)
    app = gui.App(tk_root)
    app.example_choice.set("running.ml")
    app.example_choice.event_generate("<<ComboboxSelected>>")
    app.run_button.invoke()
    tk_root.update()

    assert app.before_heading.cget("text") == "Before (7)"
    assert app.after_heading.cget("text") == "After (1)"
    assert app.output.get("1.0", "end-1c") == "Before\n10\n\nAfter\n10"
    assert app.badge.cget("text") == "PASSED"
    assert app.totals.cget("text") == "0 errors, 1 warnings"
    assert app.gutter.itemcget(app.gutter.find_all()[0], "text") == "1"

    app.load_example("errors.ml")
    app.run()
    tk_root.update()

    assert app.tac_before.get("1.0", "end-1c") == "No code generated."
    assert app.tac_after.get("1.0", "end-1c") == "No code generated."
    assert app.badge.cget("text") == "FAILED"
    row = app.diagnostics.get_children()[0]
    x, y, _, height = app.diagnostics.bbox(row)
    app._jump_to_diagnostic(SimpleNamespace(x=x + 5, y=y + height // 2))
    assert tuple(map(str, app.editor.tag_ranges("sel"))) == ("1.0", "2.0")

    app.clear()
    assert app.editor.get("1.0", "end-1c") == ""
    assert app.diagnostics.get_children() == ()


def test_app_reports_missing_examples(tk_root, monkeypatch):
    from tkinter import messagebox

    messages = []
    monkeypatch.setattr(gui, "_find_examples", lambda: None)
    monkeypatch.setattr(messagebox, "showerror", lambda title, message, **_: messages.append(message))

    app = gui.App(tk_root)

    assert messages == ["The examples folder could not be found."]
    assert app.examples == {}
