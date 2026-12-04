# 1 Title and group members

**MiniLang Analyzer and Optimizer**

**Group members** [TEAM MEMBER NAMES]

## 2 Problem statement

Errors such as using an undeclared variable or assigning a Boolean to an integer can be easy to miss when reading code by hand. A program can also contain computations that repeat work or produce values that are never used. We need a way to locate these issues and simplify the program while preserving what it prints and any runtime errors it raises.

## 3 Objectives

- Read MiniLang source and build a syntax tree.
- Check variable declarations, types and control flow, and report problems with their source locations.
- Translate checked programs into three-address code (TAC) and simplify it.
- Run the original and optimized TAC to check that they preserve observable behavior.

## 4 Introduction and overview

MiniLang is a small programming language with integers, Booleans, assignments, conditionals, loops and printing. The project combines a compiler front end with a TAC optimizer. The front end checks the source and reports errors and warnings. Programs with no errors can proceed to optimization, including programs that report warnings.

The optimizer works on three-address code. A small interpreter runs both versions of that code so their printed output can be compared. This project covers the compiler phases from lexical analysis through optimization.

## 5 Software and hardware requirements

The project requires Python 3.10 or newer. The test suite uses `pytest`. Any laptop that can run Python and pytest is sufficient.

## 6 System architecture and workflow diagram

```mermaid
flowchart TD
    Source["MiniLang source (.ml)"] --> Lexer["Lexer"]
    Lexer -->|Tokens| Parser["Parser"]
    Parser --> AST["Abstract syntax tree"]
    AST --> Semantic["Semantic check"]
    Semantic --> Lint["Lint report"]
    Semantic -->|No errors| Generator["TAC generator"]
    Generator --> Original["Original TAC"]
    Original --> Optimizer["Optimizer"]
    Optimizer --> Optimized["Optimized TAC"]
    Original --> Check["Interpreter equivalence check"]
    Optimized --> Check
```

The lexer turns the source into tokens, and the parser uses those tokens to build the abstract syntax tree (AST). The semantic check walks the tree and produces the lint report. When there are no errors, the TAC generator lowers the checked tree into original TAC. The optimizer simplifies it, and the interpreter runs the original and optimized TAC for comparison.

## 7 Compiler design concepts used

**Lexical analysis.** The lexer groups source characters into tokens such as keywords, identifiers, literals and operators. It skips comments and records the line and column of each token.

**Parsing.** A recursive-descent parser matches tokens against the grammar. The expression rules handle operator precedence, so multiplication binds more tightly than addition.

**Abstract syntax tree.** The AST represents statements and expressions as nodes. For example, a binary expression has an operator and two operand nodes. Later phases traverse the tree to check types and generate code.

**Symbol table.** The symbol table tracks declared variables in a stack of scopes. Each entry records the variable's type and whether it has been initialized or read.

**Semantic analysis.** The semantic pass checks what a syntactically valid program means. It resolves names, checks types and Boolean conditions, and reports reads before assignment. It also warns about unread variables and unreachable code.

**Intermediate code.** TAC represents a program as a flat list of simple instructions. An expression instruction has at most one operator. Labels and jumps express branches and loops.

**Optimization.** The optimizer rewrites TAC to simplify expressions and remove unnecessary instructions while preserving printed output and runtime errors. The passes repeat until a full round makes no changes.

## 8 Algorithms and implementation details

### MiniLang grammar

The grammar uses EBNF. Brackets mark optional parts, and braces outside quotation marks mark repetition. The expression productions are listed from lowest to highest precedence.

```ebnf
program     = { statement } ;
statement   = declaration | assignment | if_stmt | while_stmt | print_stmt | block ;
declaration = type IDENT [ "=" expr ] ";" ;
type        = "int" | "bool" ;
assignment  = IDENT "=" expr ";" ;
if_stmt     = "if" "(" expr ")" block [ "else" block ] ;
while_stmt  = "while" "(" expr ")" block ;
print_stmt  = "print" "(" expr ")" ";" ;
block       = "{" { statement } "}" ;
expr        = or_expr ;
or_expr     = and_expr { "||" and_expr } ;
and_expr    = equality { "&&" equality } ;
equality    = relational { ( "==" | "!=" ) relational } ;
relational  = additive { ( "<" | "<=" | ">" | ">=" ) additive } ;
additive    = term { ( "+" | "-" ) term } ;
term        = unary { ( "*" | "/" | "%" ) unary } ;
unary       = ( "-" | "!" ) unary | primary ;
primary     = INT_LITERAL | "true" | "false" | IDENT | "(" expr ")" ;
```

