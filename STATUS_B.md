# Part B status

## Done

Session 0 defines the AST inputs, TAC instructions and shared operator semantics and reserves the Part B entry points.

Session B1 implements deterministic AST lowering and TAC text parsing on `part-b-device-2`. `running.ml` lowers to the seven instructions specified in the contract. `pytest -q` passed all 217 tests, including hand-built AST tests, TAC parser tests and integration coverage for all four runnable examples.

Session B2 implements the TAC interpreter and the optimizer equivalence test helpers. `pytest -q` passed all 247 tests, including branch paths, the loop sum, runtime errors and matching or mismatching outcomes from a fake optimizer.

Session B3 implements constant folding, constant propagation and algebraic simplification. The driver accumulates per-pass change counts and stops after an unchanged round or 20 rounds. All 286 tests passed, including 13 paired TAC cases checked against the interpreter. All four runnable examples still print their saved expected output.

## Next

In B4, implement the `branches` and `dead_code` passes. Their B3 tests document the current pass-through behavior. Keep runtime errors observable when removing unused results.

## Notes for the other side

Part A can import the shared operator helpers for constant conditions. The interpreter uses the same helpers and counts each executed TAC instruction, including labels, toward its step limit.

The generator accepts `Program` trees from Part A and handles lowering without requiring expression type annotations. `parse_tac` accepts the formatter's instruction layout and reports malformed lines by their physical line number.

Use `tests.equivalence.run_source` to execute source through parsing and TAC generation. `assert_equivalent` checks printed lines or the exact runtime error type and accepts an optional optimizer function for tests.

B3 counts each rewritten instruction once per pass, even when both operands change. Propagation forgets constants at labels and jumps, including conditional jumps. Simplification keeps an eager operand read if a control-flow path can reach it before the name is assigned.

## Contract change request

Give unary minus on a nonnegative integer literal a distinct text spelling, such as `x = - 5`. The current formatter emits `x = -5` for both `Assign("x", Const(-5))` and `UnOp("x", "-", Const(5))`. Session B1 parses that spelling as a signed literal.
