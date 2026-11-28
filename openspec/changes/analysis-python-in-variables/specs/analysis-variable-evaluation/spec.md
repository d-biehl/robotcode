# Spec Delta: analysis-variable-evaluation

## Purpose

What the analysis of RobotCode evaluates when it resolves Robot Framework variables, the setting that allows inline Python and the extended variable syntax, and how a name that needs them is reported.

## ADDED Requirements

### Requirement: Python in variables is not evaluated by default

When the analysis resolves variables, for the names and arguments of imports, the hover over a variable, the Documentation code action, `robotcode doc` and the loading of libraries and variable files, it SHALL NOT evaluate inline Python (`${{ … }}`) or the extended variable syntax (`${var.attr}`, `${var.method()}`), unless `evaluate-python-in-variables` allows it. All other variables SHALL resolve as before.

#### Scenario: An unused variable with inline Python
- **WHEN** a suite has `${UNUSED}    ${{ … }}` in `*** Variables ***`, where the expression writes a file, and `robotcode analyze code` runs
- **THEN** the file is not written

#### Scenario: An unused variable with the extended syntax
- **WHEN** a suite has `${UNUSED}    ${EMPTY.join(…)}` in `*** Variables ***`, where the expression in the parentheses writes a file, and `robotcode analyze code` runs
- **THEN** the file is not written

#### Scenario: A variable in an import path
- **WHEN** a suite has `Resource    ${DIR}/k.resource`, where `${DIR}` is set in `robot.toml`
- **THEN** the resource is found and its keywords are known, as before

### Requirement: A name that needs Python is reported

While `evaluate-python-in-variables` is off, an import whose name needs inline Python or the extended variable syntax SHALL be reported at the import as a warning with the code `VariableNeedsPythonEvaluation` and a message that names `evaluate-python-in-variables`. An argument of an import that needs it SHALL stay as written. The hover over a variable whose value needs it SHALL show no value.

#### Scenario: An import with inline Python
- **WHEN** a suite has `Resource    ${{ "sub" }}/k.resource` and `robotcode analyze code` runs
- **THEN** the import is reported as a warning with the code `VariableNeedsPythonEvaluation`, and the message names `evaluate-python-in-variables`

#### Scenario: Hover over a variable with inline Python
- **WHEN** the mouse rests on `${X}`, whose value in `*** Variables ***` is `${{ 1 + 1 }}`
- **THEN** the hover shows no value for `${X}`

### Requirement: The setting allows the evaluation

`evaluate-python-in-variables = true` in `[tool.robotcode-analyze]` of `robot.toml`, or the editor setting `robotcode.analysis.robot.evaluatePythonInVariables`, SHALL let the analysis evaluate inline Python and the extended variable syntax as before. A value set in the editor SHALL override the one in `robot.toml`. Without either, the evaluation SHALL be off.

#### Scenario: On in robot.toml
- **WHEN** `robot.toml` sets `evaluate-python-in-variables = true` and a suite has `Resource    ${{ "sub" }}/k.resource`
- **THEN** the resource is found and its keywords are known, and the import is not reported

#### Scenario: The editor setting overrides robot.toml
- **WHEN** `robot.toml` sets `evaluate-python-in-variables = true` and the editor setting is `false`
- **THEN** the language server reports `Resource    ${{ "sub" }}/k.resource` with the code `VariableNeedsPythonEvaluation`

### Requirement: Running is not affected

`robotcode robot`, the REPL and the debugger SHALL evaluate inline Python and the extended variable syntax as Robot Framework does, whatever `evaluate-python-in-variables` says.

#### Scenario: A test with inline Python
- **WHEN** a test logs `${{ 1 + 1 }}` and runs with `robotcode robot`, while `evaluate-python-in-variables` is off
- **THEN** it logs `2`, as `robot` does
