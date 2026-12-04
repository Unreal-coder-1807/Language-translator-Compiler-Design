"""Lower a MiniLang syntax tree to three-address code."""

from itertools import count

from . import ast_nodes as ast
from .tac import Assign, BinOp, Const, IfFalse, Instr, Jump, Label, Name, Operand, Print, UnOp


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
        for statement in statements:
            match statement:
                case ast.VarDecl():
                    self._lower_var_decl(statement)
                case ast.Assign():
                    self._lower_assign(statement)
                case ast.Print():
                    self._lower_print(statement)
                case ast.If():
                    self._lower_if(statement)
                case ast.While():
                    self._lower_while(statement)
                case ast.Block():
                    self._lower_block(statement)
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

    def _lower_if(self, statement: ast.If) -> None:
        condition = self._lower_expr(statement.cond)
        else_block = statement.else_block
        false_label = self._new_label()
        end_label = self._new_label() if else_block is not None else false_label

        self.instructions.append(IfFalse(condition, false_label))
        self._lower_block(statement.then_block)
        if else_block is not None:
            self.instructions.append(Jump(end_label))
            self.instructions.append(Label(false_label))
            self._lower_block(else_block)
        self.instructions.append(Label(end_label))

    def _lower_while(self, statement: ast.While) -> None:
        start_label = self._new_label()
        end_label = self._new_label()

        self.instructions.append(Label(start_label))
        condition = self._lower_expr(statement.cond)
        self.instructions.append(IfFalse(condition, end_label))
        self._lower_block(statement.body)
        self.instructions.append(Jump(start_label))
        self.instructions.append(Label(end_label))

    def _lower_block(self, block: ast.Block) -> None:
        self._lower_statements(block.statements)

    def _lower_expr(self, expr: ast.Expr) -> Operand:
        match expr:
            case ast.IntLit():
                return self._lower_int_lit(expr)
            case ast.BoolLit():
                return self._lower_bool_lit(expr)
            case ast.VarRef():
                return self._lower_var_ref(expr)
            case ast.Unary():
                return self._lower_unary(expr)
            case ast.Binary():
                return self._lower_binary(expr)
        raise TypeError(f"Unknown MiniLang expression: {expr!r}")

    def _lower_int_lit(self, expr: ast.IntLit) -> Const:
        return Const(expr.value)

    def _lower_bool_lit(self, expr: ast.BoolLit) -> Const:
        return Const(expr.value)

    def _lower_var_ref(self, expr: ast.VarRef) -> Name:
        return Name(expr.name)

    def _lower_unary(self, expr: ast.Unary) -> Name:
        operand = self._lower_expr(expr.operand)
        dest = self._new_temp()
        self.instructions.append(UnOp(dest, expr.op, operand))
        return Name(dest)

    def _lower_binary(self, expr: ast.Binary) -> Name:
        left = self._lower_expr(expr.left)
        right = self._lower_expr(expr.right)
        dest = self._new_temp()
        self.instructions.append(BinOp(dest, expr.op, left, right))
        return Name(dest)
