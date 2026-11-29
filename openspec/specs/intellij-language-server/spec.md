# intellij-language-server Specification

## Purpose

Defines how the IntelliJ plugin runs the RobotCode language server: when it starts, how it is connected, stopped and restarted, what it receives at start, where its output goes, and how users control and observe it.

## Requirements

### Requirement: Local connection to the language server

In socket mode, the plugin SHALL accept the language server's connection only on the loopback address 127.0.0.1, and SHALL stop listening as soon as the server has connected. While the server runs, the plugin SHALL NOT keep a listening port open for it.

#### Scenario: Listening address during the start

- **WHEN** the language server starts in socket mode, the default for a local interpreter
- **THEN** the port on which the plugin waits for the server is bound to 127.0.0.1, not to all network interfaces

#### Scenario: No listener while the server runs

- **WHEN** the language server has started in socket mode and connected
- **THEN** the plugin no longer listens on a port for it

### Requirement: Failed starts end with an error

When the language server process exits before it connects, the start SHALL fail with an error that names the process's exit code. When the process neither connects nor exits within 60 seconds, the plugin SHALL end the process and fail the start with an error that says that the server did not connect in time. A failed start SHALL leave no thread waiting for the connection, and stopping or restarting the server afterwards SHALL NOT raise an error.

#### Scenario: Server exits before it connects

- **WHEN** the language server process exits with code 3 before it connects
- **THEN** the start of the RobotCode language server fails with an error that names exit code 3, and no thread stays blocked waiting for the connection

#### Scenario: Server never connects

- **WHEN** the language server process keeps running without connecting for 60 seconds
- **THEN** the plugin ends the process and the start fails with an error that says that the server did not connect in time

#### Scenario: Restarting after a failed start

- **WHEN** the start failed because the server exited before it connected, and the user then restarts the server three times
- **THEN** no NullPointerException or other error is logged, and no listening port or waiting thread is left behind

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

### Requirement: Language server output goes to the Language Servers console

Everything the language server writes to stderr or stdout SHALL appear in the logs of the RobotCode entry in the Language Servers tool window. It SHALL NOT be reported as an IDE error. Output on stdout SHALL NOT stall the language server, however much of it there is.

#### Scenario: Error output of the server

- **WHEN** robot.toml sets `default-profiles = "doesnotexist"` and the language server starts
- **THEN** the server's message about the missing profile appears in the logs of the RobotCode language server in the Language Servers tool window, and no "IDE error occurred" notification and no SEVERE entry in idea.log is raised for it

#### Scenario: Large output on stdout

- **WHEN** the language server process writes 200 KB to stdout, for example from a library that prints while it is imported for a suite
- **THEN** the output appears in the logs of the RobotCode language server, and the server keeps answering requests, for example completion in that suite

### Requirement: Clean stop and restart

When the plugin stops or restarts the language server, it SHALL give the server a bounded time to receive the exit notification and end on its own, and only then close the connection and end a process that is still running. Stopping the server SHALL NOT produce a connection error.

#### Scenario: Restart

- **WHEN** the user restarts the language server
- **THEN** the old server process ends by itself after the exit notification, and no connection error such as "Socket closed" is reported for the server

#### Scenario: Server that ignores the exit notification

- **WHEN** the server process is still running after the bounded wait
- **THEN** the plugin ends the process and the stop completes

### Requirement: Restart and Clear Cache actions

Tools | RobotCode | Restart RobotCode Language Server SHALL check the Python environment of every module again before it starts the modules' servers, so that a problem fixed outside the IDE takes effect, and SHALL then run every module's test discovery again. Tools | RobotCode | Clear Cache and Restart RobotCode Language Server SHALL clear the analysis cache of every running server and then restart as Restart does; when no server runs, it SHALL restart without clearing and without an error.

#### Scenario: Restart after installing Robot Framework

- **WHEN** Robot Framework was missing in the project's interpreter, the user installs it from a terminal and then chooses Restart RobotCode Language Server
- **THEN** the language server starts, and the run markers of the tests appear in Robot files after discovery

#### Scenario: Clear Cache while the server is stopped

