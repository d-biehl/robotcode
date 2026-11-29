# intellij-python-environment Specification

## Purpose

Defines which Python interpreter the IntelliJ plugin uses for RobotCode, which interpreters it accepts, how and when it checks them, and what it tells the user about an interpreter it cannot use.

## Requirements

### Requirement: Minimum Python and Robot Framework versions

The plugin SHALL start the language server, run test discovery and start runs only with a Python interpreter of version 3.10 or newer that has Robot Framework 5.0 or newer installed. Every message about an interpreter that does not meet this, in the editor and in the error of a run, SHALL name the requirement "Python 3.10 or newer with Robot Framework 5.0 or newer".

#### Scenario: Python 3.9

- **WHEN** the project's interpreter is Python 3.9 with Robot Framework installed, and a Robot file is opened
- **THEN** no language server starts, and the editor shows a message that the interpreter is older than Python 3.10 and that RobotCode needs Python 3.10 or newer with Robot Framework 5.0 or newer

#### Scenario: Python 3.10 with Robot Framework

- **WHEN** the project's interpreter is Python 3.10 with Robot Framework 7 installed
- **THEN** the language server starts

#### Scenario: Robot Framework missing

- **WHEN** the project's interpreter is Python 3.12 without Robot Framework, and a Robot file is opened
- **THEN** no language server starts, and the editor shows a message that names Python 3.10 or newer with Robot Framework 5.0 or newer as the requirement

#### Scenario: Run with an unsupported interpreter

- **WHEN** a Robot Framework run configuration is started while the project's interpreter is Python 3.9
- **THEN** no robot process starts, and the error of the run names Python 3.10 or newer with Robot Framework 5.0 or newer as the requirement

### Requirement: The environment check runs in the background

The plugin SHALL check the interpreter in a background process that takes at most 30 seconds. Opening and editing files, the editor banner, the status bar, applying settings and starting the language server SHALL NOT wait for the check. While no result exists, the language server and test discovery SHALL NOT start; they SHALL start as soon as the check finds the interpreter usable.

#### Scenario: Slow interpreter

- **WHEN** the project's interpreter needs 35 seconds to answer and a Robot file is opened
- **THEN** the IDE stays responsive meanwhile, and after 30 seconds the editor shows that the check of the interpreter timed out

#### Scenario: Usable interpreter

- **WHEN** a project with Robot Framework files is opened and the check finds the interpreter usable
- **THEN** the language server and test discovery start without further action

### Requirement: A separate result for each problem

The check SHALL tell these results apart, and both the banner on Robot files and the error of a run SHALL name the one that applies together with the requirement "Python 3.10 or newer with Robot Framework 5.0 or newer":

- no Python interpreter is configured;
- the interpreter's path does not exist;
- the Python is older than 3.10, with the detected version;
- Robot Framework is not installed;
- Robot Framework is older than 5.0, with the detected version;
- the check failed or timed out.

#### Scenario: Old Robot Framework

- **WHEN** the project's interpreter has Robot Framework 4.1 installed and a Robot file is opened
- **THEN** no language server starts, and the banner says that Robot Framework 4.1 is older than 5.0 and names the requirement

#### Scenario: Robot Framework missing

- **WHEN** the project's interpreter is Python 3.12 without Robot Framework and a Robot file is opened
- **THEN** the banner says that Robot Framework is not installed in the interpreter and names the requirement

#### Scenario: Old Python

- **WHEN** the project's interpreter is Python 3.9 and a Robot file is opened
- **THEN** the banner says that Python 3.9 is older than 3.10 and names the requirement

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

### Requirement: A failed check is not a result

When the check process cannot be started, exits with an error, prints something unexpected or times out, the plugin SHALL NOT treat this as a result about the interpreter. It SHALL show that the check failed, SHALL write the command line, the exit code and the output of the check to idea.log as a warning, and SHALL check again on the next trigger: a restart of the language server, a change of the interpreter or of its SDK, or the start of a run.

#### Scenario: Timeout and retry

