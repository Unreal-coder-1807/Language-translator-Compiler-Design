"""Lower a MiniLang syntax tree to three-address code."""

from itertools import count

from . import ast_nodes as ast
from .tac import Assign, BinOp, Const, IfFalse, Instr, Jump, Label, Name, Operand, Print, UnOp


_Pending = list[ast.Stmt | Jump | Label]


def generate(program: ast.Program) -> list[Instr]:
    """Generate TAC with fresh temporary and label numbering."""
    return _Generator().lower_program(program)


class _Generator:
    def __init__(self) -> None:
        self.instructions: list[Instr] = []
        self.temps = count(1)
        self.labels = count(1)

    def _new_temp(self) -> str:
        return f"_t{next(self.temps)}"

    def _new_label(self) -> str:
        return f"L{next(self.labels)}"

    def lower_program(self, program: ast.Program) -> list[Instr]:
        self._lower_statements(program.statements)
        return self.instructions

    def _lower_statements(self, statements: list[ast.Stmt]) -> None:
        # Keep block contents and the jumps/labels that follow them in source order.
        pending: _Pending = list(reversed(statements))
        while pending:
            statement = pending.pop()
            match statement:
                case ast.VarDecl():
                    self._lower_var_decl(statement)
                case ast.Assign():
                    self._lower_assign(statement)
                case ast.Print():
                    self._lower_print(statement)
                case ast.If():
                    self._lower_if(statement, pending)
                case ast.While():
                    self._lower_while(statement, pending)
                case ast.Block():
                    pending.extend(reversed(statement.statements))
                case Jump() | Label():
                    self.instructions.append(statement)
                case _:
                    raise TypeError(f"Unknown MiniLang statement: {statement!r}")

    def _lower_var_decl(self, statement: ast.VarDecl) -> None:
        if statement.init is not None:
            value = self._lower_expr(statement.init)
            self.instructions.append(Assign(statement.name, value))

    def _lower_assign(self, statement: ast.Assign) -> None:
        value = self._lower_expr(statement.value)
        self.instructions.append(Assign(statement.name, value))

    def _lower_print(self, statement: ast.Print) -> None:
        value = self._lower_expr(statement.value)
        self.instructions.append(Print(value))

    def _lower_if(self, statement: ast.If, pending: _Pending) -> None:
        condition = self._lower_expr(statement.cond)
        else_block = statement.else_block
        false_label = self._new_label()
        self.instructions.append(IfFalse(condition, false_label))
        if else_block is None:
            pending.extend((Label(false_label), statement.then_block))
        else:
            end_label = self._new_label()
            pending.extend(reversed((
                statement.then_block, Jump(end_label), Label(false_label), else_block, Label(end_label),
            )))

    def _lower_while(self, statement: ast.While, pending: _Pending) -> None:
        start_label = self._new_label()
        end_label = self._new_label()

        self.instructions.append(Label(start_label))
        condition = self._lower_expr(statement.cond)
        self.instructions.append(IfFalse(condition, end_label))
        pending.extend(reversed((statement.body, Jump(start_label), Label(end_label))))

    def _lower_expr(self, expr: ast.Expr) -> Operand:
        # Visit operands left to right, then emit the operator once both are ready.
        pending = [(expr, False)]
        values: list[Operand] = []
        while pending:
            node, ready = pending.pop()
            match node:
                case ast.IntLit() | ast.BoolLit():
                    values.append(Const(node.value))
                case ast.VarRef():
                    values.append(Name(node.name))
                case ast.Unary() if not ready:
                    pending.extend(((node, True), (node.operand, False)))
                case ast.Binary() if not ready:
                    pending.extend(((node, True), (node.right, False), (node.left, False)))
                case ast.Unary():
                    dest = self._new_temp()
                    self.instructions.append(UnOp(dest, node.op, values.pop()))
                    values.append(Name(dest))
                case ast.Binary():
                    right = values.pop()
                    left = values.pop()
                    dest = self._new_temp()
                    self.instructions.append(BinOp(dest, node.op, left, right))
                    values.append(Name(dest))
                case _:
                    raise TypeError(f"Unknown MiniLang expression: {node!r}")
        return values.pop()