- **WHEN** the language server is stopped because the interpreter is not usable, and the user chooses Clear Cache and Restart RobotCode Language Server
- **THEN** no error is logged, and the plugin checks the environment again and starts the server if the environment is usable now

#### Scenario: Restart with several modules

- **WHEN** the servers of `a` and `b` run and the user chooses Restart RobotCode Language Server
- **THEN** both servers restart, each with the interpreter of its module, and the discoveries of both modules run again

### Requirement: The restart actions do not block the IDE

Neither Restart RobotCode Language Server nor Clear Cache and Restart RobotCode Language Server SHALL block the IDE while it checks, clears or restarts. Both actions SHALL be disabled when no project is open.

#### Scenario: Clear Cache with a running server

- **WHEN** the language server is running and the user chooses Clear Cache and Restart RobotCode Language Server
- **THEN** the server's analysis cache is cleared, the server restarts, and the IDE stays responsive meanwhile

#### Scenario: No project

- **WHEN** no project is open
- **THEN** both actions are disabled

### Requirement: No restart after the project is closed

A restart that was scheduled for a project, for example after a change to robot.toml, SHALL NOT run once the project is closing or closed, nor after the plugin has been unloaded.

#### Scenario: Project closed right after a robot.toml change

- **WHEN** robot.toml is saved and the project is closed within half a second
- **THEN** no environment check, server start or discovery runs for the closed project, and no error is logged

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

### Requirement: Python path, environment and documentation links at initialization

The initialization options of the `initialize` request SHALL also carry `pythonPath` and `env`: the Robot Framework Python path of the settings tree, including the roots that the switches of the "Robot" page add, and its environment variables, which are empty while no setting provides them. The options SHALL leave the documentation viewer links of the server off, because the plugin has no documentation viewer.

#### Scenario: No Python path and environment set

- **WHEN** the language server starts in a project whose settings provide no Python path, with both root switches off, and no environment variables
- **THEN** the `initialize` request carries an empty `pythonPath` and an empty `env`

#### Scenario: Roots at initialization

- **WHEN** the language server starts with an empty "Python path" and the switches' defaults, in a project whose only content root is the project folder `/p` and which has no source roots
- **THEN** the `initialize` request carries `pythonPath` as `["/p"]`

### Requirement: Analysis cache location

By default, the language server SHALL keep its analysis cache in the project's storage folder of the IDE's system directory. When the save location of the cache on the Analysis page is "Project folder", the server SHALL keep it in `.robotcode_cache` in the project folder. A changed save location SHALL take effect when the server restarts after Apply.

#### Scenario: Default cache location

- **WHEN** the language server analyzes a project that has no `.robotcode_cache` folder and no stored save location
- **THEN** the cache files appear below the project's storage folder in the IDE's system directory, no `.robotcode_cache` folder appears in the project, and writing the cache starts no indexing of project files

#### Scenario: Cache in the project folder

- **WHEN** the user sets the save location of the cache to "Project folder" and applies
- **THEN** the restarted server keeps its cache in `<project>/.robotcode_cache`

### Requirement: Extra arguments on the language server command line

The language server's command line SHALL carry the language server extra args as global `robotcode` options: after the `robotcode` entry point, before the plugin's own global options, and before the `language-server` subcommand. The robotcode extra args SHALL NOT appear on the language server's command line.

#### Scenario: Language server arguments

- **WHEN** the language server extra args are `--log --log-level INFO` and the language server starts
- **THEN** its command line has `--log --log-level INFO` right after the `robotcode` entry point, followed by the plugin's `--no-color` and `--no-pager` and later by `language-server`

#### Scenario: Robotcode arguments stay off the language server

- **WHEN** the robotcode extra args are `--log` and the language server extra args are empty
- **THEN** the language server's command line contains no `--log`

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

### Requirement: Bundled files come from the plugin's installation

The plugin SHALL take its bundled robotcode from the directory in which the IDE installed or loaded the plugin, not from a fixed folder below the IDE's plugins directory.

#### Scenario: Plugin loaded from another directory

- **WHEN** the IDE loads the plugin from a directory outside its plugins directory, for example through the `plugin.path` system property
- **THEN** the language server starts with the bundled robotcode from that directory

### Requirement: RobotCode can be switched off per project