- **WHEN** the first check timed out, and the user chooses Restart RobotCode Language Server after the interpreter answers normally again
- **THEN** the plugin checks again and the language server starts

#### Scenario: Log entry

- **WHEN** a check times out
- **THEN** idea.log contains a warning with the command line of the check, and no "IDE error occurred" notification appears

### Requirement: Only a trigger starts a new check

Only a trigger SHALL start a new check of the interpreter, so that a failing check does not run again and again on its own.

#### Scenario: No trigger after a failed check

- **WHEN** a check failed and neither the language server restarts, nor the interpreter or its SDK changes, nor a run starts
- **THEN** no new check runs

### Requirement: Check again only when the interpreter changes

The plugin SHALL check the interpreter again, and restart the language server and test discovery, only when the interpreter RobotCode uses changes: another SDK is chosen, the path of the SDK changes, or the project SDK changes for modules that inherit it. While the interpreter is usable, a refresh of the SDK's paths, a change of excluded folders or a change of an SDK that RobotCode does not use SHALL NOT start a check or a restart.

#### Scenario: Switching the interpreter

- **WHEN** the user switches the project to another Python SDK with the interpreter widget in the status bar
- **THEN** the plugin checks the new interpreter once and restarts the language server once

#### Scenario: Project SDK inherited by a module

- **WHEN** in IntelliJ IDEA with the Python plugin the module inherits the project SDK and the user changes the project SDK
- **THEN** the plugin checks the new interpreter and restarts the language server with it

#### Scenario: Unrelated changes

- **WHEN** the paths of the usable SDK are refreshed, or a folder is excluded from the project
- **THEN** no check runs and the language server is not restarted

#### Scenario: Interpreter change after a failed start

- **WHEN** a start of the language server failed and the user switches the project to another usable interpreter
- **THEN** the plugin checks the new interpreter and starts the language server

### Requirement: An unusable interpreter is checked again when its SDK changes

While the interpreter is not usable, a change of its SDK, such as the refresh of its paths after packages were installed, SHALL start a new check.

#### Scenario: Packages installed into an unusable interpreter

- **WHEN** the banner says that Robot Framework is not installed, Robot Framework is then installed into the interpreter, and the paths of its SDK are refreshed
- **THEN** the plugin checks again, the banner disappears and the language server starts

### Requirement: The banner follows the result

The banner on Robot files SHALL appear, change or disappear as soon as the result changes, without reopening the file.

#### Scenario: Result arrives after the file was opened

- **WHEN** a Robot file is opened before the check has finished, and the check then finds Robot Framework missing
- **THEN** the banner appears on the open file without reopening it

### Requirement: Runs report an unusable interpreter

A run SHALL NOT start a robot process when the interpreter it uses is not usable. It SHALL fail with the IDE's run error, which names the result, and SHALL NOT log an IDE error. When a run starts before a result exists, or after the last check failed, it SHALL wait for a new check with a progress indication that can be cancelled, and then start or fail.

#### Scenario: No interpreter

- **WHEN** a saved Robot Framework run configuration is started with Run and with Debug while the project has no Python SDK
- **THEN** both show the IDE's "Error running" message saying that no Python interpreter is configured, no debug session starts, and idea.log gets no SEVERE entry

#### Scenario: Run right after opening a project

- **WHEN** a run starts before the first check of the project's interpreter has finished
- **THEN** a progress indication shows that the interpreter is being checked, and the run starts once the check finds the interpreter usable

### Requirement: Run markers only with a usable interpreter

When the result of the check of a module's interpreter becomes not usable, a problem or a failed check, the plugin SHALL remove the run markers of the tests and suites of the modules with that interpreter; the markers of the other modules SHALL stay. When the interpreter becomes usable again, the markers SHALL appear again after the discovery that then runs. While a check is running, the markers SHALL stay as they are.

#### Scenario: Robot Framework removed from the interpreter

- **WHEN** a Robot Framework file shows run markers, and the project is switched to an interpreter without Robot Framework
- **THEN** the run markers disappear from the open file, and the banner says that Robot Framework is not installed

