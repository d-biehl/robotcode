# Design

## Context

See proposal.md for the problem. Facts, checked on 2026-12-08 with Robot Framework 5.0.1 and 7.5.1:

- `Debugger.start_keyword` (`packages/debugger/src/robotcode/debugger/debugger.py:1278`) adds a stack frame entry for every step and then returns for steps that don't run, except IFs: `if status == "NOT RUN" and type != "IF": return`. The exception is deliberate: Robot Framework reports the branch of an IF whose condition is false as NOT RUN too, and without it stepping would jump over the IF line.
- Listener v2 reports the branches of an IF structure (`IF`, `ELSE IF`, `ELSE`), not the structure itself, and it reports everything inside a body that doesn't run as NOT RUN already at the start, an IF included. For the example of the issue it sends: `IF ${has_token}` NOT RUN, inside it `Log` NOT RUN and `IF True` NOT RUN, then `ELSE` NOT SET. So the nested IF passes the check and the debugger stops there: while stepping, and at a line breakpoint on it. Reproduced with the debugger in-process: a breakpoint on the outer IF and Step Over stop at the nested IF (line 17) instead of the ELSE (line 20); a breakpoint on the nested IF stops.
- `start_keyword` pushes each step onto `full_stack_frames` (always, also for steps without a source), and `end_keyword` pops it, so at the start of a step the entry below it is the step around it. Every step inside a step that is NOT RUN is NOT RUN as well.
- `robotcode robot-debug` has its own controller: its logger also gets the IF structure, it stops there and never at a NOT RUN step (`executed` flag in `_debug/controller.py`), so it is not affected.
- rawsun007 analysed the cause in the issue (comment of 2026-10-02) and proposed stopping at a NOT RUN IF only when no step around it is NOT RUN.

## Goals / Non-Goals

**Goals:**
- The debugger passes over an IF inside a body that doesn't run, while stepping and at a line breakpoint.
- An IF whose condition is false stays a stop.

**Non-Goals:**
- An IF that follows a failed step in a test: Robot Framework reports it as NOT RUN with the running test around it, which listener v2 can't tell from an IF whose condition is false, so stepping still stops at it. Telling them apart needs the IF events of listener v3, which exist from Robot Framework 7.0 on; that is a change of its own if it is wanted.
- `robotcode robot-debug`.

## Decisions

### A NOT RUN IF is a stop only when the step around it runs

`StackFrameEntry` gets a flag that says whether its step is NOT RUN; `start_keyword` sets it on the entry it adds. The early return then covers an IF too when the entry below it in `full_stack_frames`, the step around it, is NOT RUN. The direct parent is enough, since everything inside a step that doesn't run doesn't run either.

Checked with the rule patched in at run time on Robot Framework 5.0.1 and 7.5.1: from the breakpoint on the outer IF, Step Over stops at the ELSE (20) and its `Log` (21); a breakpoint on the nested IF doesn't stop; from the step before the outer IF, Step Over stops at the outer IF (15).

Alternatives considered:
- A counter of NOT RUN steps, increased in `start_keyword` and decreased in `end_keyword` (rawsun007's suggestion): the same result, but it relies on a step that starts NOT RUN also ending NOT RUN; the flag lives on the stack the debugger keeps anyway and can't get out of step.
- Stopping at the IF structure instead of its first branch, as `robot-debug` does: listener v2 doesn't report the structure.

### The commit and the issue thank rawsun007

The fix follows rawsun007's analysis; the commit message and the closing comment on #523 say so.

## Risks / Trade-offs

- [The IF after a failed step still stops] → named as a non-goal above; the issue's case and a breakpoint inside a branch that doesn't run are fixed.
