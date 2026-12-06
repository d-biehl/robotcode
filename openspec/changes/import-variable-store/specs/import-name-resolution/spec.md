# Spec Delta: import-name-resolution

## Purpose

Which variables the analysis of RobotCode resolves the names and arguments of `Library`, `Resource` and `Variables` imports with, in which order and precedence, what happens to a variable whose value fails, and how long it may take, so that imports resolve as in a Robot Framework run.

## ADDED Requirements

### Requirement: An import sees the variables known at its place

The analysis SHALL resolve the name and the arguments of an import with the variables known at that import, as Robot Framework does: the command line variables, the file's own variables, and the variables of the `Resource` and `Variables` imports before it, including those that these import. A variable that only a later import brings SHALL NOT be used.

#### Scenario: A variable that a later import brings
- **WHEN** a suite has `Resource    ${R}/x.resource`, then `Resource    defs.resource`, which defines `${R}`, then `Resource    ${R}/x.resource` again, and `robotcode analyze code` runs
- **THEN** the first import is reported with "Variable '${R}' not found", and the third is found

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

### Requirement: A variable whose value fails

When the value of a variable fails to resolve while an import uses it, the variable SHALL stay unknown to the later imports of the same file, as in Robot Framework, and each import that uses it SHALL be reported.

#### Scenario: The value needs a variable that a later import brings
- **WHEN** a suite has its own `${DIR}    ${OTHER}`, then `Resource    ${DIR}/a.resource`, then `Variables    vars.py`, which defines `${OTHER}`, then `Resource    ${DIR}/b.resource`
- **THEN** both `Resource` imports are reported with "Variable '${DIR}' not found", as `robot` reports them

### Requirement: Time with variables in import paths

With variables in the names of its imports, the analysis of a project SHALL take at most twice as long as with these names written out, also when each file sees thousands of variables, and SHALL report the same diagnostics.

#### Scenario: A project in the manner of #632
- **WHEN** `robotcode analyze code` runs on a generated project of 121 files that import resources and variable files by `Resources/Generated/${CONFIGURATION_NAME}/…`, with the value in `robot.toml`, and on the same project with the path written out
- **THEN** the run with the variable takes at most twice as long, and both report the same diagnostics