#### Scenario: Check failed

- **WHEN** a Robot Framework file shows run markers, and the check of a newly chosen interpreter times out
- **THEN** the run markers disappear, and the banner says that the check failed

#### Scenario: Usable again

- **WHEN** the markers were removed because Robot Framework was missing, and Robot Framework is then installed and the interpreter's paths are refreshed
- **THEN** discovery runs, and the run markers appear again without reopening the file

#### Scenario: Switching between usable interpreters

- **WHEN** the project is switched from one usable interpreter to another
- **THEN** the run markers stay while the new interpreter is checked

#### Scenario: One module without Robot Framework

- **WHEN** Robot files of `a` and `b` show run markers, and `b` is switched to an interpreter without Robot Framework
- **THEN** the run markers disappear from the files of `b` and stay in those of `a`

### Requirement: The banner offers the next step

The banner that a Robot file shows for an interpreter RobotCode cannot use SHALL offer:

- "Configure Python Interpreter...", which opens the Python Interpreter settings, also in an IDE with a language pack;
- "Retry", which checks the interpreter again and starts RobotCode when it is usable now;
- "Disable RobotCode for This Project", which switches RobotCode off for the project.

#### Scenario: Configure the interpreter

- **WHEN** the banner says that Robot Framework is not installed and the user clicks "Configure Python Interpreter..."
- **THEN** the Python Interpreter settings of the project open

#### Scenario: Retry after installing

- **WHEN** the user installs Robot Framework into the interpreter in a terminal and clicks "Retry"
- **THEN** the banner disappears and the language server starts

#### Scenario: Disable from the banner

- **WHEN** the user clicks "Disable RobotCode for This Project"
- **THEN** the setting "Disable extension" is checked, and the banner, the run markers and the language server are gone

### Requirement: Hiding the banner

The banner for an interpreter RobotCode cannot use SHALL offer a close button, which hides the banner in this project until the IDE is restarted. While RobotCode is switched off for the project, no banner SHALL appear.

#### Scenario: Close the banner

- **WHEN** the user clicks the banner's close button
- **THEN** no Robot file of the project shows the banner again until the IDE is restarted

### Requirement: The banner does not say how to install Robot Framework

When Robot Framework is missing or older than 5.0, the banner SHALL name the problem and the requirement, but SHALL NOT show a command or a tool that installs or upgrades it: which tool and which version a project uses is the project's decision. The plugin SHALL NOT install packages itself.

#### Scenario: Old Robot Framework in the banner

- **WHEN** the project's interpreter has Robot Framework 4.1
- **THEN** the banner says that Robot Framework is older than 5.0 and names the requirement, without a command that upgrades it

### Requirement: The banner follows the interpreter of the file's module

The banner on a Robot file SHALL name the result of the interpreter of the module the file belongs to, and its Retry SHALL check that interpreter again. In a project with several modules, its text SHALL name the module. A Robot file of a module whose interpreter is usable SHALL show no banner, also when another module's interpreter is not usable.

#### Scenario: One module without Robot Framework

- **WHEN** the interpreter of `a` has Robot Framework and that of `b` has none, and a Robot file of each module is open
- **THEN** only the file of `b` shows the banner, and it says that Robot Framework is not installed in the Python interpreter of the module `b`

### Requirement: Each module uses its own interpreter

The language server, the test discovery and the profile list of a module SHALL use the module's Python interpreter, its own or the inherited one. A module without one SHALL get the result that no interpreter is configured. A project with one module SHALL use that module's interpreter, as before.

#### Scenario: Two modules with their own interpreters

- **WHEN** the modules `a` and `b` both contain Robot Framework files and have different interpreters, and the project is opened for the first time
- **THEN** no notification asks for a module, and the language server and the discovery of each module run with its interpreter

#### Scenario: Project with one module

- **WHEN** a PyCharm project with one module and its interpreter is opened
- **THEN** the language server and discovery run with that interpreter, without waiting for the indexing of the project, as before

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
