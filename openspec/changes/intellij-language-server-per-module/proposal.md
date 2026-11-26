# Proposal

## Why

A PyCharm project can have several modules, each with its own Python interpreter, for example a web shop and its test suite, or suites that run against Robot Framework 7.4 and 7.5. Today the plugin starts one RobotCode language server per project, with the interpreter of one chosen module, so the files of every other module are analyzed with an interpreter and a Python path that are not theirs: their libraries are reported as unresolved, and their keywords are checked against the wrong Robot Framework version. VS Code gives each workspace folder its own server. LSP4IJ 0.30, which the plugin now builds against, can run several instances of one language server per project, one per root, which is what this change needs.

## What Changes

- Each module of a PyCharm project gets its own RobotCode language server, started with the module's Python interpreter, in the module's folder, so that the module's `robot.toml` applies, and with the content and source roots of that module and of the modules it depends on on its Python path. A Robot file is analyzed by the server of the module it belongs to. A file moved to another module is analyzed by that module's server.
- A module whose interpreter RobotCode cannot use gets no server; the other modules keep theirs. The banner on a Robot file names the problem of the interpreter of the file's module. A failed start, or a server that the Language Servers tool window switches off, affects only that module.
- When a project is opened, the server of each module that is a Robot Framework project starts without a file being opened, as the one server does today; the server of any other module starts when its first Robot file is opened.
- The status bar widget shows the versions, the interpreter and the state of the server of the module of the file in the selected editor. Show Language Server Log opens the log of that server. Restart RobotCode Language Server and Clear Cache and Restart RobotCode Language Server act on the servers of all modules.
- A change of the settings, of an interpreter or of the roots restarts only the servers whose inputs it changes, so a new interpreter of one module restarts that module's server alone. A change of a configuration file such as `robot.toml` restarts all of them, as it restarts the one server today.
- The variable hover of the debugger asks the server of the module of the file.
- The choice of a module, with its detection of the Robot Framework projects among the modules and its question to the user, no longer decides the language server. It keeps deciding the interpreter of test discovery, of the list of configuration profiles and of new run configurations. With several Robot Framework modules, their servers start without waiting for that choice.
- A project with one module behaves as before: one server, with that module's interpreter.

Behaviour that users notice, for the release notes (not breaking): in a project with several modules, each module's Robot files are analyzed with the module's own interpreter, Python path and `robot.toml`.

Not part of this change: test discovery, runs and the configuration profiles per module; Robot files outside every module, see the open questions in design.md; remote and WSL interpreters, which the planned changes `intellij-wsl-language-server` and `intellij-wsl-runs` cover.

## Capabilities

### New Capabilities

_None._

### Modified Capabilities

- `intellij-language-server`: one language server per module instead of one per project: which server serves a file, its command line, working directory and initialization options, its start at project opening, failed starts and switching off per module, the status bar widget, the log action, the restart actions, and restarts when the inputs of a module's server change.
- `intellij-python-environment`: the interpreter of a Robot file's module decides the banner on the file; the module choice no longer decides the language server, and several Robot Framework modules no longer hold back their servers.
- `intellij-settings`: the content and source roots on the Python path of a module's language server are those of that module; discovery and runs keep the roots of the chosen module.

## Impact

- `intellij-client/src/main/kotlin/dev/robotcode/robotcode4ij/`:
  - `lsp/RobotCodeLanguageServerFactory.kt`: a workspace folder strategy with one instance per module, the connection provider and the client per instance, and `isEnabled(file)` by the interpreter of the file's module;
  - `lsp/RobotCodeLanguageServer.kt` and `RobotCodeHelpers.kt`: the command line, working directory and roots of a module;
  - `configuration/RobotCodeServerSettings.kt`, `RobotCodeRootPythonPath.kt`: settings tree and initialization options per module;
  - `lsp/RobotCodeLanguageServerManager.kt`, `RobotCodeRestartDecision.kt`, the restart manager in `RobotCodeHelpers.kt`: start, stop, restart, failed starts and restart decisions per module;
  - `RobotCodeEnvironment.kt`: the interpreter and state of a module next to those of the chosen module;
  - `editor/EditorNotificationProvider.kt`, `editor/RobotCodeStatusBarWidgetFactory.kt`, `lsp/RobotCodeProjectInfoService.kt`, `actions/RobotCodeShowLanguageServerLogAction.kt`, `debugging/RobotCodeDebuggerEvaluator.kt`: the server or interpreter of the file's module;
  - `messages/RobotCode.properties`: the texts of the "Robot" page switches and of the module setting on the "General" page.
- LSP4IJ: the experimental API for several instances of one language server, available since 0.30.0 (`WorkspaceFolderStrategy.hasServerInstances`, `getServerInstanceRoot`, `LanguageServerFactory.createConnectionProvider(project, instanceRoot)`, `LanguageServerManager` with a file or a root). `verifyPlugin` reports it as experimental API usage of LSP4IJ.
- The planned change `intellij-wsl-language-server` changes the same provider and command builder; whichever lands second adapts to the other.
- No change to the language server, the command line or the VS Code extension.
