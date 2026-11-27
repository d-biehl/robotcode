## ADDED Requirements

### Requirement: One language server per module

The plugin SHALL run one RobotCode language server per module of a project. A module's server SHALL start with the module's Python interpreter and with the module's folder as working directory, and SHALL serve the Robot files of that module. A project with one module SHALL get one server, as before.

#### Scenario: Two modules with their own libraries

- **WHEN** a project has the modules `a` and `b`, each with its own interpreter and a `robot.toml` with `python-path = ["lib"]`, `a/lib` holds the library `a_lib` and `b/lib` the library `b_lib`, and a suite of each module that imports its own library is open
- **THEN** two RobotCode language server processes run, each with the interpreter of its module, neither suite reports its import as unresolved, and the keywords of `a_lib` are completed only in the suite of `a`

#### Scenario: Working directory and configuration of a module

- **WHEN** the module `b` has its folder `b` as content root, with a `robot.toml` that sets `python-path = ["lib"]`
- **THEN** the server of `b` runs in the folder `b`, and a suite of `b` that imports a library from `b/lib` finds it through that `robot.toml`

#### Scenario: File moved to another module

- **WHEN** the suite of `a` that imports `a_lib` is moved to the folder `b/tests`
- **THEN** the server of `b` analyzes it, and the import of `a_lib` is reported as unresolved

#### Scenario: Project with one module

- **WHEN** a project with one module is opened
- **THEN** one RobotCode language server process runs, as before

### Requirement: Robot files outside every module

A Robot file that belongs to no module SHALL be served by the language server of the module whose interpreter or libraries contain the file. When no module or several modules contain it, the server of the only module SHALL serve it in a project with one module, and no server in a project with several, as in VS Code.

#### Scenario: Resource file from an interpreter's site-packages

- **WHEN** the interpreter of `b` has a library package in its `site-packages` with a resource file, and the user opens that resource file from a suite of `b` with Go to Definition
- **THEN** the server of `b` serves the resource file, and its keywords and imports are resolved with the environment of `b`

#### Scenario: Project with one module

- **WHEN** a project with one module is open and the user opens a resource file from its interpreter's `site-packages`
- **THEN** the one server serves it, as before

#### Scenario: Resource file of a virtualenv that two modules share

- **WHEN** `a` and `b` use the same virtualenv, and the user opens a resource file from its `site-packages`
- **THEN** no RobotCode language server serves the file

#### Scenario: File of no module's environment

- **WHEN** the project has the modules `a` and `b`, and the user opens a Robot file that lies outside their content roots and libraries
- **THEN** no RobotCode language server serves the file

### Requirement: A module's server needs a usable interpreter

The plugin SHALL start the language server of a module only while the module's interpreter is usable. A module whose interpreter is not usable SHALL get no server, and the servers of the other modules SHALL keep running. When the module's interpreter becomes usable, its server SHALL start.

#### Scenario: Module without Robot Framework

- **WHEN** the interpreter of `b` has no Robot Framework, and a Robot file of `a` and one of `b` are open
- **THEN** only the server of `a` runs, the file of `a` gets completion and diagnostics, and the banner on the file of `b` says that Robot Framework is not installed

#### Scenario: Robot Framework installed later

- **WHEN** Robot Framework is then installed into the interpreter of `b` and the user chooses Retry in the banner
- **THEN** the server of `b` starts, and the server of `a` is not restarted

## MODIFIED Requirements

### Requirement: No new start after a failed start

After a start of a module's language server failed, the plugin SHALL NOT start that server again on its own, for example when an editor needs it, until it is restarted, for example with Restart RobotCode Language Server or Clear Cache and Restart RobotCode Language Server. The servers of the other modules SHALL keep starting and running.

#### Scenario: Editing after a failed start

- **WHEN** the start failed because the server exited before it connected, and the user then opens and edits a Robot file
- **THEN** no new language server process starts

#### Scenario: Restart after a failed start

- **WHEN** the start failed, the cause has been fixed, and the user chooses Restart RobotCode Language Server
- **THEN** the language server starts

#### Scenario: Failed start in one module

- **WHEN** the start of the server of `b` failed, and the user opens a Robot file of `a`
- **THEN** the server of `a` starts and serves the file, and no new server process starts for `b`

