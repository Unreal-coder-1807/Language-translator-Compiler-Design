# MiniLang Analyzer and Optimizer: Project Guide

Save this file in the repo as `docs/GUIDE.md`. It is the source of truth for scope, the language, lint rules, optimizations and tests. Exact data formats live in `CONTRACT.md`, which wins if the two disagree on a format.

## 1. What we are building

MiniLang Analyzer and Optimizer is a tool that reads a program in a small language we design, reports mistakes with exact line numbers, then rewrites the program to run in fewer steps without changing its output.

It does two jobs on top of one shared front end:

- **Analyze (lint):** find undeclared variables, type errors, unused variables and unreachable code.
- **Optimize:** simplify the program's intermediate code by folding constants, propagating values and removing dead code.

One running example is used through this whole guide:

```text
int a = 2 * 3;
int b = a + 4;
int unused = 99;
print(b * 1);
```

The tool reports `line 3: warning L6: variable 'unused' is declared but never used`. It then shrinks the program's 7 intermediate instructions to 1: `print 10`.

If an evaluator asks what the project is, the one-line answer is: a mini compiler front end that checks code, plus an optimizer that is tested to keep the program's output unchanged.

## 2. Why this project, and what is in scope

This project covers five compiler phases end to end (lexical analysis, parsing, semantic analysis, intermediate code, optimization) and skips only machine-code generation, so it matches the Compiler Design syllabus closely.

Why it holds up next to AI code tools:

- **Exact:** the same input always gives the same warnings, each with a line and column.
- **Explainable:** every warning names the rule behind it, and every optimization shows a before and after.
- **Verifiable:** the optimized code is run against the original and must print the same output. A chat model can suggest a rewrite but cannot give that guarantee.

Evaluators grade the compiler concepts we implement and explain, not whether we beat an LLM at translation.

**In scope (must deliver)**

- MiniLang with `int` and `bool`, assignments, `if/else`, `while` and `print`.
- 7 lint rules (section 5).
- 4 optimization passes plus a TAC interpreter to verify them (section 6).
- A command-line tool that prints warnings, TAC before and after, and a short optimization report.

**Stretch (only if ahead of schedule)**

- Functions with `return`, which unlocks the 'missing return' rule.
- Common subexpression elimination.
- A small Tkinter or web page that shows source and results side by side.

**Out of scope**

- Arrays, strings, floats, classes.
- Loop optimizations and full dataflow analysis across a control-flow graph.
- Real machine code.

Assumptions: a team of 2 to 4, Python for everything, and a deadline of the evening of 5 Dec 2026. With less time, drop the stretch items first.

## 3. The MiniLang language

MiniLang is deliberately tiny so every compiler phase stays small and testable. Freezing this grammar early is the most important decision in the project.

| Feature | Example | Note |
| --- | --- | --- |
| Types | `int`, `bool` | No floats or strings |
| Declaration | `int x = 5;` or `int x;` | Initializer is optional |
| Assignment | `x = x + 1;` | Variable must be declared |
| Arithmetic | `+ - * / %` | Integers only |
| Comparison and logic | `< <= > >= == != && \|\| !` | Result is `bool` |
| Conditionals | `if (c) { } else { }` | Condition must be `bool` |
| Loops | `while (c) { }` | No `for` loop |
| Output | `print(expr);` | Our only way to observe results |
| Comments | `// text` | Skipped by the lexer |

Grammar (EBNF), lowest precedence first:

```text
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

A second sample program, with a loop, used for testing:

```text
int i = 0;
int sum = 0;
while (i < 5) {
    sum = sum + i;
    i = i + 1;
}
print(sum);
```

## 4. System architecture and workflow

Pipeline (each arrow is a function call, data passes forward):

```text
Source code (.ml file)
  -> Lexer            text to tokens
  -> Parser           tokens to tree
  -> AST              syntax tree
  -> Semantic check   types, symbols  ----> LINT REPORT (warnings and errors)   [deliverable 1]
  -> TAC generator    tree to three-address code
  -> Optimizer        4 passes, repeated until nothing changes
  -> Optimized TAC    fewer instructions                                        [deliverable 2]
  -> Interpreter      runs the original TAC and the optimized TAC and checks they print the same
