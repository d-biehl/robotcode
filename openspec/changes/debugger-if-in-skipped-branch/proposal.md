# Proposal

## Why

When a run is stepped in VS Code or PyCharm, the RobotCode debugger stops at an IF inside a branch that doesn't run (#523): with a breakpoint on an IF whose condition is false, Step Over stops at a nested IF in that branch, although nothing in the branch runs, instead of going on to the ELSE. A line breakpoint on such a nested IF stops too. The stop shows a line that never runs and confuses where the run is. rawsun007 traced it to the debugger's check for steps that don't run (issue comment of 2026-10-02).

## What Changes

- The debugger no longer stops at an IF inside a branch, loop or other body that doesn't run, neither while stepping nor at a line breakpoint.
- Unchanged: stepping still stops at an IF whose condition is false, so the IF line isn't skipped, and at steps that run.
- Unchanged: `robotcode robot-debug`, which already stops at the IF structure and never at steps that don't run.

## Capabilities

### New Capabilities

- `debugger-stepping`: where the RobotCode debugger stops while a run is stepped or reaches a line breakpoint, and which steps it passes over.

### Modified Capabilities

_None._

## Impact

- `packages/debugger/src/robotcode/debugger/debugger.py`: `Debugger.start_keyword` and the stack frame entries it keeps.
- A new test under `tests/robotcode/debugger/`.
- No change to the clients, the docs or `robotcode robot-debug`.