### Requirement: Restart and Clear Cache actions

Tools | RobotCode | Restart RobotCode Language Server SHALL check the Python environment of every module again before it starts the servers of the modules, so that a problem fixed outside the IDE, such as installing Robot Framework, takes effect, and SHALL then run the test discovery of every module again. Tools | RobotCode | Clear Cache and Restart RobotCode Language Server SHALL clear the analysis cache of every running server and then restart as Restart does; when no server runs, it SHALL restart without clearing and without an error.

#### Scenario: Restart after installing Robot Framework

- **WHEN** Robot Framework was missing in the project's interpreter, the user installs it from a terminal and then chooses Restart RobotCode Language Server
- **THEN** the language server starts, and the run markers of the tests appear in Robot files after discovery

#### Scenario: Clear Cache while the server is stopped

- **WHEN** the language server is stopped because the interpreter is not usable, and the user chooses Clear Cache and Restart RobotCode Language Server
- **THEN** no error is logged, and the plugin checks the environment again and starts the server if the environment is usable now

#### Scenario: Restart with several modules

- **WHEN** the servers of `a` and `b` run and the user chooses Restart RobotCode Language Server
- **THEN** both servers restart, each with the interpreter of its module, and the discoveries of both modules run again

### Requirement: Initialization options

When the plugin starts a language server, the `initialize` request SHALL carry these initialization options:

- `storageUri`: the file URI of a storage folder for the server in the IDE's system directory, one folder per project and module;
- `settings`: the same `robotcode` settings tree that the plugin sends with `workspace/configuration` and `workspace/didChangeConfiguration`.

#### Scenario: Initialize request

- **WHEN** the language server starts in a project, with an LSP trace switched on
- **THEN** the `initialize` request contains `storageUri` as a `file:` URI of a folder below the IDE's system directory, `pythonPath` and `env`, and a `settings` object equal to the tree the plugin answers `workspace/configuration` with

#### Scenario: Two projects

- **WHEN** two projects are open, each with a language server
- **THEN** their `initialize` requests carry different storage folders

#### Scenario: Two modules

- **WHEN** the servers of the modules `a` and `b` of one project start
- **THEN** their `initialize` requests carry different storage folders

### Requirement: The language server starts only in Robot Framework projects

When a project is opened, the plugin SHALL start the language server and the first full test discovery of each module that contains Robot Framework suite or resource files, or a `robot.toml` or `.robot.toml` file. It SHALL start the server and the discovery of any other module when the first Robot Framework file of that module is opened. It SHALL NOT start them for the default project or in LightEdit mode. In every case the start SHALL wait until the module's interpreter has been found usable.

#### Scenario: Python project without Robot Framework files

- **WHEN** a project without `.robot` or `.resource` files and without a robot.toml is opened, including PyCharm's Welcome project
- **THEN** no robotcode process starts

#### Scenario: First Robot Framework file in such a project

- **WHEN** the user then creates or opens a `.robot` file in that project
- **THEN** the language server starts, discovery runs, and the run markers of the file's tests appear

#### Scenario: Project with Robot Framework files

- **WHEN** a project that contains `tests/sample.robot` is opened
- **THEN** the language server and discovery start without a file being opened

#### Scenario: Module without Robot Framework files

- **WHEN** a project with the modules `a`, which contains `tests/a.robot`, and `web`, which contains no Robot Framework file, is opened
- **THEN** only the server and the discovery of `a` start, and those of `web` start when the user creates a Robot file in `web`

### Requirement: RobotCode in the Language Servers tool window

Enabling the RobotCode server in the Language Servers tool window, which LSP4IJ offers for a server that has run in this session, SHALL uncheck the setting "Disable extension". Disabling a module's server there, and LSP4IJ's own disable after repeated failed starts, SHALL keep that server off until RobotCode is restarted or the project is opened again, without changing the setting, while the servers of the other modules keep running. The plugin's own stops and restarts SHALL NOT change whether a server is enabled.

#### Scenario: Enabling in the Language Servers tool window

- **WHEN** RobotCode is switched off after the server ran in this session, and the user restarts the RobotCode server in the Language Servers tool window
- **THEN** "Disable extension" is unchecked again and the language server starts

#### Scenario: After an IDE restart

