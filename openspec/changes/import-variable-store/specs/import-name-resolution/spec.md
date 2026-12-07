# Spec Delta: import-name-resolution

## Purpose

Which variables the analysis of RobotCode resolves the names and arguments of `Library`, `Resource` and `Variables` imports with, in which order and precedence, what happens to a variable whose value fails, and how long it may take, so that imports resolve as in a Robot Framework run.

## ADDED Requirements

### Requirement: An import sees the variables known at its place

The analysis SHALL resolve the name and the arguments of an import with the variables known at that import, as Robot Framework does: the command line variables, the file's own variables, and the variables of the `Resource` and `Variables` imports before it, including those that these import. A variable that only a later import brings SHALL NOT be used.

#### Scenario: A variable that a later import brings
- **WHEN** a suite has `Resource    ${R}/x.resource`, then `Resource    defs.resource`, which defines `${R}`, then `Resource    ${R}/x.resource` again, and `robotcode analyze code` runs
- **THEN** the first import is reported with "Variable '${R}' not found", and the third is found

#### Scenario: A variable file argument with a variable that doesn't exist
- **WHEN** a suite has `Variables    dyn.py    ${NOPE}`, and no variable `${NOPE}` is known there
- **THEN** the import is reported with "Replacing variables from setting 'Variables' failed: Variable '${NOPE}' not found", as `robot` reports it, and the variables of `dyn.py` aren't known

#### Scenario: A variable of the file that uses an earlier import
- **WHEN** a suite has `Variables    vars.py`, which defines `${OTHER}`, then `Resource    ${DIR}/b.resource`, and its own `${DIR}    ${OTHER}`
- **THEN** `b.resource` is found

### Requirement: Variables with the same name

When several of them define a variable of the same name, the analysis SHALL use the value that Robot Framework uses: a command line variable before the file's own, the file's own before an imported one, and of imported ones the one imported first.

#### Scenario: Two variable files with the same variable
- **WHEN** a suite has `Variables    v1.py` and `Variables    v2.py`, which both define `${X}`, then `Resource    ${X}/k.resource`
- **THEN** the resource is looked up with the value from `v1.py`

#### Scenario: The file's own variable and a variable file
- **WHEN** a suite has `Variables    v1.py`, which defines `${X}`, then `Resource    ${X}/k.resource`, and its own `${X}`
- **THEN** the resource is looked up with the suite's own value

#### Scenario: A name written otherwise in a library argument
- **WHEN** a suite has its own `${HOST}`, then `Resource    r.resource`, which defines `${host}`, then `Library    MyLib.py    ${HOST}`
- **THEN** the library is loaded with the suite's own value

### Requirement: A variable whose value fails

When the value of a variable fails to resolve while an import uses it, the variable SHALL stay unknown to the later imports of the same file, as in Robot Framework, and each import that uses it SHALL be reported, in its name or in its arguments. An import whose file or module isn't found SHALL NOT resolve its arguments, as in Robot Framework.

#### Scenario: The value needs a variable that a later import brings
- **WHEN** a suite has its own `${DIR}    ${OTHER}`, then `Resource    ${DIR}/a.resource`, then `Variables    vars.py`, which defines `${OTHER}`, then `Resource    ${DIR}/b.resource`
- **THEN** both `Resource` imports are reported with "Variable '${DIR}' not found", as `robot` reports them

#### Scenario: A library argument uses the variable
- **WHEN** a suite has its own `${DIR}    ${OTHER}`, then `Resource    ${DIR}/a.resource`, then `Variables    vars.py`, which defines `${OTHER}`, then `Library    MyLib.py    ${DIR}`
- **THEN** both imports are reported with "Variable '${DIR}' not found"

#### Scenario: A variable file argument uses the variable
- **WHEN** a suite has its own `${DIR}    ${OTHER}`, then `Resource    ${DIR}/a.resource`, then `Variables    vars.py`, which defines `${OTHER}`, then `Variables    dyn.py    ${DIR}`
- **THEN** both imports are reported with "Variable '${DIR}' not found"

#### Scenario: The arguments of an import whose file is missing
- **WHEN** a suite has its own `${DIR}    ${OTHER}`, then `Library    missing.py    ${DIR}`, then `Variables    vars.py`, which defines `${OTHER}`, then `Resource    ${DIR}/k.resource`
- **THEN** only the `Library` import is reported, and `k.resource` is found

### Requirement: A variable whose value the analysis doesn't know

When the name or an argument of an import uses a variable whose value the analysis doesn't know, such as a list, a dictionary or another object from a variable file, the analysis SHALL report a warning that names the variable instead of reporting it as not found, and SHALL NOT use a later variable of the same name instead.

#### Scenario: A list from a variable file in an import path
- **WHEN** a suite has `Variables    vars.py`, which defines `X = ['a']`, then `Resource    ${X}/k.resource`
- **THEN** the import is reported with the warning `VariableValueUnknown`, which names `${X}`

#### Scenario: A later variable of the same name
- **WHEN** a suite has `Variables    vars.py`, which defines `X = ['a']`, then `Resource    defs.resource`, which defines `${X}`, then `Resource    ${X}/k.resource`
- **THEN** the import is reported with the warning `VariableValueUnknown`

### Requirement: Time with variables in import paths

With variables in the names of its imports, the analysis of a project SHALL take at most twice as long as with these names written out, also when each file sees thousands of variables, and SHALL report the same diagnostics.

#### Scenario: A project in the manner of #632
- **WHEN** `robotcode analyze code` runs on a generated project of 121 files that import resources and variable files by `Resources/Generated/${CONFIGURATION_NAME}/…`, with the value in `robot.toml`, and on the same project with the path written out
- **THEN** the run with the variable takes at most twice as long, and both report the same diagnostics
