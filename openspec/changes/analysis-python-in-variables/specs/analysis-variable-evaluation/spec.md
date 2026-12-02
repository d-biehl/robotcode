# Spec Delta: analysis-variable-evaluation

## Purpose

What the analysis of RobotCode evaluates when it resolves Robot Framework variables, the capability `python-evaluation` that allows inline Python and the extended variable syntax in the settings and in `# robotcode:` comments, and how a name or argument that needs it is reported.

## ADDED Requirements

### Requirement: Python in variables is evaluated only where allowed

When the analysis resolves variables, for the names and arguments of imports, the hover over a variable, the Documentation code action and the loading of libraries and variable files, it SHALL evaluate inline Python (`${{ … }}`) and the extended variable syntax (`${var.attr}`, `${var.method()}`) only where `python-evaluation` is allowed, which by default is nowhere. All other variables SHALL resolve as before.

#### Scenario: An unused variable with inline Python
- **WHEN** a suite has `${UNUSED}    ${{ … }}` in `*** Variables ***`, where the expression writes a file, and `robotcode analyze code` runs
- **THEN** the file is not written

#### Scenario: An unused variable with the extended syntax
- **WHEN** a suite has `${UNUSED}    ${EMPTY.join(…)}` in `*** Variables ***`, where the expression in the parentheses writes a file, and `robotcode analyze code` runs
- **THEN** the file is not written

#### Scenario: A variable in an import path
- **WHEN** a suite has `Resource    ${DIR}/k.resource`, where `${DIR}` is set in `robot.toml`
- **THEN** the resource is found and its keywords are known, as before

### Requirement: A name or argument that needs Python is reported

An import whose name or argument needs inline Python or the extended variable syntax where `python-evaluation` isn't allowed SHALL be reported at the import as a warning with the code `VariableNeedsPythonEvaluation`, whose message names `allow[python-evaluation]` and `[tool.robotcode-analyze.capabilities]`. The hover over a variable whose value needs it SHALL show no value.

#### Scenario: An import name with inline Python
- **WHEN** a suite has `Resource    ${{ "sub" }}/k.resource` and `robotcode analyze code` runs
- **THEN** the import is reported as a warning with the code `VariableNeedsPythonEvaluation`, and the message names `allow[python-evaluation]`

#### Scenario: An import argument with inline Python
- **WHEN** a suite has `Library    MyLibrary    ${{ 1 + 1 }}` and `robotcode analyze code` runs
- **THEN** the import is reported as a warning with the code `VariableNeedsPythonEvaluation`

#### Scenario: Hover over a variable with inline Python
- **WHEN** the mouse rests on `${X}`, whose value in `*** Variables ***` is `${{ 1 + 1 }}`
- **THEN** the hover shows no value for `${X}`

### Requirement: The capabilities setting

`python-evaluation = "allow"` in `[tool.robotcode-analyze.capabilities]` of `robot.toml`, or the entry `python-evaluation` of the editor setting `robotcode.analysis.capabilities`, SHALL allow the evaluation wherever no comment denies it, and `"deny"` SHALL deny it wherever no comment allows it. An editor entry SHALL override the `robot.toml` entry of the same name. Without either, `python-evaluation` SHALL be denied.

#### Scenario: Allowed in robot.toml
- **WHEN** `robot.toml` has `python-evaluation = "allow"` in `[tool.robotcode-analyze.capabilities]` and a suite has `Resource    ${{ "sub" }}/k.resource`
- **THEN** the resource is found and its keywords are known, and the import is not reported

#### Scenario: The editor setting overrides robot.toml
- **WHEN** `robot.toml` allows `python-evaluation` and the editor setting `robotcode.analysis.capabilities` has `"python-evaluation": "deny"`
- **THEN** the language server reports `Resource    ${{ "sub" }}/k.resource` with the code `VariableNeedsPythonEvaluation`

### Requirement: Comments allow or deny in place

`# robotcode: allow[python-evaluation]` and `# robotcode: deny[python-evaluation]` SHALL allow or deny the evaluation over the setting, for the scope of the comment as for the other `# robotcode:` comments. They SHALL count for the Python on their line, as for diagnostics, also in a statement over several lines: the line of an import's name or argument, of a part of a variable's value, or of the use of the extended syntax. A name in `allow` or `deny` that is no capability SHALL get a hint.

#### Scenario: Allowed at an import
- **WHEN** `python-evaluation` is denied and a suite has `Resource    ${{ "sub" }}/k.resource    # robotcode: allow[python-evaluation]`
- **THEN** the resource is found and its keywords are known, and the import is not reported

#### Scenario: Allowed at the definition of a variable
- **WHEN** `python-evaluation` is denied, a resource has `${DIR}    ${{ "sub" }}    # robotcode: allow[python-evaluation]` in `*** Variables ***`, and a suite imports that resource and then `Resource    ${DIR}/k.resource`
- **THEN** `k.resource` is found and its keywords are known

#### Scenario: A comment on another line than the argument
- **WHEN** `python-evaluation` is denied and a suite has `Library    MyLibrary    # robotcode: allow[python-evaluation]`, continued by `...    ${{ 1 + 1 }}` on the next line
- **THEN** the import is reported with the code `VariableNeedsPythonEvaluation`, as the comment is on another line than the argument

#### Scenario: Denied for the rest of a file
- **WHEN** `robot.toml` allows `python-evaluation`, and a suite starts with `# robotcode: deny[python-evaluation]` in the first column, followed by `Resource    ${{ "sub" }}/k.resource`
- **THEN** the import is reported with the code `VariableNeedsPythonEvaluation`

#### Scenario: A name that is no capability
- **WHEN** a suite has `# robotcode: allow[KeywordNotFound]`
- **THEN** the comment gets a hint that `KeywordNotFound` is no capability

### Requirement: Running is not affected

`robotcode robot`, the REPL, the debugger and `robotcode doc`, which resolves only its target and arguments from the command line, SHALL evaluate inline Python and the extended variable syntax as Robot Framework does, whatever the capabilities setting or the comments say.

#### Scenario: A test with inline Python
- **WHEN** a test logs `${{ 1 + 1 }}` and runs with `robotcode robot`, while `python-evaluation` is denied
- **THEN** it logs `2`, as `robot` does

#### Scenario: A documentation target with inline Python
- **WHEN** `robotcode doc lib '${{ "Collections" }}'` runs, while `python-evaluation` is denied
- **THEN** it shows the documentation of the library `Collections`
