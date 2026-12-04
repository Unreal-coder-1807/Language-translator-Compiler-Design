# MiniLang shared contract

Both developers import the public types below from the `minilang` package under `src/`. Python 3.10 or newer is required. The [guide](docs/GUIDE.md) defines scope, grammar and precedence. This contract defines the exact Python and text interfaces.

## Tokens and diagnostics

`tokens.Token(kind: str, lexeme: str, line: int, col: int)` is a frozen dataclass. Source lines and columns start at 1. An identifier starts with a letter, followed by letters, digits or underscores. A `//` comment continues to the end of its line.

Each constant in `tokens.py` has its own uppercase name as its string value.

```text
int INT      bool BOOL      if IF       else ELSE     while WHILE
print PRINT  true TRUE      false FALSE
identifier IDENT            integer literal INT_LITERAL
+ PLUS       - MINUS        * STAR      / SLASH       % PERCENT
< LT         <= LE          > GT        >= GE         == EQ        != NE
&& AND       || OR          ! NOT       = ASSIGN
( LPAREN     ) RPAREN       { LBRACE    } RBRACE      ; SEMI
end of input EOF
```

`diagnostics.Diagnostic(code: str, severity: str, message: str, line: int, col: int)` is frozen. Severity is `"error"` or `"warning"`. Its `format()` method produces `line N, col M: SEVERITY CODE: MESSAGE`, for example:

```text
line 3, col 5: warning L6: variable 'unused' is declared but never used
```

| Code | Severity | Trigger |
| --- | --- | --- |
| E-LEX | error | Invalid token |
| E-SYNTAX | error | Input violates the grammar |
| L1 | error | Use or assignment of an undeclared variable |
| L2 | error | Redeclaration in the same scope or shadowing a name in any enclosing scope |
| L3 | error | Operand, initializer or assignment type mismatch |
| L4 | error | Condition of an `if` or `while` has a type other than `bool` |
| L5 | error | Read before assignment |
| L6 | warning | Declared variable is never read |
| L7 | warning | Unreachable code, including the body of `if (false)` or `while (false)` |

The lexer and parser raise `MiniLangSyntaxError(Exception)` from `diagnostics`. Its `diagnostic: Diagnostic` carries E-LEX or E-SYNTAX. Semantic analysis returns L1 through L7 sorted by line, then column. Errors block optimization. Programs with only warnings can proceed.

## Syntax tree and type rules

All classes below are dataclasses in `ast_nodes.py`. `Node` provides keyword-only `line: int = 0` and `col: int = 0`. `Expr(Node)` adds keyword-only `type: Optional[str] = None`, filled by semantic analysis with `"int"` or `"bool"`. `Stmt(Node)` adds no fields. The constructor fields below are positional or keyword arguments in the listed order.

```text
Expr subclasses
    IntLit(value: int)
    BoolLit(value: bool)
    VarRef(name: str)
    Unary(op: str, operand: Expr)
    Binary(op: str, left: Expr, right: Expr)

Stmt subclasses
    VarDecl(type_name: str, name: str, init: Optional[Expr])
    Assign(name: str, value: Expr)
    If(cond: Expr, then_block: Block, else_block: Optional[Block])
    While(cond: Expr, body: Block)
    Print(value: Expr)
    Block(statements: list[Stmt])

Program(Node)
    Program(statements: list[Stmt])
```

Operators use their source spelling throughout the AST, TAC and evaluator.

```text
Operator                       Operand types          Result
unary -                        int                    int
+  -  *  /  %                  int, int               int
<  <=  >  >=                   int, int               bool
==  !=                         two of the same type   bool
&&  ||                         bool, bool             bool
!                              bool                   bool
```

Initializers and assignments must match the declared type. Conditions must be Boolean. `print` accepts either type.

## Three-address code

In `tac.py`, operands are frozen dataclasses `Const(value: int | bool)` and `Name(id: str)`. `Operand = Const | Name`. `Instr` is the union of the seven frozen instruction dataclasses below.

```text
Constructor                                         Text
Assign(dest: str, src: Operand)                     dest = src
BinOp(dest: str, op: str, left: Operand,            dest = left + right
      right: Operand)
UnOp(dest: str, op: str, operand: Operand)          dest = -operand
Print(value: Operand)                               print value
Label(name: str)                                    L1:
Jump(target: str)                                   goto L1
IfFalse(cond: Operand, target: str)                 ifFalse cond goto L1
```

