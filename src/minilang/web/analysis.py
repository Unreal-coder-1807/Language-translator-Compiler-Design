"""Adapt the compiler pipeline for display without a Streamlit dependency."""

from difflib import SequenceMatcher

from minilang import pipeline
from minilang.diagnostics import Diagnostic
from minilang.parser import parse
from minilang.tac import format_tac

try:
    from minilang.ast_printer import format_ast
except ImportError:
    format_ast = None


RULE_HELP = {
    "L1": {
        "title": "Unknown variable",
        "why": "MiniLang needs a visible declaration to know what the name refers to.",
        "fix": "Check the spelling or declare the variable before using it in this block.",
    },
    "L2": {
        "title": "Variable declared twice",
        "why": "A name can have only one declaration across the currently open blocks.",
        "fix": "Choose a new name or assign to the existing variable without declaring it again.",
    },
    "L3": {
        "title": "Value has the wrong type",
        "why": "Assignments and operators require values of specific types.",
        "fix": "Use the int or bool values that the assignment or operator requires.",
    },
    "L4": {
        "title": "Condition needs a true or false value",
        "why": "An if or while condition must tell MiniLang whether to enter the block.",
        "fix": "Use a bool value or a comparison such as x > 0.",
    },
    "L5": {
        "title": "Variable read before assignment",
        "why": "Reading the variable requires a value to have been stored first.",
        "fix": "Give the variable an initial value or assign it before reading it.",
    },
    "L6": {
        "title": "Unused variable",
        "why": "The program never reads the value stored in this variable.",
        "fix": "Remove the declaration and any writes you do not need, or use the value.",
    },
    "L7": {
        "title": "Unreachable code",
        "why": "A condition with a fixed result prevents these statements from running.",
        "fix": "Check the condition or remove the statements if they are unnecessary.",
    },
    "E-LEX": {
        "title": "Unrecognized character",
        "why": "The lexer cannot turn this character into a MiniLang token.",
        "fix": "Replace it with the intended MiniLang operator or remove it.",
    },
    "E-SYNTAX": {
        "title": "Invalid program syntax",
        "why": "The parser needs the expected punctuation and expressions to read the program.",
        "fix": "Check the message and nearby statements for a missing expression, delimiter, or semicolon.",
    },
    "E-LIMIT": {
        "title": "Source exceeds a compiler limit",
        "why": "The compiler could not process part of this program within its limits.",
        "fix": "Try a smaller program or smaller integer values.",
    },
}

PASS_HELP = {
    "folding": "Computes expressions whose inputs are already known.",
    "propagation": "Replaces reads with known constant values within straight-line code.",
    "simplification": "Rewrites operations such as multiplying by one into simpler instructions.",
    "branches": "Simplifies jumps when a branch condition is known or the target is the next instruction.",
    "dead_code": "Removes unreachable instructions, unused labels, and unused writes that are safe to skip.",
}


def analyze(source: str, optimize: bool) -> dict:
    """Compile source and return the data needed by the web interface."""
    source_tree = None
    try:
        result = pipeline.compile_source(source, optimize_code=optimize)
        tac_before = format_tac(result.tac_before)
        tac_after = format_tac(result.tac_after)
        if result.ok and format_ast is not None:
            source_tree = format_ast(parse(source))
    except (ValueError, RecursionError):
        # Some compiler limits, such as formatting very large integers, have no source position.
        result = pipeline.CompileResult(diagnostics=[
            Diagnostic("E-LIMIT", "error", "The source exceeds a compiler limit.", 0, 0)
        ])
        tac_before = tac_after = ""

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
        "tac_before": tac_before,
        "tac_after": tac_after,
        "count_before": len(result.tac_before),
        "count_after": len(result.tac_after),
        "stats": result.stats,
        "output_before": result.output_before,
        "output_after": result.output_after,
        "equivalent": result.equivalent,
        "runtime_error": result.runtime_error,
        "ok": result.ok,
        "source_tree": source_tree,
    }


def _instruction_key(line: str) -> tuple[str, str]:
    """Identify instructions that could be rewrites of one another."""
    opcode, _, operands = line.strip().partition(" ")
    if operands.startswith("= "):
        return "write", opcode
    if opcode in ("goto", "ifFalse"):
        return "jump", operands.rsplit(" ", 1)[-1]
    return opcode, ""


def tac_diff(before: str, after: str) -> tuple[list[tuple[str, str]], list[tuple[str, str]]]:
    """Return the two listings as (tag, line) pairs tagged kept, removed, or changed."""
    old_lines, new_lines = before.splitlines(), after.splitlines()
    old_tags, new_tags = ["removed"] * len(old_lines), ["changed"] * len(new_lines)
    exact = SequenceMatcher(None, old_lines, new_lines, autojunk=False)
    for tag, old_start, old_end, new_start, new_end in exact.get_opcodes():
        if tag == "equal":
            kept = ["kept"] * (old_end - old_start)
            old_tags[old_start:old_end] = kept
            new_tags[new_start:new_end] = kept
        elif tag == "replace":
            # Match rewrites within each changed block by destination or operation.
            old_keys = [_instruction_key(line) for line in old_lines[old_start:old_end]]
            new_keys = [_instruction_key(line) for line in new_lines[new_start:new_end]]
            similar = SequenceMatcher(None, old_keys, new_keys, autojunk=False)
            for old_offset, _, size in similar.get_matching_blocks():
                start = old_start + old_offset
                old_tags[start:start + size] = ["changed"] * size

    return list(zip(old_tags, old_lines)), list(zip(new_tags, new_lines))