The "General" page below the "Robot Framework" settings node SHALL offer "Disable extension", VS Code's `robotcode.disableExtension`, off by default and stored for the current user only, not in the project's shared settings. Unchecking the setting SHALL start RobotCode as at project opening.

#### Scenario: After an IDE restart

- **WHEN** the IDE is restarted after "Disable extension" was checked for the project
- **THEN** no robotcode process starts for the project, the project's `.idea/workspace.xml` holds the setting, and `.idea/robotcodeSettings.xml` does not

#### Scenario: Switching RobotCode on

- **WHEN** "Disable extension" is checked for the project and the user unchecks it and applies
- **THEN** RobotCode starts as it does when the project is opened

### Requirement: A project with RobotCode switched off

While the setting "Disable extension" is checked, the project SHALL get no language server, no test discovery, no run markers, no run configurations from the editor or the Project view context, and no banner on Robot files. When the server has run in this session, the Language Servers tool window SHALL show it as disabled.

#### Scenario: Switching RobotCode off

- **WHEN** the user checks "Disable extension" and applies
- **THEN** the language server stops, the run markers and the banner disappear, and the Language Servers tool window shows the server as disabled

### Requirement: RobotCode in the Language Servers tool window

Enabling the RobotCode server in the Language Servers tool window, which LSP4IJ offers for a server that has run in this session, SHALL uncheck the setting "Disable extension". Disabling a module's server there, and LSP4IJ's own disable after repeated failed starts, SHALL keep that server off until RobotCode is restarted or the project is opened again, without changing the setting. The plugin's own stops and restarts SHALL NOT change whether a server is enabled.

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

In a project that uses Robot Framework, the status bar SHALL show a RobotCode widget for the server of the selected file's module, or, without such a server, for the server that started first. While that server runs, the widget's text SHALL name the Robot Framework version and the profiles selected for the module, and its tooltip SHALL list the RobotCode, Robot Framework, Robocop and Python versions, the interpreter, and the profiles or that robot.toml's `default-profiles` apply.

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

A click on the widget SHALL open the RobotCode actions: Select Configuration Profiles..., Configure Python Interpreter..., Restart RobotCode Language Server, Clear Cache and Restart RobotCode Language Server and Show Language Server Log, and, while RobotCode is switched off, an action that enables it for the project. Configure Python Interpreter... and Show Language Server Log SHALL also be in Tools | RobotCode. Show Language Server Log SHALL open the log of the server the widget shows.

#### Scenario: Actions of the widget

- **WHEN** the user clicks the widget and chooses each action in turn
- **THEN** each action runs: the profile list opens, the Python Interpreter settings open, the server restarts, the cache is cleared and the server restarts, and the Language Servers tool window opens

#### Scenario: Log of a module's server

- **WHEN** a Robot file of `b` is selected and the user chooses Show Language Server Log
- **THEN** the Language Servers tool window opens at the log of the server of `b`

### Requirement: The status bar widget does not make the IDE wait

The RobotCode widget SHALL take its versions from the running language server in the background and SHALL NOT make the IDE wait.

#### Scenario: Language server busy

- **WHEN** the language server does not answer the request for its versions at once
- **THEN** the IDE does not wait for it, and the widget shows the versions once they arrive

### Requirement: Code actions finish without error notifications

Every RobotCode code action that IntelliJ offers SHALL complete without an error notification. When a code action asks the editor to show a range after its edit, the plugin SHALL open the file that contains the range, select the range, and start renaming at it when the code action asks for that, after the edit has been applied.

#### Scenario: Create Keyword

- **WHEN** the user applies the quick fix "Create Keyword" to a call of an unknown keyword
- **THEN** the new keyword is added, its text is selected in the file that received it, and no error notification appears

#### Scenario: Extract keyword

- **WHEN** the user selects keyword calls and applies "Extract keyword"
- **THEN** the calls are replaced by a call of the new keyword, and the rename of the new keyword's name starts

#### Scenario: Documentation actions

- **WHEN** the user opens the intention list on a keyword call or a library import
- **THEN** it offers no documentation action that the plugin cannot carry out, such as "Open Documentation"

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

### Requirement: Changes that do not restart the language server

A settings change that leaves all inputs of the running language server unchanged SHALL NOT restart the server, and changes in another open project SHALL NOT restart it.

