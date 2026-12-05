"""Tkinter desktop interface for the MiniLang compiler."""

from pathlib import Path

from . import pipeline
from .tac import format_tac


def analyze(source: str, optimize: bool) -> dict:
    """Compile source and return the data needed by the desktop interface."""
    result = pipeline.compile_source(source, optimize_code=optimize)
    return {
        "diagnostics": [
            {
                "line": diagnostic.line,
                "col": diagnostic.col,
                "severity": diagnostic.severity,
                "code": diagnostic.code,
                "message": diagnostic.message,
            }
            for diagnostic in result.diagnostics
        ],
        "tac_before": format_tac(result.tac_before),
        "tac_after": format_tac(result.tac_after),
        "count_before": len(result.tac_before),
        "count_after": len(result.tac_after),
        "stats": result.stats,
        "output_before": result.output_before,
        "output_after": result.output_after,
        "equivalent": result.equivalent,
        "runtime_error": result.runtime_error,
        "ok": result.ok,
    }


def _find_examples() -> Path | None:
    # An editable install can locate the checkout even when launched elsewhere.
    checkout = Path(__file__).resolve().parents[2]
    working_dir = Path.cwd()
    for directory in (checkout, working_dir, *working_dir.parents):
        examples = directory / "examples"
        if examples.is_dir():
            return examples
    return None


