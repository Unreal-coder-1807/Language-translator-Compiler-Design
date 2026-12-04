# Part B — TAC generation, optimization and verification

## Concepts used

- **Three-address code (TAC)** represents an expression as a sequence of instructions with at most one operator each. For example, the generator gives `2 * 3` a fresh temporary, `_t1`, which a later instruction can read.
- **Control-flow lowering** represents branches and loops with labels, conditional jumps and unconditional jumps. A loop jumps back to the label before its condition so the next iteration reads the latest values.
- **Constant folding** evaluates an operation whose operands are all constants. It shares the interpreter's arithmetic and Boolean rules.
- **Constant propagation** replaces a read with a constant when the optimizer knows the current value of the variable.
- **Algebraic simplification** rewrites identities such as multiplication by one even when an operand's value is unknown.
- **Dead code elimination** removes unreachable instructions and unused writes that can be removed safely.
- **Fixpoint iteration** repeats the passes until a complete round makes zero changes.
- **Interpreter-based verification** executes the original and optimized TAC and compares printed lines, or the runtime error messages if execution fails.

## Algorithms and implementation

The pipeline parses the source and checks it with the Part A semantic analyzer. Source errors stop processing before TAC generation. Warnings appear before the AST and TAC when those sections are requested. After lowering, the pipeline executes the original TAC, runs the optimizer, and executes the optimized TAC. A runtime error can produce a passing equivalence check when both versions fail the same way. The CLI still returns exit code 1 for that execution.

The following before and after TAC excerpts were captured from the CLI with `--tac --stats`. They show the final effect of all five passes.

| Pass | CLI input from the test cases below | Before excerpt | After excerpt | How it works |
| --- | --- | --- | --- | --- |
| `folding` | Folded loop limit | `_t1 = 2 * 3`<br>`limit = _t1` | `limit = 6` | Evaluate constant operands with the interpreter's operator helpers. Propagation copies the folded value into `limit`, and dead code elimination removes the unused temporary. A fold that would raise leaves the operation in place. |
| `propagation` | Propagated print | `n = 3`<br>`print n` | `print 3` | Track constant assignments. Substitute known constants into operands, and forget facts when the corresponding name receives an unknown value. |
| `simplification` | Identity inside a loop | `_t3 = i * 1`<br>`print _t3` | `_t3 = i`<br>`print _t3` | Replace an identity operation with a copy. A rewrite that would skip a potentially uninitialized read is unsafe. |
| `branches` | `examples/unreachable.ml` | `ifFalse false goto L1`<br>`print y`<br>`L1:`<br>`print y` | `print 3` | Turn a false `ifFalse` into a jump and drop a true one. The new jump skips the first print, which dead code elimination removes. A later round removes the jump to the next label and then drops the label. |
| `dead_code` | `examples/running.ml` | `unused = 99`<br>`_t3 = b * 1`<br>`print _t3` | `print 10` | Skip instructions between an unconditional jump and the next label, remove unreferenced labels, then delete unused writes where safe. Keep reachable prints and division or remainder with a divisor that could be zero. |

Propagation clears its constant map at labels and jumps. In the loop example, `goto L1` takes execution back to `_t1 = i < 5`. The optimizer discards the initial assignment `i = 0` from its constant map at `L1`, so the comparison reads the updated `i` every time. On the running example, each round can expose new work. For instance, propagating a value into an addition can make that addition foldable in the next round.

## Test cases

The inputs naming a file use the repository examples. The inline programs were saved to temporary `.ml` files and run with the same installed CLI. Each command used `--tac --stats`, plus `--no-opt` where shown. The actual column reproduces the printed value or diagnostic. Line breaks in multi-line excerpts are preserved.

| Input | Expected | Actual CLI output or diagnostics | Exit |
| --- | --- | --- | ---: |
| `examples/running.ml` | Print `10` and report L6 on line 3 | `10`<br>`Equivalence check: PASSED` | 0 |
| `examples/loop.ml` | Print `10` | `10`<br>`Equivalence check: PASSED` | 0 |
| `examples/branch.ml` | Print `14` | `14`<br>`Equivalence check: PASSED` | 0 |
| `examples/unreachable.ml` | Print `3` and report L7 on line 2 | `3`<br>`Equivalence check: PASSED` | 0 |
| `examples/errors.ml` | Report L1, L3 and L4 and stop before TAC generation | `line 1, col 7: error L1: undeclared variable 'missing'`<br>`line 2, col 7: error L3: operator '+' requires int operands, found bool and int`<br>`line 3, col 5: error L4: condition must be bool, found int` | 1 |
| Folded loop limit — `int limit = 2 * 3; int i = 0; while (i < limit) { i = i + 1; } print(i);` | Print `6` | `6`<br>`Equivalence check: PASSED` | 0 |
| Propagated print — `int n = 3; print(n);` | Print `3` | `3`<br>`Equivalence check: PASSED` | 0 |
| Identity inside a loop — `int i = 0; while (i < 2) { i = i + 1; print(i * 1); }` | Print `1` and `2` on separate lines | `1`<br>`2`<br>`Equivalence check: PASSED` | 0 |
| `print(1;` | Report E-SYNTAX and stop before TAC generation | `line 1, col 8: error E-SYNTAX: expected ')' after print expression` | 1 |
| `print(1 / 0);` | Report division by zero on both execution paths | `Runtime error: Zero divisor for /`<br>`Equivalence check: PASSED` | 1 |
| `examples/running.ml --no-opt` | Retain all seven instructions and print `10` | `TAC after (7 instructions)`<br>`Optimization disabled.`<br>`10`<br>`Equivalence check: PASSED` | 0 |

These runs used the A3 front end, which implements L1–L5. L6 and L7 depend on A4. The B5 tests supply those warnings at the analyzer boundary to verify that the pipeline retains them and continues executing.

## Results and discussion

| Repository example | Instructions before | Instructions after | Removed | Printed lines |
| --- | ---: | ---: | ---: | --- |
| `running.ml` | 7 | 1 | 6 | `10` |
| `loop.ml` | 12 | 12 | 0 | `10` |
| `branch.ml` | 10 | 1 | 9 | `14` |
| `unreachable.ml` | 5 | 1 | 4 | `3` |
| `errors.ml` | — | — | — | Compilation stopped before TAC generation |

For the four runnable examples combined, TAC fell from 34 to 15 instructions, counting labels. Straight-line constants and known branch conditions accounted for the reductions. The loop sum kept its condition and back edge and printed `10`. Pass counts include rewrites as well as removals, and an instruction can change in multiple passes.

The following is the full output from `minilang examples/running.ml --tac --stats`.

```text
TAC before (7 instructions)
  _t1 = 2 * 3
  a = _t1
  _t2 = a + 4
  b = _t2
  unused = 99
  _t3 = b * 1
  print _t3
TAC after (1 instructions)
  print 10
Optimization statistics:
Pass            Changes
folding               2
propagation           5
simplification        1
branches              0
dead_code             6
Program output:
10
Equivalence check: PASSED
```

## Limitations

- MiniLang evaluates both operands of `&&` and `||` eagerly, so a right-hand expression can raise even when the left operand determines the Boolean result.
- The optimizer leaves loop-specific transformations such as unrolling and loop-invariant code motion for future work.
- Propagation resets at every label and jump. It can miss constants that are valid on all paths into a label.
- The interpreter compares outcomes from concrete executions. Its step limit bounds execution time, and different instruction counts can cause the two runs to reach that limit at different points.