An identifier starts with a letter and can continue with letters, digits or underscores. The lexer scans the whole word before checking whether it is a keyword. It skips `//` comments to the end of the line, treats a Windows CRLF pair as one newline, and checks two-character operators before their one-character prefixes. Its final EOF token preserves the location of a missing delimiter at the end of a file.

Arithmetic and ordering comparisons use integer operands. Equality and inequality require operands of the same type. Logical operators use Booleans, and both operands of `&&` and `||` are evaluated. Initializers and assignments must match the declared type. The conditions of `if` and `while` must be Boolean. Printing accepts either type.

The parser chooses a statement rule from its first token. At each binary precedence level it reads the tighter operands first, then groups operators at that level from left to right. Nested blocks and parentheses suspend the current parser rule on an explicit stack. The AST printer shows how `print(1 + 2 * 3);` groups the multiplication under the right operand of addition.

```text
Program
  Print
    Binary +
      IntLit 1
      Binary *
        IntLit 2
        IntLit 3
```

### Scope stack

The semantic pass walks the AST with a scope for the program. It pushes a new scope when entering a block and pops it on exit. It looks up names from the innermost scope outward. On declaration, it checks all active scopes because redeclaration and shadowing are both errors. Sibling blocks can reuse a name once the earlier block closes.

The checker visits operands before their operators so it can infer a parent expression's type from its children. On assignment it checks the right-hand side before recording the write. Thus the read in `int x; x = x + 1;` triggers L5. A write inside a conditional counts as a preceding assignment for L5 even if execution skips that branch. When a scope closes, the checker saves its declarations so L6 can identify names that were never read.

### Lint rules

Diagnostics carry a rule code, severity, line and column. The semantic diagnostics are sorted by line and then by column. Errors block optimization. Warnings allow it to continue.

| Rule | Severity | Trigger and design example |
| --- | --- | --- |
| L1 | Error | Read or assign a name before declaring it, as in `x = 5;` with no declaration for `x`. |
| L2 | Error | Declare the same name twice, as in `int x; int x;`, or reuse a name from an enclosing scope. |
| L3 | Error | Use an operand, initializer or assignment of the wrong type, as in `int x = true;`. |
| L4 | Error | Use a non-Boolean condition in `if` or `while`, as in `if (5) { }`. |
| L5 | Error | Read a declared variable before it gets a value, as in `int x; print(x);`. |
| L6 | Warning | Declare a variable that is never read, as in `int unused = 99;` with no later read. |
| L7 | Warning | Write code that a constant condition makes unreachable, such as the body of `if (false) { }` or `while (false) { }`. |

The L7 check evaluates literal-only conditions using the same operator rules as constant folding. A false condition makes a then block unreachable, and a true condition makes an else block unreachable. An always-true loop also makes subsequent statements in its own block unreachable. L7 points to the first statement in each dead region. A condition that raises during evaluation is left for the interpreter.

### TAC lowering

The generator uses variables and literals directly as operands. It gives each unary or binary expression result a fresh temporary such as `_t1`. The leading underscore keeps those names distinct from source identifiers. A declaration without an initializer emits no instruction. Control flow uses fresh labels such as `L1` and `L2`.

In `examples/branch.ml`, the conditional jump skips the then block when `big` is false. After the then block an unconditional jump skips the else block. Both jumps appear in the original TAC.

```text
  ifFalse big goto L1
  _t2 = x * 2
  print _t2
  goto L2
L1:
  print 0
L2:
```

For an `if` without `else`, the false jump targets the label immediately after the then block. This form needs only that label and the conditional jump.

In `examples/loop.ml`, the back edge returns to the label before the condition. This reevaluates `i < 5` on each iteration. The loop in the original TAC reads as follows.