class App:
    """Build the desktop interface around a Tk root."""

    def __init__(self, root):
        import tkinter as tk
        from tkinter import font, messagebox, ttk

        self.root = root
        self.messagebox = messagebox
        root.title("MiniLang Analyzer and Optimizer")
        root.geometry("1100x700")
        root.minsize(800, 450)
        root.resizable(True, True)

        toolbar = ttk.Frame(root, padding=(10, 8))
        toolbar.pack(fill="x")
        self.run_button = ttk.Button(toolbar, text="Run", command=self.run)
        self.run_button.pack(side="left")
        self.optimize = tk.BooleanVar(master=root, value=True)
        ttk.Checkbutton(toolbar, text="Optimize", variable=self.optimize).pack(
            side="left", padx=10
        )
        ttk.Button(toolbar, text="Clear", command=self.clear).pack(side="left")
        root.bind("<Control-Return>", self._run_shortcut)

        status = ttk.Frame(root, padding=(10, 6))
        status.pack(side="bottom", fill="x")
        ttk.Label(status, text="Equivalence").pack(side="left")
        self.badge = tk.Label(status, padx=8, pady=2)
        self.badge.pack(side="left", padx=8)
        self.totals = ttk.Label(status)
        self.totals.pack(side="right")

        panes = ttk.Panedwindow(root, orient="horizontal")
        panes.pack(fill="both", expand=True, padx=10)
        source = ttk.Frame(panes, padding=(0, 0, 8, 0))
        panes.add(source, weight=2)
        source.columnconfigure(1, weight=1)
        source.rowconfigure(1, weight=1)
        ttk.Label(source, text="Examples").grid(row=0, column=0, sticky="w", pady=(0, 6))
        self.example_choice = ttk.Combobox(source, state="readonly")
        self.example_choice.grid(row=0, column=1, sticky="ew", pady=(0, 6))
        self.example_choice.bind("<<ComboboxSelected>>", self._load_selected_example)

        editor_frame = ttk.Frame(source)
        editor_frame.grid(row=1, column=0, columnspan=2, sticky="nsew")
        editor_frame.columnconfigure(1, weight=1)
        editor_frame.rowconfigure(0, weight=1)
        self.editor_font = font.nametofont("TkFixedFont", root=root)
        self.gutter = tk.Canvas(
            editor_frame, width=36, background="#eef1f5", highlightthickness=0
        )
        self.gutter.grid(row=0, column=0, sticky="ns")
        self.editor = tk.Text(
            editor_frame, font=self.editor_font, wrap="none", undo=True, width=37
        )
        self.editor.grid(row=0, column=1, sticky="nsew")
        self.editor.tag_configure("diagnostic_line", background="#fde68a")
        self.editor_scroll = ttk.Scrollbar(editor_frame, command=self.editor.yview)
        self.editor_scroll.grid(row=0, column=2, sticky="ns")
        horizontal = ttk.Scrollbar(editor_frame, orient="horizontal", command=self.editor.xview)
        horizontal.grid(row=1, column=1, sticky="ew")
        self.editor.configure(yscrollcommand=self._scroll_editor, xscrollcommand=horizontal.set)
        self.editor.bind("<Configure>", self._draw_line_numbers)
        self.editor.bind("<<Modified>>", self._editor_modified)
        self.editor.bind("<Control-Return>", self._run_shortcut)

        self.notebook = ttk.Notebook(panes)
        panes.add(self.notebook, weight=3)
        diagnostics_tab = ttk.Frame(self.notebook, padding=6)
        self.notebook.add(diagnostics_tab, text="Diagnostics")
        self.diagnostics = self._tree(
            ttk, diagnostics_tab, ("Line", "Col", "Severity", "Code", "Message"),
            (45, 45, 72, 78, 280),
        )
        self.diagnostics.tag_configure("error", foreground="#b91c1c")
        self.diagnostics.tag_configure("warning", foreground="#945500")
        self.diagnostics.bind("<Double-1>", self._jump_to_diagnostic)

        tac_tab = ttk.Frame(self.notebook, padding=6)
        self.notebook.add(tac_tab, text="TAC")
        self.before_heading, self.tac_before = self._tac_pane(tk, ttk, tac_tab, 0)
        self.after_heading, self.tac_after = self._tac_pane(tk, ttk, tac_tab, 1)

        stats_tab = ttk.Frame(self.notebook, padding=6)
        self.notebook.add(stats_tab, text="Statistics")
        self.statistics = self._tree(ttk, stats_tab, ("Pass", "Changes"), (170, 85))

        output_tab = ttk.Frame(self.notebook, padding=6)
        self.notebook.add(output_tab, text="Output")
        self.output = self._result_text(tk, ttk, output_tab, wrap="word")

        self.examples = {}
        examples_dir = _find_examples()
        if examples_dir is not None:
            self.examples = {path.name: path for path in sorted(examples_dir.glob("*.ml"))}
        self.example_choice.configure(values=tuple(self.examples))
        self._reset_results()
        self.editor.focus_set()
        if examples_dir is None:
            messagebox.showerror(
                "Examples unavailable", "The examples folder could not be found.", parent=root
            )

    def _tree(self, ttk, parent, columns, widths):
        tree = ttk.Treeview(parent, columns=columns, show="headings", selectmode="browse")
        scroll = ttk.Scrollbar(parent, command=tree.yview)
        tree.configure(yscrollcommand=scroll.set)
        scroll.pack(side="right", fill="y")
        tree.pack(fill="both", expand=True)
        for column, width in zip(columns, widths):
            tree.heading(column, text=column)
            tree.column(column, width=width, stretch=column in ("Message", "Pass"))
        return tree

    def _tac_pane(self, tk, ttk, parent, column):
        parent.columnconfigure(column, weight=1, uniform="tac")
        parent.rowconfigure(0, weight=1)
        frame = ttk.LabelFrame(parent, padding=4)
        frame.grid(row=0, column=column, sticky="nsew", padx=3)
        return frame, self._result_text(tk, ttk, frame, wrap="none")

    def _result_text(self, tk, ttk, parent, wrap):
        parent.columnconfigure(0, weight=1)
        parent.rowconfigure(0, weight=1)
        widget = tk.Text(
            parent, font=self.editor_font, wrap=wrap, state="disabled", width=24, height=12
        )
        widget.grid(row=0, column=0, sticky="nsew")
        scroll = ttk.Scrollbar(parent, command=widget.yview)
        scroll.grid(row=0, column=1, sticky="ns")
        widget.configure(yscrollcommand=scroll.set)
        if wrap == "none":
            horizontal = ttk.Scrollbar(parent, orient="horizontal", command=widget.xview)
            horizontal.grid(row=1, column=0, sticky="ew")
            widget.configure(xscrollcommand=horizontal.set)
        return widget

    @staticmethod
    def _set_text(widget, value):
        widget.configure(state="normal")
        widget.delete("1.0", "end")
        widget.insert("1.0", value)
        widget.configure(state="disabled")

    def _scroll_editor(self, first, last):
        self.editor_scroll.set(first, last)
        self._draw_line_numbers()

    def _editor_modified(self, _event):
        if self.editor.edit_modified():
            self.editor.edit_modified(False)
            self.editor.tag_remove("diagnostic_line", "1.0", "end")
            self._draw_line_numbers()

    def _draw_line_numbers(self, _event=None):
        self.gutter.delete("all")
        last_line = self.editor.index("end-1c")
        width = max(36, self.editor_font.measure(last_line.split(".")[0]) + 12)
        if width != int(self.gutter.cget("width")):
            self.gutter.configure(width=width)
        index = self.editor.index("@0,0 linestart")
        while self.editor.compare(index, "<=", last_line):
            info = self.editor.dlineinfo(index)
            if info is None:
                break
            _, y, _, height, _ = info
            self.gutter.create_text(
                width - 6, y + height / 2, anchor="e", text=index.split(".")[0],
                font=self.editor_font, fill="#465266",
            )
            index = self.editor.index(f"{index} +1 line")

    def _load_selected_example(self, _event):
        self.load_example(self.example_choice.get())

    def load_example(self, name):
        """Load a named example into the editor."""
        if name not in self.examples:
            return
        try:
            source = self.examples[name].read_text(encoding="utf-8")
        except (OSError, UnicodeError) as error:
            self.messagebox.showerror("Cannot open example", str(error), parent=self.root)
            return
        self.example_choice.set(name)
        self._replace_source(source)
        self._reset_results()

    def _replace_source(self, source):
        self.editor.delete("1.0", "end")
        self.editor.insert("1.0", source)
        self.editor.edit_reset()
        self.editor.mark_set("insert", "1.0")
        self.editor.see("1.0")
        self.editor.focus_set()

    def _jump_to_diagnostic(self, event):
        row = self.diagnostics.identify_row(event.y)
        if not row or self.diagnostics.identify_region(event.x, event.y) not in ("cell", "tree"):
            return
        self.diagnostics.selection_set(row)
        line = int(self.diagnostics.item(row, "values")[0])
        start = f"{line}.0"
        end = f"{line + 1}.0"
        self.editor.tag_remove("diagnostic_line", "1.0", "end")
        self.editor.tag_remove("sel", "1.0", "end")
        self.editor.tag_add("diagnostic_line", start, end)
        self.editor.tag_add("sel", start, end)
        self.editor.mark_set("insert", start)
        self.editor.see(start)
        self.editor.focus_set()

    def _set_status(self, equivalent, errors, warnings):
        text, background, foreground = {
            None: ("—", "#e5e7eb", "#374151"),
            True: ("PASSED", "#166534", "white"),
            False: ("FAILED", "#b91c1c", "white"),
        }[equivalent]
        self.badge.configure(text=text, background=background, foreground=foreground)
        self.totals.configure(text=f"{errors} errors, {warnings} warnings")

    def _reset_results(self):
        for tree in (self.diagnostics, self.statistics):
            tree.delete(*tree.get_children())
        self.before_heading.configure(text="Before (0)")
        self.after_heading.configure(text="After (0)")
        for widget in (self.tac_before, self.tac_after, self.output):
            self._set_text(widget, "")
        self._set_status(None, 0, 0)

    def clear(self):
        self.example_choice.set("")
        self._replace_source("")
        self._reset_results()

    def _run_shortcut(self, _event):
        self.run()
        return "break"

    def run(self):
        """Analyze the editor contents and display the result."""
        result = analyze(self.editor.get("1.0", "end-1c"), self.optimize.get())
        self._reset_results()
        errors = warnings = 0
        for diagnostic in result["diagnostics"]:
            severity = diagnostic["severity"]
            errors += severity == "error"
            warnings += severity == "warning"
            self.diagnostics.insert(
                "", "end", tags=(severity,), values=(
                    diagnostic["line"], diagnostic["col"], severity,
                    diagnostic["code"], diagnostic["message"],
                ),
            )

        self.before_heading.configure(text=f"Before ({result['count_before']})")
        self.after_heading.configure(text=f"After ({result['count_after']})")
        for widget, key in ((self.tac_before, "tac_before"), (self.tac_after, "tac_after")):
            self._set_text(widget, result[key] or "No code generated.")
        for name, changes in result["stats"].items():
            self.statistics.insert("", "end", values=(name, changes))

        output = []
        if result["ok"]:
            for heading, key in (("Before", "output_before"), ("After", "output_after")):
                lines = result[key]
                if lines is None:
                    lines = ["Execution stopped."]
                output.append("\n".join([heading, *(lines or ["No output."])]))
        if result["runtime_error"] is not None:
            output.append(f"Runtime error: {result['runtime_error']}")
        self._set_text(self.output, "\n\n".join(output))
        self._set_status(bool(result["equivalent"]), errors, warnings)
        if errors:
            self.notebook.select(self.diagnostics.master)


def main():
    import tkinter as tk

    root = tk.Tk()
    App(root)
    root.mainloop()


if __name__ == "__main__":
    main()
