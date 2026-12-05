"""Streamlit layout for the MiniLang analyzer and optimizer."""

from html import escape
from importlib.metadata import distribution
from pathlib import Path

import streamlit as st

from minilang.web.analysis import PASS_HELP, RULE_HELP, analyze, tac_diff


TITLE = "MiniLang Analyzer and Optimizer"
EXAMPLE_DESCRIPTIONS = {
    "running": "Constant folding and unused variable",
    "loop": "Add the numbers from zero through four in a loop",
    "branch": "Choose between two print statements",
    "unreachable": "Find a block that never runs",
    "errors": "Find an unknown name, a type mismatch, and an invalid condition",
}

STYLES = """
<style>
    .stMainBlockContainer {max-width: 76rem; padding-top: 2.75rem;}
    [data-testid="stTextArea"] textarea, .tac-listing {
        font-family: "Cascadia Code", "Consolas", monospace;
    }
    .finding {
        border: 1px solid #dde3eb; border-left: 4px solid #b45309;
        background: #fffaf0; color: #243246; border-radius: .6rem;
        padding: .85rem 1rem;
    }
    .finding.error {border-left-color: #b42318; background: #fff6f5;}
    .finding p {margin: .3rem 0 0;}
    .finding .location {color: #536175; font-size: .85rem;}
    .rule-code {
        display: inline-block; margin-left: .55rem; border-radius: .3rem;
        padding: .08rem .35rem; background: #e7ebf0; color: #384456;
        font: .8rem monospace; vertical-align: middle;
    }
    .tac-listing {
        border: 1px solid #dde3eb; border-radius: .6rem; padding: .85rem 1rem;
        background: #f6f8fb; color: #243246; overflow: auto;
        max-height: 22rem; line-height: 1.55;
    }
    .tac-listing del {color: #8c4040;}
    .tac-listing .changed {background: #e4edf9; color: #193b6a;}
</style>
"""


def _examples() -> dict[str, str]:
    checkout = Path(__file__).resolve().parents[3]
    if (checkout / "pyproject.toml").is_file():
        paths = (checkout / "examples").glob("*.ml")
    else:
        paths = (
            file.locate()
            for file in distribution("minilang").files or ()
            if file.parts[-4:-1] == ("share", "minilang", "examples") and file.suffix == ".ml"
        )
    examples = {}
    for path in paths:
        try:
            examples[path.stem] = path.read_text(encoding="utf-8")
        except (OSError, UnicodeError):
            continue
    return examples


def _load_example(examples: dict[str, str]) -> None:
    st.session_state.source = examples[st.session_state.example]
    st.session_state.pop("analysis_result", None)


def _show_findings(diagnostics: list[dict]) -> None:
    st.header("What we found")
    if not diagnostics:
        st.success("No problems found")
    for diagnostic in diagnostics:
        code = diagnostic["code"]
        help_text = RULE_HELP[code]
        severity = "error" if diagnostic["severity"] == "error" else "warning"
        location = "Source"
        if diagnostic["line"]:
            location = f"Line {diagnostic['line']}, column {diagnostic['col']}"
        st.html(f"""
            <div class="finding {severity}">
                <div class="location">{severity.capitalize()} · {location}</div>
                <strong>{escape(help_text['title'])}</strong><span class="rule-code">{escape(code)}</span>
                <p>{escape(diagnostic['message'])}</p>
                <p><strong>Why it matters</strong> · {escape(help_text['why'])}</p>
                <p><strong>How to fix</strong> · {escape(help_text['fix'])}</p>
            </div>
        """)


def _show_tac(lines: list[tuple[str, str]]) -> None:
    if not lines:
        st.caption("No instructions")
        return
    rendered = []
    for tag, line in lines:
        line = escape(line)
        if tag == "removed":
            line = f"<del>{line}</del>"
        elif tag == "changed":
            line = f'<span class="changed">{line}</span>'
        rendered.append(line)
    st.html('<pre class="tac-listing">' + "\n".join(rendered) + "</pre>")


