# Tasks

## 1. Pass over an IF in a body that does not run

- [ ] 1.1 Give `StackFrameEntry` (`packages/debugger/src/robotcode/debugger/debugger.py`) a flag for a step that is NOT RUN, set it in `Debugger.start_keyword` on the entry it adds, and extend the early return so that a NOT RUN IF returns too when the entry below it in `full_stack_frames` is NOT RUN (design "A NOT RUN IF is a stop only when the step around it runs"). Verify with a new `tests/robotcode/debugger/test_stepping.py` that runs a suite with the debugger in-process, like `_run` in `test_set_value.py`, steps with `Debugger.next` and records where it stops: with the suite of the issue, a breakpoint on the outer IF and Step Over stop next at the ELSE, not at the nested IF; a breakpoint on the nested IF doesn't stop; from the step before the outer IF, Step Over stops at the outer IF. Verify that the first two fail without the change.

## 2. Verification

- [ ] 2.1 Run `hatch run test:test` and `hatch run lint:all` and verify that both pass.

## Workflow follow-up

- The commit closes #523 with `Fixes #523` and thanks rawsun007 for the analysis.
- A short comment on #523 that thanks rawsun007 and names the IF after a failed step as known and not covered, drafted in `playground/` and posted when the user asks.