`format_instr(i: Instr) -> str` renders one line. Labels start at column zero. Every other instruction starts with two spaces. Integers use decimal text and Booleans use `true` and `false`. `format_tac(instrs: list[Instr]) -> str` joins the lines with a newline between instructions. `parse_tac` reads this format.

### Lowering

Use plain variables and literals directly as operands. Give every other expression result a fresh temporary named `_t1`, `_t2`, and so on. The leading underscore keeps temporaries distinct from user identifiers. A declaration without an initializer emits no instruction. Generate fresh labels `L1`, `L2`, and so on.

For `while (c) { B }`, put the condition inside the loop so it is evaluated on each iteration. Here and below, angle brackets stand for generated instructions or operands.

```text
L1:
  <evaluate c>
  ifFalse <condition operand> goto L2
  <B>
  goto L1
L2:
```

For `if (c) { T } else { E }`:

```text
  <evaluate c>
  ifFalse <condition operand> goto L1
  <T>
  goto L2
L1:
  <E>
L2:
```

For an `if` without `else`, end at `L1:` immediately after the then block. Omit the unconditional jump, else block and second label.

### Evaluation and optimization

`ops.eval_binop(op: str, a, b)` and `ops.eval_unop(op: str, a)` implement all arithmetic, comparisons and logical operators. Both the interpreter and constant folding call these helpers. Integers are unbounded. Integer division truncates toward zero. The remainder satisfies `a == (a / b) * b + a % b` under MiniLang division. Division or modulo by zero raises `ops.MiniLangRuntimeError(Exception)`. Evaluate both operands before applying `&&` or `||`. Comparison and equality produce Boolean values.

Repeat constant folding, constant propagation, algebraic simplification and dead code elimination until stable. Propagation clears known values at every label and jump. Dead-variable removal may delete an assignment only if its destination is never read anywhere. Preserve division and modulo by zero through every pass, even when the result is unused. Optimization must preserve observable output and runtime errors.

`OptResult(instrs: list[Instr], stats: dict[str, int], before: int, after: int)` is a dataclass in `tac.py`. It carries optimized instructions, counts of instructions changed or removed per pass, and total instruction counts before and after.

## Phase entry points

Session 0 reserves each function below with `NotImplementedError("owned by Part A")` or `NotImplementedError("owned by Part B")`. `lint.py` contains only its module docstring.

| Owner | Function in `minilang` | Responsibility |
| --- | --- | --- |
| A | `lexer.tokenize(source: str) -> list[Token]` | Tokenize the source |
| A | `parser.parse(source: str) -> Program` | Call tokenize and build the AST, raising MiniLangSyntaxError for lexical or syntax errors |
| A | `ast_printer.format_ast(program: Program) -> str` | Render the syntax tree |
| A | `semantic.analyze(program: Program) -> list[Diagnostic]` | Fill expression types and report sorted L1–L7 diagnostics |
| A | `lint` | Internal lint helpers |
| B | `tacgen.generate(program: Program) -> list[Instr]` | Lower the checked tree |
| B | `tac_parser.parse_tac(text: str) -> list[Instr]` | Read textual TAC |
| B | `optimizer.optimize(instrs: list[Instr]) -> OptResult` | Run the optimization passes |
| B | `interpreter.run(instrs: list[Instr], max_steps: int = 1_000_000) -> list[str]` | Return printed lines and raise MiniLangRuntimeError for runtime errors or the step limit |
| B | `pipeline.compile_source(source: str)` | Coordinate compiler stages |
| B | `cli.main(argv=None) -> int` | Serve the installed `minilang` command |

## Shared examples and tests

| File in `examples/` | Printed lines | Expected diagnostics |
| --- | --- | --- |
| `running.ml` | `10` | L6 on line 3 |
| `loop.ml` | `10` | None |
| `branch.ml` | `14` | None |
| `unreachable.ml` | `3` | L7 on line 2 |
| `errors.ml` | No expected output file | L1 on line 1, L3 on line 2, L4 on line 3 |

Each runnable example has a matching `.expected` file with one line per print. Tests can use the `examples_dir` fixture or import `read_example(name)` from `tests.conftest`. Install the dev extra with `pip install -e ".[dev]"` and run `pytest -q` to check the contract. The [workflow](docs/WORKFLOW.md) defines ownership and the contract-change process.
