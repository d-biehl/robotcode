# Spec Delta

## ADDED Requirements

### Requirement: Discovery in a module with a WSL interpreter

For a module whose interpreter is a WSL interpreter, the module's test discovery SHALL run inside the interpreter's distribution, and the discovered tests, tasks and suites SHALL get their run markers in the module's files as with a local interpreter, for a module inside the distribution and for a module on a Windows drive. Discovery SHALL use the unsaved content of open Robot files, as it does with a local interpreter.

#### Scenario: Run markers in a module inside WSL

- **WHEN** a project inside the distribution "Ubuntu" whose one module has a WSL interpreter, with three tests in `tests/sample.robot`, is opened
- **THEN** discovery runs inside "Ubuntu", and the three tests and the suite get run markers in the gutter of `tests/sample.robot`

#### Scenario: Unsaved test

- **WHEN** the user adds a test to an open suite of that module without saving the file
- **THEN** after the next discovery the new test has a run marker

#### Scenario: Module on a Windows drive

- **WHEN** a project in `C:\work\robot-project` whose one module has a WSL interpreter is opened
- **THEN** the tests of its suites get run markers in the gutter

#### Scenario: Modules with local and WSL interpreters

- **WHEN** the module `a` uses a local interpreter and the module `b` a WSL interpreter, and both contain suites
- **THEN** the discovery of `a` runs on Windows, the discovery of `b` inside the distribution, and the tests of both modules get run markers
