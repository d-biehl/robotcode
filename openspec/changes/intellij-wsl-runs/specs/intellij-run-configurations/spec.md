# Spec Delta

## ADDED Requirements

### Requirement: Runs inside the WSL distribution

A run whose interpreter is a WSL interpreter, added "On WSL" or, from PyCharm 2026.3 on, a WSL Python added as a local interpreter, SHALL start the distribution's copy of RobotCode's bundled robotcode inside the interpreter's distribution through PyCharm's start of that interpreter, without requiring robotcode to be installed there. Every path that the run passes to robotcode, such as the files of a "Files and folders" target, SHALL be the path of the same file inside the distribution.

#### Scenario: Gutter run of one test

- **WHEN** a module inside the distribution "Ubuntu" uses a WSL interpreter and the user runs "First Test Passes" from the gutter
- **THEN** the robot process runs inside "Ubuntu", only that test runs, and the Run tool window shows its result

#### Scenario: Files and folders target

- **WHEN** the target is "Files and folders" with `tests/other.robot` and the user runs the configuration with a WSL interpreter
- **THEN** robotcode receives the path of `tests/other.robot` inside the distribution, and only its tests run

#### Scenario: Module on a Windows drive

- **WHEN** a module in `C:\work\robot-project` uses a WSL interpreter and the user runs a suite from the gutter
- **THEN** the robot process runs inside the distribution with the module's folder below the distribution's mount folder as working directory, and the suite's tests run

#### Scenario: Environment variable

- **WHEN** a configuration with a WSL interpreter sets the environment variable `FOO=bar` and runs a test that executes `Log    %{FOO}`
- **THEN** the log of the run contains `bar`

#### Scenario: WSL Python added as a local interpreter

- **WHEN** in PyCharm 2026.3 a configuration's interpreter is `\\wsl.localhost\Ubuntu\usr\bin\python3`, added with "Add Local Interpreter", and the user runs a test from the gutter, once in a module inside "Ubuntu" and once in a module on `C:`
- **THEN** both times the robot process runs inside "Ubuntu", and the Run tool window shows the test's result

### Requirement: A WSL run needs a working directory that the distribution can reach

A run with a WSL interpreter whose working directory cannot be reached from the interpreter's distribution SHALL NOT start a process, and its error SHALL say that the working directory cannot be reached from the interpreter's distribution.

#### Scenario: Working directory in another distribution

- **WHEN** a configuration with a WSL interpreter of the distribution "Ubuntu" has `\\wsl.localhost\Debian\home\u\p` as working directory and the user runs it
- **THEN** no process starts, and the error of the run says that its working directory cannot be reached from the interpreter's distribution

### Requirement: Debugger connection of a WSL run

For an interpreter added "On WSL", the connection between the debugger of a run and the IDE SHALL be forwarded by PyCharm, SHALL NOT need a firewall rule and SHALL work in every networking mode of WSL. For a WSL Python added as a local interpreter, the connection SHALL go through WSL's localhost forwarding, and a run that cannot connect SHALL say that it needs that forwarding. Inside the distribution, the debugger SHALL listen on the loopback address only.

#### Scenario: Mirrored networking

- **WHEN** WSL runs in mirrored networking mode and the user debugs a test with a WSL interpreter
- **THEN** the debugger connects and the session starts as in WSL's default networking mode

#### Scenario: Localhost forwarding switched off

- **WHEN** WSL's localhost forwarding is switched off and the user debugs a test with a WSL Python added as a local interpreter
- **THEN** the run ends with a console message that the debugger could not be reached and that it needs WSL's localhost forwarding

## MODIFIED Requirements

### Requirement: Runs with remote interpreters

A run whose interpreter is a WSL interpreter SHALL run inside the interpreter's distribution. A run whose interpreter is another remote one, such as Docker or SSH, SHALL NOT start a process and SHALL report that Robot Framework runs with remote interpreters are not supported yet. The editor of the run configuration SHALL show this as an error before the configuration is run.

#### Scenario: Remote interpreter

- **WHEN** a configuration's interpreter is a Docker or SSH interpreter and the user runs it
- **THEN** no process starts, and the user sees that Robot Framework runs with remote interpreters are not supported yet

#### Scenario: Remote interpreter in the editor

- **WHEN** a configuration's interpreter is a Docker or SSH interpreter and the user opens the configuration in the editor
- **THEN** the editor shows the error that Robot Framework runs with remote interpreters are not supported yet, before the configuration is run

#### Scenario: WSL interpreter

- **WHEN** a configuration's interpreter is a WSL interpreter and the user runs it
- **THEN** the run starts inside the interpreter's distribution, and the Run tool window shows the results

#### Scenario: Usable WSL interpreter

- **WHEN** a configuration's interpreter is a WSL interpreter that the environment check found usable and the user opens the configuration in the editor
- **THEN** the editor shows no error about the interpreter, and the configuration can be started
