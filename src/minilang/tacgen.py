from .ast_nodes import Program
from .tac import Instr


def generate(program: Program) -> list[Instr]:
    raise NotImplementedError("owned by Part B")