```text
L1:
  _t1 = i < 5
  ifFalse _t1 goto L2
  _t2 = sum + i
  sum = _t2
  _t3 = i + 1
  i = _t3
  goto L1
L2:
```

### Optimization passes

The optimizer runs the following passes in order. The before and after columns show individual rewrites from the first round on `examples/running.ml` and `tests/lint_cases/while_false.ml`.

| Pass | What it does | Before | After |
| --- | --- | --- | --- |
| Constant folding | Evaluates operations on constants at compile time. | `_t1 = 2 * 3` | `_t1 = 6` |
| Constant propagation | Replaces a read with a known constant. | `_t2 = a + 4` | `_t2 = 6 + 4` |
| Algebraic simplification | Removes identity operations. | `_t3 = b * 1` | `_t3 = b` |
| Branch simplification | Rewrites a conditional jump with a known outcome. | `ifFalse false goto L2` | `goto L2` |
| Dead code elimination | Removes unused writes when safe and discards unreachable instructions. | `unused = 99` | Removed because the program never reads `unused`. |

The optimizer reports branch simplification as a separate pass. In the false-loop fixture, the new `goto L2` skips the body. Dead code elimination removes that body, and later rounds reduce the entire program to `print 2`.

The passes repeat because one rewrite can expose another. Propagation can make both operands constant, which lets folding evaluate the expression in a later round. Propagation clears its known values at every label and jump so it does not carry an assumption across branches or loop iterations.

Dead-variable removal requires the destination to be unread throughout the TAC. If an operation can raise a runtime error, optimization must preserve that error even when the result is unused. The interpreter and constant folding share the operator evaluator, including integer division that truncates toward zero and errors for division or modulo by zero.

In `optimizer.py`, the driver accumulates each pass's count and stops after an unchanged round.

```python
    while True:
        round_changes = 0
        for name, step in passes.items():
            current, changes = step(current)
            stats[name] += changes
            round_changes += changes
        if round_changes == 0:
            break
```

### Interpreter-based equivalence check

The interpreter evaluates TAC instructions, follows jumps and collects the printed lines in order. The pipeline runs the original TAC and the optimized TAC with separate variable environments. Successful runs must yield identical printed lines in the same order. If execution fails, the pipeline compares the runtime error messages. Matching errors pass the equivalence check, but the CLI returns exit code 1 for the failed execution.

## 9 Screenshots

Capture paths are relative to the repository root.

- `screenshots/running.png` — `examples/running.ml` with `--tac --stats` shows the unread declaration, the reduction to `print 10` and each pass's count.
- `screenshots/loop.png` — `examples/loop.ml` with `--tac` shows the loop back edge and the sum printed by both versions.
- `screenshots/branch.png` — `examples/branch.ml` with `--tac` shows the conditional and its reduction to `print 14`.
- `screenshots/unreachable.png` — `examples/unreachable.ml` with `--tac` shows L7 at the unreachable print and the surviving `print 3`.
- `screenshots/errors.png` — `examples/errors.ml` shows the undeclared name, invalid operands and non-Boolean condition that stop compilation.

## 10 Test cases with sample input and output

The input column links to each source file or gives the complete one-line program. The actual column reproduces the diagnostic and result lines from the installed CLI. The exit column records its process status. For the runnable repository examples, the expected print values come from their companion files.