#### Scenario: Setting the server does not use

- **WHEN** the user changes the additional robotcode arguments, which only discovery and the profile list receive, and applies
- **THEN** the language server does not restart

#### Scenario: Configuration file of another project

- **WHEN** two projects are open and the user edits the robot.toml of the first one
- **THEN** only the language server of the first project restarts

### Requirement: Settings changed outside the settings dialog

Changes of the stored settings from outside the settings dialog, such as a VCS update, SHALL be handled like changes applied in the dialog.

#### Scenario: Settings changed by a VCS update

- **WHEN** a VCS update changes the header style in the project's `.idea/robotcodeSettings.xml`
- **THEN** the language server restarts with the new value

### Requirement: Messages of the language server appear as plain text

The plugin SHALL show the text of the language server's `window/showMessage` messages as the server sends it, with every character, although LSP4IJ converts that text from Markdown.

#### Scenario: Pattern in a message

- **WHEN** the language server shows "No profile matches '*base*'."
- **THEN** the notification shows `'*base*'` with both asterisks and without italics

#### Scenario: Angle brackets in a message

- **WHEN** the language server shows an error that contains `(<unknown>, line 1)`
- **THEN** the notification shows `(<unknown>, line 1)`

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

### Requirement: Language server inside the WSL distribution

For a module whose interpreter is a WSL interpreter, the plugin SHALL run the module's language server inside the interpreter's distribution. In a project whose modules use local and WSL interpreters, the server of each module SHALL run where its interpreter is.

#### Scenario: Start inside WSL

- **WHEN** a Robot file of a module whose interpreter is a WSL interpreter is opened
- **THEN** the module's language server process runs inside the distribution, and completion works in the file

#### Scenario: Restart

- **WHEN** the user restarts the language server of that module
- **THEN** the old server process inside the distribution ends, and afterwards exactly one RobotCode language server process runs there for the module

#### Scenario: Modules with local and WSL interpreters

- **WHEN** the module `a` uses a local interpreter and the module `b` a WSL interpreter, and a Robot file of each module is open
- **THEN** the server of `a` runs on Windows, the server of `b` runs inside the distribution, and both files get completion

### Requirement: Connection mode of the language server

The "Mode" setting SHALL decide how the plugin connects to each language server: "socket", where the server connects to the plugin; "tcp", where the server listens and the plugin connects; "stdio", over the server process's standard input and output; and "Automatic", the default, which is socket for a module with a local interpreter and tcp for a module with a WSL interpreter. A changed mode SHALL take effect when the servers restart after Apply.

#### Scenario: Default for a local interpreter

- **WHEN** the server of a module with a local interpreter starts with the mode "Automatic"
- **THEN** the server connects to the plugin's listener on 127.0.0.1, as before

#### Scenario: Default for a WSL interpreter

- **WHEN** the server of a module with a WSL interpreter starts with the mode "Automatic", in WSL's default networking with its default settings
- **THEN** the server listens inside the distribution, the plugin connects to it, and completion works without any setup in WSL

#### Scenario: stdio chosen

- **WHEN** the user sets the mode to "stdio" and applies
- **THEN** the servers restart, each exchanges the protocol over its standard input and output, and no port is opened for the connection

#### Scenario: Localhost forwarding switched off

- **WHEN** WSL's localhost forwarding is switched off and the server of a module with a WSL interpreter starts in tcp mode
- **THEN** the start fails with a message that names the stdio mode, and after the user chooses "stdio" and applies, the server starts and completion works

### Requirement: A language server on TCP serves only the plugin

A language server that the plugin starts in tcp mode SHALL listen only on the loopback address, SHALL stop listening once the plugin has connected, and SHALL end when that connection closes, also when it did not receive the exit notification before. A server started with `robotcode language-server --tcp` in any other way SHALL keep accepting connections as before.

#### Scenario: No listener while the server runs

- **WHEN** the server of a module has started in tcp mode and the plugin has connected
- **THEN** the server no longer listens on a port

#### Scenario: IDE ended without stopping the server

- **WHEN** PyCharm is ended through the operating system while the server of a module with a WSL interpreter runs in tcp mode
- **THEN** the server process inside the distribution ends within a few seconds