- **WHEN** the IDE starts with "Disable extension" checked, so that the server has not run in this session
- **THEN** the status bar widget says that RobotCode is off, and its popup offers the action that enables RobotCode for the project

#### Scenario: Repeated failed starts

- **WHEN** LSP4IJ disables the server after repeated failed starts
- **THEN** the plugin does not enable it again on its own, "Disable extension" stays unchecked, and Restart RobotCode Language Server starts the server again

#### Scenario: Stopping one module's server

- **WHEN** the user stops the server of `b` in the Language Servers tool window
- **THEN** the server of `b` stays off while files of `b` are edited, the server of `a` keeps running, and Restart RobotCode Language Server starts both again

### Requirement: Status bar widget

In a project that uses Robot Framework, the status bar SHALL show a RobotCode widget for the language server of the module of the file in the selected editor, or, without such a server, for the server that started first. While that server runs, the widget's text SHALL name the Robot Framework version and the configuration profiles selected for that module, for example "RF 7.5 · dev", and its tooltip SHALL list the RobotCode, Robot Framework, Robocop and Python versions, the interpreter, and the profiles, or that the `default-profiles` of robot.toml apply.

#### Scenario: Running project with a profile

- **WHEN** the language server runs with Robot Framework 7.5 and the profile `dev` is selected
- **THEN** the widget shows "RF 7.5 · dev", and its tooltip lists the RobotCode, Robot Framework, Robocop and Python versions and the interpreter

#### Scenario: Project without Robot Framework files

- **WHEN** a project without Robot Framework files is open
- **THEN** the status bar shows no RobotCode widget

#### Scenario: Switching between the files of two modules

- **WHEN** the interpreter of `a` has Robot Framework 7.5 and `dev` is selected for `a`, that of `b` has Robot Framework 7.4.2 and `b` has no selection, and the user switches from a Robot file of `a` to one of `b`
- **THEN** the widget changes from "RF 7.5 · dev" to "RF 7.4.2", and its tooltip names the interpreter of `b` and that the `default-profiles` of robot.toml apply

### Requirement: States of the status bar widget

While the interpreter of the module the widget shows is not usable, the RobotCode widget SHALL show an error state whose tooltip gives the message of the environment check; while RobotCode is switched off for the project, it SHALL say so.

#### Scenario: Unusable interpreter

- **WHEN** the project's interpreter has no Robot Framework
- **THEN** the widget shows an error state whose tooltip says that Robot Framework is not installed

### Requirement: Actions of the status bar widget

A click on the RobotCode widget SHALL open the RobotCode actions: Select Configuration Profiles..., Configure Python Interpreter..., Restart RobotCode Language Server, Clear Cache and Restart RobotCode Language Server and Show Language Server Log, and, while RobotCode is switched off, an action that enables it for the project. Configure Python Interpreter... and Show Language Server Log SHALL also be available under Tools | RobotCode. Show Language Server Log SHALL open the log of the server the widget shows.

#### Scenario: Actions of the widget

- **WHEN** the user clicks the widget and chooses each action in turn
- **THEN** each action runs: the profile list opens, the Python Interpreter settings open, the server restarts, the cache is cleared and the server restarts, and the Language Servers tool window opens

#### Scenario: Log of a module's server

- **WHEN** a Robot file of `b` is selected and the user chooses Show Language Server Log
- **THEN** the Language Servers tool window opens at the log of the server of `b`

### Requirement: The language server restarts when its inputs change

The plugin SHALL restart a module's language server when something the running server received at start has changed: the settings it reads, its command line, environment or working directory, or its initialization options. It SHALL restart the servers of all modules when `robot.toml`, `.robot.toml`, `pyproject.toml`, `robocop.toml`, `.gitignore` or `.robotignore` in the project is created, changed or deleted. Several changes within half a second SHALL lead to one restart of each server.

#### Scenario: Setting the server reads

- **WHEN** the user changes "Header style" on the Editing page and applies
- **THEN** the language server restarts once

#### Scenario: Several pages applied together

- **WHEN** the user changes settings on two RobotCode pages and presses OK
- **THEN** the language server restarts once

#### Scenario: Interpreter of one module

- **WHEN** the servers of `a` and `b` run and the user gives `b` another interpreter
- **THEN** only the server of `b` restarts, with the new interpreter
