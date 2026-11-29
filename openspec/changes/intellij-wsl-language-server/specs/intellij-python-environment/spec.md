# Spec Delta

## ADDED Requirements

### Requirement: WSL interpreters are checked inside their distribution

When the interpreter a module uses is a WSL interpreter of PyCharm on Windows, also a Python inside a WSL distribution that was added as a local interpreter, the plugin SHALL check it by running it inside its WSL distribution, never as a process on the Windows side, with the same minimum versions, time limit and handling of a failed check as for a local interpreter.

#### Scenario: Usable WSL interpreter

- **WHEN** the project's interpreter is a WSL interpreter with Python 3.12 and Robot Framework 7 in the distribution "Ubuntu", and a Robot file of the project is opened
- **THEN** the check runs inside "Ubuntu", finds the interpreter usable, and the language server starts

#### Scenario: WSL Python added as a local interpreter

- **WHEN** in PyCharm 2026.3 the project's interpreter was added with "Add Local Interpreter" as `\\wsl.localhost\Ubuntu\usr\bin\python3`, with Python 3.12 and Robot Framework 7, and a Robot file of the project is opened
- **THEN** the check runs inside "Ubuntu", finds the interpreter usable, and the language server starts inside the distribution

#### Scenario: Old Python inside WSL

- **WHEN** the project's WSL interpreter is Python 3.9
- **THEN** the banner says that Python 3.9 is older than 3.10 and names the requirement, as for a local interpreter

### Requirement: What is verified and copied before a WSL interpreter runs

Before it runs a WSL interpreter, the plugin SHALL verify that the interpreter's distribution is installed. The check SHALL then copy RobotCode's bundled files into the distribution once per plugin version, and SHALL remove the copies of other versions.

#### Scenario: Distribution no longer installed

- **WHEN** the project's WSL interpreter belongs to a distribution that has been uninstalled
- **THEN** the banner says that the interpreter's WSL distribution is not installed, and the interpreter is not started

#### Scenario: Copy cannot be made

- **WHEN** no copy of the plugin's version exists in the distribution, and the user's cache folder there cannot be written
- **THEN** the banner says that RobotCode cannot copy its bundled files into the distribution and that WSL must mount the Windows drives, and no robotcode process starts for the project

#### Scenario: Second start with the same version

- **WHEN** the project with a WSL interpreter is opened again with the same plugin version
- **THEN** the check copies no file, and the language server starts within a few seconds

#### Scenario: Plugin update

- **WHEN** the plugin was updated and the project with a WSL interpreter is opened
- **THEN** the distribution holds a copy of the new version's bundled files, and the copy of the old version is removed

### Requirement: A module's folder must be reachable from its WSL distribution

For a module with a WSL interpreter, the plugin SHALL verify, without running a process, that the module's folder can be reached from the interpreter's distribution. A module whose folder cannot be reached SHALL get no language server and no discovery; the other modules with the same interpreter SHALL keep theirs.

#### Scenario: Module in another distribution

- **WHEN** the modules `a` and `b` use the same WSL interpreter of the distribution "Ubuntu", `a` lies in "Ubuntu" and `b` in the distribution "Debian"
- **THEN** the banner on the Robot files of `b` says that the folder of the module `b` cannot be reached from the interpreter's distribution, no robotcode process starts for `b`, and `a` gets its language server and its run markers

### Requirement: Every robotcode process of a module with a WSL interpreter runs inside the distribution

For a module whose interpreter is a WSL interpreter, every robotcode process the plugin starts for the module, other than Run and Debug, SHALL run inside the interpreter's distribution, as the distribution's default user, with the copy of the bundled robotcode and the module's folder as working directory. Environment variables of the IDE's Windows environment SHALL NOT be passed on to these processes, and output of the distribution's shell startup files SHALL NOT reach them.

#### Scenario: No robotcode process on Windows

- **WHEN** a project whose one module has a WSL interpreter is opened and the language server and discovery have started
- **THEN** the language server and discovery processes run inside the distribution, and no robotcode process runs on the Windows side

#### Scenario: Configuration in the distribution's home folder

- **WHEN** the user's `~/.config/robotcode/robot.toml` inside the distribution sets `default-profiles` to a profile that sets a variable, and a suite of the module uses that variable
- **THEN** the language server reports no error for the variable

#### Scenario: Shell startup file that prints

- **WHEN** the user's shell startup files inside the distribution print a line
- **THEN** the language server and discovery still start and work

### Requirement: WSL problems are results of their own

The check SHALL also tell these results apart, and both the banner on Robot files and the error of the profile list SHALL name the one that applies together with the requirement "Python 3.10 or newer with Robot Framework 5.0 or newer": the WSL distribution of a WSL interpreter is not installed; RobotCode's bundled files cannot be copied into the WSL distribution; a module's folder cannot be reached from the WSL distribution of its interpreter.

#### Scenario: Profile list with an uninstalled distribution

- **WHEN** the project's WSL interpreter belongs to a distribution that is not installed, and the user chooses Tools | RobotCode | Select Configuration Profiles...
- **THEN** the error says that the interpreter's WSL distribution is not installed and names the requirement

## MODIFIED Requirements

### Requirement: Remote interpreters are a result of their own

The check SHALL also tell apart, as a result of its own, that the interpreter is a remote one other than a WSL interpreter, such as Docker or SSH, which RobotCode does not support yet; both the banner on Robot files and the error of a run SHALL name it together with the requirement "Python 3.10 or newer with Robot Framework 5.0 or newer". PyCharm without a Pro subscription does not count remote interpreters as Python interpreters, so there the result SHALL be that no interpreter is configured.

#### Scenario: Run with an SSH interpreter

- **WHEN** the project's interpreter is an SSH interpreter and the user starts a run
- **THEN** the error of the run says that RobotCode does not support remote interpreters yet and names the requirement

### Requirement: Remote interpreters are recognized without running them

The plugin SHALL recognize a remote interpreter, including a WSL interpreter, without running a local process, also when a file with the interpreter's path exists on the local machine.

#### Scenario: Remote interpreter

- **WHEN** the project's interpreter is a Docker or SSH interpreter whose path, such as `/usr/bin/python3`, also exists on the local machine
- **THEN** the banner says that RobotCode does not support remote interpreters yet, and no process runs with that path

#### Scenario: WSL interpreter whose path exists on Windows

- **WHEN** the project's interpreter is a WSL interpreter whose path, such as `/usr/bin/python3`, also exists on the Windows side
- **THEN** the interpreter is checked inside its distribution, and no process runs with that path on the Windows side