#### Scenario: Server started by hand

- **WHEN** a client connects to a server started with `robotcode language-server --tcp 6610`, closes the connection and connects again
- **THEN** the server answers the second connection

### Requirement: Process id and output of a WSL language server

The `initialize` request to a language server inside a WSL distribution SHALL NOT contain the IDE's process id, because that id means nothing inside the distribution. Everything the server writes to stderr, and any output of the server process that is not a protocol message, SHALL appear in the logs of the RobotCode entry in the Language Servers tool window and SHALL NOT disturb the connection, in every mode.

#### Scenario: Library that prints while it is loaded

- **WHEN** a suite of a module with a WSL interpreter imports a Python library that writes 200 KB to the standard output of the server process while it is imported, once in tcp mode and once in stdio mode
- **THEN** each time the output appears in the logs of the module's language server, and the server keeps answering requests, for example completion in that suite

### Requirement: A language server on standard input and output ends with its input

A RobotCode language server that runs on standard input and output SHALL end when its standard input is closed, also when it did not receive the exit notification before, for example because the IDE was ended without stopping it.

#### Scenario: IDE ended without stopping the server

- **WHEN** PyCharm is ended through the operating system while the server of a module with a WSL interpreter runs in stdio mode
- **THEN** the language server process inside the distribution ends within a few seconds

#### Scenario: Input closed by any client

- **WHEN** a client that started `robotcode language-server --stdio` closes the server's standard input without sending the exit notification
- **THEN** the server process ends within a few seconds

### Requirement: File locations of a module with a WSL interpreter

For a module whose interpreter is a WSL interpreter, the plugin and the language server SHALL translate file locations between the IDE's view and the distribution's view, in both directions. A file inside the distribution SHALL keep the form of the module's folder, `\\wsl.localhost\<distribution>\…` or `\\wsl$\<distribution>\…`; a file on a Windows drive SHALL appear inside the distribution below its mount folder for Windows drives, by default `/mnt/<drive letter>/…`.

#### Scenario: Go to Definition into a resource file

- **WHEN** in a module inside the distribution "Ubuntu" the user presses Ctrl+B on a keyword that a resource file of the module defines
- **THEN** the IDE opens the resource file below `\\wsl.localhost\Ubuntu\` at the keyword's definition

#### Scenario: Library installed in the WSL interpreter

- **WHEN** the user presses Ctrl+B on a keyword of a Python library that is installed in the WSL interpreter
- **THEN** the IDE opens the library's source file from the distribution

#### Scenario: Module on a Windows drive

- **WHEN** a module in `C:\work\robot-project` uses a WSL interpreter and the user presses Ctrl+B on a keyword from a resource file of the module
- **THEN** the IDE opens the resource file below `C:\work\robot-project` at the definition, not a path below `\\wsl.localhost\`

### Requirement: Reported locations open the files the IDE shows

In a module with a WSL interpreter, every location the server reports, in diagnostics, definitions, references, document links and the edits of rename and quick fixes, SHALL open and change the file the IDE shows, never a second copy of it under another path, and an edit of an existing file SHALL NOT create another file. Locations the plugin passes to the server at start, such as a storage folder below the IDE's system directory, SHALL be translated the same way.

#### Scenario: Rename across files

- **WHEN** the user renames that keyword with Shift+F6
- **THEN** the definition and every call in the module's suites change in the files the IDE shows, and no file is created

#### Scenario: Quick fix

- **WHEN** a suite calls a keyword that does not exist and the user applies the quick fix that creates the keyword
- **THEN** the keyword is inserted into that suite in the open editor

#### Scenario: Diagnostics

- **WHEN** a suite of the module contains an error
- **THEN** the error is shown in that suite's editor and listed in the Problems tool window under the suite

### Requirement: Locations are translated only for the IntelliJ plugin

The language server and `robotcode discover` SHALL translate locations only when the IntelliJ plugin starts them for a WSL interpreter; started in any other way, as by VS Code or on the command line, they SHALL report locations as before.

#### Scenario: Other clients

- **WHEN** the language server or `robotcode discover` is started without the IntelliJ plugin's translation, for example by VS Code
- **THEN** it reports file locations exactly as before this change
