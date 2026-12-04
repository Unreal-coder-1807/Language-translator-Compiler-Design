from .ast_nodes import Program
from .diagnostics import Diagnostic


def analyze(program: Program) -> list[Diagnostic]:
    raise NotImplementedError("owned by Part A")