```

The front end (lexer, parser, AST) is shared. The semantic check feeds the lint report directly, and also hands a clean tree to the TAC generator and optimizer. The interpreter then runs the original and the optimized TAC and confirms they print the same thing.

## 5. Lint rules

Each rule has an ID, a severity and a fixed message format, so test cases can compare output exactly. An error blocks optimization; a warning does not.

| ID | Rule | Example that triggers it | Severity |
| --- | --- | --- | --- |
| L1 | Undeclared variable | `x = 5;` with no `int x;` before it | Error |
| L2 | Variable declared twice, including reusing the name of a variable in an enclosing scope (no shadowing) | `int x; int x;` | Error |
| L3 | Type mismatch | `int x = true;` | Error |
| L4 | Condition is not `bool` | `if (5) { }` | Error |
| L5 | Variable used before it gets a value | `int x; print(x);` | Error |
| L6 | Variable declared but never used | `int unused = 99;` | Warning |
| L7 | Unreachable code | Body of `if (false) { }` or `while (false) { }` | Warning |
| L8 (stretch) | Division by constant zero | `x / 0` | Error |
| L9 (stretch) | Missing return (needs functions) | Function path with no `return` | Error |

Message format, used by every rule:

```text
line 3, col 5: warning L6: variable 'unused' is declared but never used
```

How the checks work: the semantic pass walks the AST once with a symbol table (a stack of scopes mapping each name to its type and a 'used' flag). L1 to L5 are checked when a name is declared, assigned or read. L6 is reported when a scope closes and a name was never read. L7 needs constant folding on conditions, which is why lint and the optimizer share code.

## 6. Optimizations on three-address code

Three-address code (TAC) is a flat list of simple instructions, each with at most one operator, such as `t1 = a + b`. Optimizing this list is far easier than rewriting a tree. Our four passes:

| Pass | What it does | Before | After |
| --- | --- | --- | --- |
| Constant folding | Computes operations on constants at compile time | `t1 = 2 * 3` | `t1 = 6` |
| Constant propagation | Replaces a variable with its known constant value | `a = 6` then `t2 = a + 4` | `t2 = 6 + 4` |
| Algebraic simplification | Removes identity operations | `t3 = b * 1`, `x + 0` | `t3 = b`, `x` |
| Dead code elimination | Deletes instructions whose result is never used, and branches on constant conditions | `unused = 99` | (removed) |

Stretch pass: common subexpression elimination, which reuses `a * b` when it was already computed in the same straight-line block.

**Running example, step by step**

```text
Before (7 instructions)        After (1 instruction)
1  t1 = 2 * 3                  1  print 10
2  a  = t1
3  t2 = a + 4
4  b  = t2
5  unused = 99
6  t3 = b * 1
7  print t3
```

(In the implementation, temporaries are named `_t1`, `_t2`, ... so they never clash with user variables. See `CONTRACT.md`.)

The passes run in a loop until nothing changes: folding makes `t1 = 6`, propagation pushes 6 into `a` and then `t2`, folding computes `t2 = 10`, simplification turns `b * 1` into `b`, propagation makes it `10`, and dead code elimination removes everything that is no longer read.

**Safety rule for loops:** propagation only trusts a value inside straight-line code. At a label or jump (loop start, branch join) it forgets what it knew, so a variable changed inside a `while` is never wrongly replaced by a constant. This keeps the optimizer simple and correct without full dataflow analysis.

**Reporting:** the tool prints how many instructions each pass removed and the total before and after, which feeds the Results section of the report.

## 7. Testing and verification

The key test is an equivalence check: a small TAC interpreter runs the program before and after optimization, and the printed output must be identical. Every optimizer test case uses it.

| Test group | What it checks | Minimum cases |
| --- | --- | --- |
| Lexer and parser | Valid programs parse; bad syntax gives a clear message with line number | 5 |
| Lint rules | One program that triggers each rule L1 to L7, plus one clean program that triggers none | 10 |
| Optimizer passes | Each pass on its own, with expected TAC after | 8 |
| Loops and branches | The loop sample and an `if/else` program keep the same output after optimization | 4 |
| End to end | Source in, warnings plus optimized TAC out, matching a saved expected file | 3 |

Target: 30 test cases, each stored as an input file and an expected-output file in a `tests/` folder, run with one command. For the report, copy the input, expected output and actual output of the best 10 into the Test Cases section.

A test fails if the optimized program prints something different, even once. That failure is a real bug in a pass, so fix the pass rather than the test.

## 8. Schedule

The day-by-day schedule and the session prompts are in the separate document "Parallel Build Plan". Key dates: code freeze on Fri 4 Dec at 23:30 (only bug fixes afterwards), report completed and submitted on Sat 5 Dec before the evening.

## 9. Team split and definition of done

The build is split between two devices, which replaces any earlier four-role split.

| Role | Owns | Hands over | Needs from |
| --- | --- | --- | --- |
| Part A (Device 1): front end and lint | Lexer, parser, AST printer, symbol table, type checks, rules L1 to L7 | AST for any valid program; warning and error list | Frozen grammar |
| Part B (Device 2): TAC, optimizer, tool | TAC generator, four passes, TAC interpreter, pipeline, CLI | Optimized TAC plus pass statistics; runnable tool | AST from Part A |
| Report track | `docs/report/final_report.md`, `README.md` | Finished report | Output of A and B |

Tools: Python 3.10 or newer, hand-written recursive-descent parser (no parser generator to learn), `pytest` for tests, Git for a shared repo.

**Definition of done**

- [ ] All 30 test cases pass with one command
- [ ] Rules L1 to L7 each demonstrated by at least one test
- [ ] Optimizer output matches the original on every sample, via the interpreter
- [ ] CLI prints warnings, TAC before and after, and pass statistics
- [ ] Screenshots of at least 5 runs captured
- [ ] Report follows the 14-point submission format
- [ ] Source code cleaned, commented and zipped

## 10. Report mapping, risks and fallback

The submission format has 14 items. Most of the content already exists in this guide, so the report is mainly assembly and screenshots.

| # | Required item | Where it comes from |
| --- | --- | --- |
| 1 | Title and group members | Project title plus team names |
| 2 | Problem statement | Sections 1 and 2: code mistakes and wasteful code are found late and by hand |
| 3 | Objectives | Analyze, optimize, verify |
| 4 | Introduction and overview | Section 1 |
| 5 | Software and hardware requirements | Python 3.10+, pytest, any laptop |
| 6 | Architecture and workflow diagram | Section 4 pipeline |
| 7 | Compiler design concepts used | Lexing, parsing, symbol table, semantic analysis, TAC, optimization |
| 8 | Algorithms and implementation | Sections 5 and 6 plus short code excerpts |
| 9 | Screenshots | CLI runs from the final test pass |
| 10 | Test cases with input and output | Section 7, best 10 cases |
| 11 | Results and discussion | Instruction counts before and after, warnings found |
| 12 | Conclusion and future scope | Functions, CSE, loop optimization, UI |
| 13 | References | Compilers textbook (Aho, Lam, Sethi, Ullman), course notes |
| 14 | Complete source code | Final repo |

**Main risks and fallbacks**

- **Grammar keeps changing:** freeze it at the start; any change needs the whole team's agreement.
- **Parser takes longer than planned:** cut `else` and `%`, keep everything else.
- **Optimizer produces wrong output:** the interpreter check catches it; disable the offending pass and report it as future work rather than shipping it.
- **Running short on time:** drop the stretch items first, then algebraic simplification. Constant folding, propagation and dead code elimination alone still make a complete project.
- **Report left to the last day:** start writing the early sections of the report immediately, from this document.
