# MiniLang Part A

## Concepts used

- **Lexical analysis** groups source characters into tokens such as identifiers, keywords, numbers and operators. A token records where it starts, so a diagnostic can point back to the source.
- **Recursive-descent parsing** starts with the grammar rule for a program and works down to rules for statements, expressions and individual tokens.
- **Abstract syntax tree (AST)** stores the structure of the program. In `1 + 2 * 3`, a `+` node has `1` on the left and a `*` node on the right. The tree keeps the grouping, source positions and, after checking, expression types.
- **Symbol table** stores declarations by name. Each entry records the declared type, source position and whether the variable has been assigned or read.
- **Semantic analysis** checks rules that require context, such as whether a name was declared and whether the operands of an operator have the right types.
- **Lint rules** assign a code to each issue. L1 through L5 are errors that block optimization. L6 and L7 are warnings that let compilation continue.

## Algorithms and implementation

### Lexer and parser

The lexer moves a cursor from left to right. Newlines advance the line counter, and a Windows CRLF pair counts as one newline. The lexer skips whitespace and `//` comments, scans a whole word before deciding whether it is a keyword or an identifier, and groups consecutive decimal digits into an integer token. It checks two-character operators first, so `<=` becomes one token. It adds an EOF token at the final cursor position, which lets the parser point at the end of a line when a delimiter is missing.

```python
result.append(Token(kind, source[start:index], line, col))
col += index - start
```

The parser dispatches statements using their first token. For expressions, it starts at the lowest precedence and asks the next tighter level to read each operand. The levels from lowest to highest are `||`, `&&`, equality, comparisons, addition and subtraction, and multiplication, division and remainder. Unary operators bind more tightly than all binary operators. A parenthesized expression starts again at the lowest level. Each binary level builds the tree left to right, so `10 - 3 - 2` groups as `(10 - 3) - 2`.

```python
left = yield from self._expr(level + 1)
while (op := self._match(*_BINARY_LEVELS[level])) is not None:
    right = yield from self._expr(level + 1)
    left = ast.Binary(op.lexeme, left, right, line=start.line, col=start.col)
```

A nested block or parenthesized expression can suspend its current parser rule. The parser keeps that rule on a list and resumes it with the child AST node when the child finishes. This keeps deep input from exhausting Python's call stack. Unary prefixes are collected in a list and applied from right to left. The AST printer also uses a stack to list each node and its children.

### Scopes and lint rules

The checker opens a scope for the program and another for each block. It checks statements in source order and closes a scope at the end of its block. A lookup starts with the innermost scope and can reach outer declarations. Sibling blocks can reuse a name after the first block's scope closes.

```python
for scope in reversed(self._scopes):
    if (symbol := scope.get(name)) is not None:
        return symbol
```

The expression walker visits operands before their operators. The checker and the constant evaluator share this order. The checker uses the child types to fill in the parent type, and the constant evaluator uses the child values to compute the parent value.

| Rule | How Part A detects it |
| --- | --- |
| L1 — Undeclared variable | A read or assignment looks up the name. If lookup finds no visible entry, the checker reports L1 at that use. |
| L2 — Redeclaration | Before adding a name, the checker searches all visible scopes. A match produces L2, and later references still resolve to the existing declaration. |
| L3 — Type mismatch | Operators check their operand types. Arithmetic and ordering require integers, logical operators require Booleans, and equality requires matching types. An initializer or assignment is also checked against the variable's declared type. |
| L4 — Condition type | After checking an `if` or `while` condition, the checker reports L4 if the condition has a known type other than `bool`. |
| L5 — Read before assignment | A declaration starts with `assigned = False`. The checker reads the initializer or right-hand side before setting this flag. A reference that sees a clear flag produces L5. |
| L6 — Unused variable | Every reference marks its declaration as read. Lint checks the declarations saved when scopes close and warns for entries with a clear `used` flag. An assignment target alone leaves this flag clear. |
| L7 — Unreachable code | Lint evaluates well-typed, literal-only Boolean conditions using the shared operator helpers. It warns at the first statement in a dead branch or a false loop body. A true loop can also make the following statements in its own block unreachable. |

The right-hand side must be checked before the assignment records a write. This is why `int x; x = x + 1;` produces L5 for the read of `x`. The read still counts for L6.

```python
symbol = self._lookup(stmt)
value_type = self._expression(stmt.value)
if symbol is not None:
    self._check_assignment(stmt, symbol.type, value_type)
    symbol.assigned = True
```

For L7, a false condition marks the then-block as dead. The reachability walker uses one warning for the first statement and skips the rest of that region. An empty dead block has no statement to report.

```python
condition = _constant_condition(stmt.cond)
# In the if case, the walker also queues any else-block.
pending.append((iter(stmt.then_block.statements), False if condition is False else None))
```

Finally, the front end combines semantic errors and lint warnings and sorts them by line and column.

## Test cases

The outputs below were captured by running the following Python function from the repository root with `src` on Python's import path. `OK (no diagnostics)` is the label the test runner prints for a successful check with an empty diagnostic list.

```python
from minilang.diagnostics import MiniLangSyntaxError
from minilang.parser import parse
from minilang.semantic import analyze

def front_end_output(source):
    try:
        diagnostics = analyze(parse(source))
    except MiniLangSyntaxError as error:
        diagnostics = [error.diagnostic]
    return "\n".join(d.format() for d in diagnostics) or "OK (no diagnostics)"
```

The table shows source lines on separate lines within each cell. The comment-only input uses CRLF. The two final-line error inputs end immediately after the last character shown.