def _show_output(result: dict) -> None:
    before, after = result["output_before"], result["output_after"]
    if before != after:
        for column, label, output in zip(st.columns(2), ("Before", "After"), (before, after)):
            with column:
                st.markdown(f"**{label}**")
                st.code("\n".join(output) if output else "No output", language=None)
    elif after:
        st.code("\n".join(after), language=None)
    else:
        st.caption("No output")


def _show_changes(result: dict, optimize: bool) -> None:
    st.header("What changed")
    if not result["ok"]:
        st.info("Fix the errors above to see the optimized code")
        return

    before, after = result["count_before"], result["count_after"]
    warnings = sum(item["severity"] == "warning" for item in result["diagnostics"])
    behaviour = "PASSED" if result["equivalent"] else "FAILED"
    columns = st.columns(4)
    columns[0].metric("Instructions before", before, border=True)
    columns[1].metric("Instructions after", after if optimize else None,
                      delta=after - before if optimize else None, delta_color="inverse", border=True)
    columns[2].metric("Warnings", warnings, border=True)
    columns[3].metric("Behaviour check", behaviour if optimize else None, border=True,
                      help="We run the code before and after optimizing and compare the output")

    if result["runtime_error"] is not None:
        st.warning(f"Runtime error: {result['runtime_error']}")

    original, optimized = tac_diff(result["tac_before"], result["tac_after"])
    if optimize:
        left, right = st.columns(2)
        with left:
            st.subheader("Before")
            _show_tac(original)
        with right:
            st.subheader("After")
            _show_tac(optimized)
    else:
        st.subheader("Before")
        _show_tac(original)

    labels = ["Program output", "Optimization passes"]
    if result["source_tree"] is not None:
        labels.append("Source tree")
    tabs = st.tabs(labels)
    with tabs[0]:
        _show_output(result)
    with tabs[1]:
        if optimize:
            st.table([
                {"Pass": name, "What it does": PASS_HELP[name], "Changes": changes}
                for name, changes in result["stats"].items()
            ])
        else:
            st.caption("Optimization is off")
    if len(tabs) == 3:
        with tabs[2]:
            st.code(result["source_tree"], language=None)


def main() -> None:
    st.set_page_config(page_title=TITLE, layout="wide")
    st.html(STYLES)
    st.title(TITLE)
    st.write("Write a small program. We check it for mistakes, then shrink it safely "
             "and prove the result behaves the same.")

    st.header("Write or pick a program")
    examples = _examples()
    choices = [name for name in EXAMPLE_DESCRIPTIONS if name in examples]
    if "source" not in st.session_state:
        st.session_state.source = examples.get("running", "")
    if choices:
        st.selectbox(
            "Examples", choices, key="example",
            format_func=lambda name: f"{name} — {EXAMPLE_DESCRIPTIONS[name]}",
            on_change=_load_example, args=(examples,),
        )
    source = st.text_area("MiniLang source", key="source", height=300)
    button_column, toggle_column = st.columns([1, 5])
    optimize = toggle_column.toggle("Optimize", value=True,
                                    help="Turn off to see the unoptimized code only")
    if button_column.button("Analyze", type="primary"):
        st.session_state.analysis_result = (source, optimize, analyze(source, optimize))

    snapshot = st.session_state.get("analysis_result")
    if snapshot is not None and snapshot[:2] == (source, optimize):
        result = snapshot[2]
        _show_findings(result["diagnostics"])
        _show_changes(result, optimize)

    with st.expander("How does this work?"):
        st.markdown(
            "- **Lexer and parser** identify tokens and arrange them in a syntax tree.\n"
            "- **Semantic checks and lint** check names and types and flag suspicious code.\n"
            "- **Three-address code and optimizer** turn the tree into simple instructions and simplify them.\n"
            "- **Interpreter check** runs the original and optimized instructions and compares the results."
        )


if __name__ == "__main__":
    main()