| Input | Expected outcome | Actual CLI excerpts, in order | Exit |
| --- | --- | --- | ---: |
| [running.ml](../../examples/running.ml) | L6 on line 3, then print `10` | `line 3, col 1: warning L6: variable 'unused' is declared but never used`<br>`10`<br>`Equivalence check: PASSED` | 0 |
| [loop.ml](../../examples/loop.ml) | Print `10` after the loop | `10`<br>`Equivalence check: PASSED` | 0 |
| [branch.ml](../../examples/branch.ml) | Take the then branch and print `14` | `14`<br>`Equivalence check: PASSED` | 0 |
| [unreachable.ml](../../examples/unreachable.ml) | L7 on line 2, then print `3` | `line 2, col 14: warning L7: unreachable code: condition is always false`<br>`3`<br>`Equivalence check: PASSED` | 0 |
| [errors.ml](../../examples/errors.ml) | L1, L3 and L4 on lines 1, 2 and 3 | `line 1, col 7: error L1: undeclared variable 'missing'`<br>`line 2, col 7: error L3: operator '+' requires int operands, found bool and int`<br>`line 3, col 5: error L4: condition must be bool, found int` | 1 |
| [shadowing.ml](../../tests/lint_cases/shadowing.ml) | L2 on line 3 for the inner declaration | `line 3, col 5: error L2: variable 'value' is already declared` | 1 |
| [read_before_assignment.ml](../../tests/lint_cases/read_before_assignment.ml) | L5 on line 2 at the read | `line 2, col 7: error L5: variable 'value' is used before it is assigned` | 1 |
| [while_false.ml](../../tests/lint_cases/while_false.ml) | L7 on line 2, then print `2` | `line 2, col 5: warning L7: unreachable code: condition is always false`<br>`2`<br>`Equivalence check: PASSED` | 0 |
| `print(1;` | E-SYNTAX at the missing closing parenthesis | `line 1, col 8: error E-SYNTAX: expected ')' after print expression` | 1 |
| `print(1 / 0);` | Both executions raise `Zero divisor for /` | `Runtime error: Zero divisor for /`<br>`Equivalence check: PASSED` | 1 |

<details>
<summary>Source listings for the eight file inputs</summary>

**running.ml**

```text
int a = 2 * 3;
int b = a + 4;
int unused = 99;
print(b * 1);
```

**loop.ml**

```text
int i = 0;
int sum = 0;
while (i < 5) {
    sum = sum + i;
    i = i + 1;
}
print(sum);
```

**branch.ml**

```text
int x = 7;
bool big = x > 5;
if (big) {
    print(x * 2);
} else {
    print(0);
}
```

**unreachable.ml**

```text
int y = 3;
if (false) { print(y); }
print(y);
```

**errors.ml**

```text
print(missing);
print(true + 1);
if (5) { print(0); }
```

**shadowing.ml**

```text
int value = 1;
{
    bool value = true;
    print(value);
}
```

**read_before_assignment.ml**

```text
int value;
print(value);
```

**while_false.ml**

```text
while (false) {
    print(1);
}
print(2);
```

</details>

## 11 Results and discussion

Each count is the length of a TAC listing, including labels. A dash marks a compilation that stopped during semantic analysis.

| Example | Before | After | Removed | Diagnostics | Printed output |
| --- | ---: | ---: | ---: | --- | --- |
| `running.ml` | 7 | 1 | 6 | L6 | `10` |
| `loop.ml` | 12 | 12 | 0 | None | `10` |
| `branch.ml` | 10 | 1 | 9 | None | `14` |
| `unreachable.ml` | 5 | 1 | 4 | L7 | `3` |
| `errors.ml` | — | — | — | L1, L3, L4 | No execution |

Across the four runnable examples, the optimizer reduced 34 instructions to 15. All four optimized programs printed the expected value and passed the equivalence check. The branch example lost nine instructions because the condition and selected print value were both known. The loop kept its 12 instructions because its comparison and sum depend on values updated on the back edge.

The running example illustrates how to read the pass statistics. Each pass counts the instructions it rewrites or removes across all rounds.

```text
Optimization statistics:
Pass            Changes
folding               2
propagation           5
simplification        1
branches              0
dead_code             6
```

A single instruction can contribute to several pass counts. The net reduction here is six instructions, measured from the two listing lengths. The repository test suite passed all 416 tests. Equivalence covers the observed runs within the interpreter's step limit.

## 12 Conclusion and future scope

The project brings source analysis and intermediate-code optimization together in a small compiler pipeline. The lint report connects findings to source locations, and the interpreter provides a way to compare behavior before and after optimization.

Future work could add functions with return values, eliminate common subexpressions and improve code inside loops. Short-circuit operators could skip the right operand when the left operand already determines the result. A small UI could show source, diagnostics and both TAC listings side by side.

## 13 References

- Alfred V. Aho, Monica S. Lam, Ravi Sethi and Jeffrey D. Ullman. *Compilers: Principles, Techniques, and Tools*.
- Compiler Design course notes.

## 14 Complete source code

The [source code appendix](source_code_appendix.md) reproduces the Python files in `src/minilang/`, from the shared data types through the command-line entry point.