| Case | Input program | Expected output | Actual output |
| --- | --- | --- | --- |
| Empty | *(empty source)* | OK (no diagnostics) | OK (no diagnostics) |
| Comments only | `// one`<br>`// two` | OK (no diagnostics) | OK (no diagnostics) |
| Precedence | `print(1 + 2 * 3);` | OK (no diagnostics) | OK (no diagnostics) |
| Final-line lexer error | `int x;`<br>`  @` | E-LEX at 2:3 for `@` | line 2, col 3: error E-LEX: unexpected character '@' |
| Final-line parser error | `int x;`<br>`  print(1)` | E-SYNTAX at 2:11 for the missing semicolon | line 2, col 11: error E-SYNTAX: expected ';' after print statement |
| Nested shadowing | `int x;`<br>`{ { bool x = true; print(x); } }`<br>`x = 1;` | L2 at 2:5, followed by L5 at 2:26 | line 2, col 5: error L2: variable 'x' is already declared<br>line 2, col 26: error L5: variable 'x' is used before it is assigned |
| Read in own assignment | `int x; x = x + 1;` | L5 at 1:12 | line 1, col 12: error L5: variable 'x' is used before it is assigned |
| Mixed diagnostics | `int unused;`<br>`int x;`<br>`{`<br>`  bool x = true;`<br>`  x = x + missing;`<br>`}`<br>`if (1) {}`<br>`if (false) { print(true + 1); }` | L6 at 1:1, L2 at 4:3, L5 at 5:7, L1 at 5:11, L4 at 7:5, L7 at 8:14, L3 at 8:20, in that order | line 1, col 1: warning L6: variable 'unused' is declared but never used<br>line 4, col 3: error L2: variable 'x' is already declared<br>line 5, col 7: error L5: variable 'x' is used before it is assigned<br>line 5, col 11: error L1: undeclared variable 'missing'<br>line 7, col 5: error L4: condition must be bool, found int<br>line 8, col 14: warning L7: unreachable code: condition is always false<br>line 8, col 20: error L3: operator '+' requires int operands, found bool and int |
| Deep blocks | Generated input `deep_blocks` below | L7 at 1502:17 for the innermost false loop | line 1502, col 17: warning L7: unreachable code: condition is always false |
| Deep expression | Generated input `deep_expression` below | OK (no diagnostics) | OK (no diagnostics) |
| Long operator chain | Generated input `long_chain` below | L7 at 2:3 because the sum equals 2500 | line 2, col 3: warning L7: unreachable code: condition is always false |
| `branch.ml` | `int x = 7;`<br>`bool big = x > 5;`<br>`if (big) {`<br>`    print(x * 2);`<br>`} else {`<br>`    print(0);`<br>`}` | OK (no diagnostics) | OK (no diagnostics) |
| `errors.ml` | `print(missing);`<br>`print(true + 1);`<br>`if (5) { print(0); }` | L1 at 1:7, L3 at 2:7, L4 at 3:5 | line 1, col 7: error L1: undeclared variable 'missing'<br>line 2, col 7: error L3: operator '+' requires int operands, found bool and int<br>line 3, col 5: error L4: condition must be bool, found int |
| `loop.ml` | `int i = 0;`<br>`int sum = 0;`<br>`while (i < 5) {`<br>`    sum = sum + i;`<br>`    i = i + 1;`<br>`}`<br>`print(sum);` | OK (no diagnostics) | OK (no diagnostics) |
| `running.ml` | `int a = 2 * 3;`<br>`int b = a + 4;`<br>`int unused = 99;`<br>`print(b * 1);` | L6 at 3:1 | line 3, col 1: warning L6: variable 'unused' is declared but never used |
| `unreachable.ml` | `int y = 3;`<br>`if (false) { print(y); }`<br>`print(y);` | L7 at 2:14 | line 2, col 14: warning L7: unreachable code: condition is always false |

The three long inputs were generated this way.

```python
depth = 1500
count = 2500
deep_blocks = (
    "int x = 1;\n" + "{ if (true) {\n" * depth
    + "while (false) { print(x); }\n"
    + "} else {} }\n" * depth + "print(x);"
)
deep_expression = "print(" + "(" * depth + "!" * depth + "true" + ")" * depth + ");"
long_chain = "if (" + "1 + " * (count - 1) + f"1 != {count}) {{\n  print(0);\n}}"
```

Running `format_ast(parse("print(1 + 2 * 3);"))` produced this tree, with multiplication below addition.

```text
Program
  Print
    Binary +
      IntLit 1
      Binary *
        IntLit 2
        IntLit 3
```

## Results and discussion for Part A

`pytest -q` passed all 220 tests. The front end handled all five example programs. The loop and branch examples had no diagnostics. The running and unreachable examples each had one warning. The errors example produced its three expected errors. These checks cover lexing, parsing, AST display and diagnostics. Executing a MiniLang `print` statement and comparing output before and after optimization are later pipeline checks.

The stress tests exercised separate paths through the front end. Deep blocks test that the checker keeps an outer variable visible and reaches the innermost loop. Deep parentheses and unary operators test parsing and type checking. The long sum tests parsing, type checking, AST display and the constant evaluator used by L7. The mixed case shows that errors and warnings appear in source order even though different checks produce them.

## Limitations

- **L5 uses source order.** A preceding write inside an `if` or `while` counts even if that block never executes. A control-flow analysis would be needed to show that the variable gets a value on every path before a read.
- **MiniLang evaluates both operands of `&&` and `||`.** For example, `true || (1 / 0 == 0)` still evaluates the division, and the constant evaluator leaves that condition undecided for lint.
- **L7 is local.** It folds literal-only conditions and reports one warning per dead region. It does not propagate known variable values or carry the effect of a nonterminating loop out of its containing statement list.
