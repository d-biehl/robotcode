# Spec Delta

## ADDED Requirements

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

## MODIFIED Requirements

### Requirement: Local connection to the language server

In socket mode, the plugin SHALL accept the language server's connection only on the loopback address 127.0.0.1, and SHALL stop listening as soon as the server has connected. While the server runs, the plugin SHALL NOT keep a listening port open for it.

#### Scenario: Listening address during the start

- **WHEN** the language server starts in socket mode, the default for a local interpreter
- **THEN** the port on which the plugin waits for the server is bound to 127.0.0.1, not to all network interfaces

#### Scenario: No listener while the server runs

- **WHEN** the language server has started in socket mode and connected
- **THEN** the plugin no longer listens on a port for it
