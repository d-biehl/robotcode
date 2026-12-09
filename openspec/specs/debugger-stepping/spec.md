# debugger-stepping Specification

## Purpose

Defines where the RobotCode debugger stops while a debug client, such as VS Code or the IntelliJ plugin, steps through a Robot Framework run or the run reaches a line breakpoint, and which steps the debugger passes over.

## Requirements

### Requirement: No stop in a body that does not run

The debugger SHALL NOT stop at a step inside a branch, loop or other body that Robot Framework does not run, neither while stepping nor at a line breakpoint. This SHALL hold for every kind of step, an IF included.

#### Scenario: Step over an IF whose branch holds another IF

- **WHEN** the run is paused at `IF    ${False}`, its branch holds `Log    unreachable` and a nested `IF    True`, the IF has an `ELSE`, and the user steps over
- **THEN** the debugger next stops at the `ELSE`, not at the nested `IF    True`

#### Scenario: Line breakpoint on an IF in a branch that does not run

- **WHEN** a line breakpoint is set on the nested `IF    True` inside the branch of `IF    ${False}`
- **THEN** the run does not stop there

### Requirement: Stop at an IF whose condition is false

While stepping, the debugger SHALL stop at an IF whose condition Robot Framework evaluates, also when the condition is false, so that stepping does not jump over the IF line.

#### Scenario: Step over to an IF whose condition is false

- **WHEN** the run is paused at the step before `IF    ${False}` and the user steps over
- **THEN** the debugger stops at the `IF    ${False}` line
