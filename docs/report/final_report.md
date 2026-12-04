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

## 4 Introduction and project overview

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

An identifier starts with a letter and can continue with letters, digits or underscores. A `//` comment ends at the end of its line.

Arithmetic and ordering comparisons use integer operands. Equality and inequality require operands of the same type. Logical operators use Booleans, and both operands of `&&` and `||` are evaluated. Initializers and assignments must match the declared type. The conditions of `if` and `while` must be Boolean. Printing accepts either type.

### Scope stack

The semantic pass walks the AST with a scope for the program. It pushes a new scope when entering a block and pops it on exit. It looks up names from the innermost scope outward. On declaration, it checks all active scopes because redeclaration and shadowing are both errors.

The checker records initializers and assignments as it walks the tree. At each read, it checks for a preceding initializer or assignment and records that the name was read. When a scope closes, it can report declarations that were never read.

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

The L7 check evaluates constant conditions using the same operator rules as constant folding. For example, a false condition makes a then block unreachable, and a true condition makes an else block unreachable.

### TAC lowering

The generator uses variables and literals directly as operands. It gives each unary or binary expression result a fresh temporary such as `_t1`. The leading underscore keeps those names distinct from source identifiers. A declaration without an initializer emits no instruction. Control flow uses fresh labels such as `L1` and `L2`.

For `if (c) { T } else { E }`, the conditional jump skips the then block when the condition is false. After the then block an unconditional jump skips the else block.

```text
  <evaluate c>
  ifFalse <condition operand> goto L1
  <T>
  goto L2
L1:
  <E>
L2:
```

For an `if` without `else`, the false jump targets the label immediately after the then block. This form needs only that label and the conditional jump.

For `while (c) { B }`, the back edge returns to the label before the condition. This reevaluates the condition on each iteration.

```text
L1:
  <evaluate c>
  ifFalse <condition operand> goto L2
  <B>
  goto L1
L2:
```

### Optimization passes

These examples illustrate the rewrites in the guide. The temporary names use the contract's spelling.

| Pass | What it does | Before | After |
| --- | --- | --- | --- |
| Constant folding | Evaluates operations on constants at compile time. | `_t1 = 2 * 3` | `_t1 = 6` |
| Constant propagation | Replaces a read with a known constant. | `a = 6` followed by `_t2 = a + 4` | The second instruction becomes `_t2 = 6 + 4`. |
| Algebraic simplification | Removes identity operations. | `_t3 = b * 1` and `x + 0` | `_t3 = b` and `x`, respectively. |
| Dead code elimination | Removes unused writes when safe and discards unreachable code from constant branches. | `unused = 99` | The instruction is removed when the name is never read. |

The optimizer reports branch simplification as a separate pass. [[VERIFY-I2]] For a condition such as the guide's `while (false)`, the conditional exit `ifFalse false goto L2` becomes `goto L2`, which lets dead code elimination discard the unreachable body.

The passes repeat because one rewrite can expose another. Propagation can make both operands constant, which lets folding evaluate the expression in a later round. Propagation clears its known values at every label and jump so it does not carry an assumption across branches or loop iterations.

Dead-variable removal requires the destination to be unread throughout the TAC. If an operation can raise a runtime error, optimization must preserve that error even when the result is unused. The interpreter and constant folding share the operator evaluator, including integer division that truncates toward zero and errors for division or modulo by zero.

### Interpreter-based equivalence check

The interpreter evaluates TAC instructions, follows jumps and collects the printed lines in order. For each optimizer test, the check runs the original TAC and the optimized TAC on the same program. Successful runs must yield identical printed lines in the same order. The comparison also checks that optimization preserves runtime errors. An output or error mismatch fails the check.

## 9 Screenshots of the running project

[[TODO-I2: add screenshots listed in screenshots/COMMANDS.md]]

## 10 Test cases with sample input and output

[[TODO-I2: test case table with ACTUAL outputs from tests/e2e_cases and the CLI]]

## 11 Results and discussion

[[TODO-I2: instruction counts before and after for each example and the warnings found]]

## 12 Conclusion and future scope

The project brings source analysis and intermediate-code optimization together in a small compiler pipeline. The lint report connects findings to source locations, and the interpreter provides a way to compare behavior before and after optimization.

Future work could add functions with return values, eliminate common subexpressions and improve code inside loops. Short-circuit operators could skip the right operand when the left operand already determines the result. A small UI could show source, diagnostics and both TAC listings side by side.

## 13 References

- Alfred V. Aho, Monica S. Lam, Ravi Sethi and Jeffrey D. Ullman. *Compilers: Principles, Techniques, and Tools*.
- Compiler Design course notes.

## 14 Complete source code

[[TODO-I2: refer to docs/report/source_code_appendix.md]]
