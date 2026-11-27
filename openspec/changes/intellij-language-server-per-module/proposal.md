# Proposal

## Why

A PyCharm project can have several modules, each with its own Python interpreter, for example a web shop and its test suite, or suites that run against Robot Framework 7.4 and 7.5. Today the plugin treats the whole project as one Robot Framework project: one RobotCode language server, one test discovery and one profile selection, all with the interpreter of one chosen module and in the project folder. So the files of every other module are analyzed and discovered with an interpreter, a Python path and a `robot.toml` that are not theirs: their libraries are reported as unresolved, their keywords are checked against the wrong Robot Framework version, and their tests get no run markers or run with the wrong interpreter. VS Code treats each workspace folder as a Robot Framework project of its own, with its own server, discovery and profile selection. LSP4IJ 0.30, which the plugin now builds against, can run several instances of one language server per project, one per root, which is what this change needs.

## What Changes

- Each module of a PyCharm project gets its own RobotCode language server, started with the module's Python interpreter, in the module's folder, so that the module's `robot.toml` applies, and with the content and source roots of that module and of the modules it depends on on its Python path. A Robot file is analyzed by the server of the module it belongs to. A file moved to another module is analyzed by that module's server.
- A module whose interpreter RobotCode cannot use gets no server, no discovery and no run markers; the other modules keep theirs. The banner on a Robot file names the problem of the interpreter of the file's module. A failed start, or a server that the Language Servers tool window switches off, affects only that module.
- When a project is opened, the server of each module that is a Robot Framework project starts without a file being opened, as the one server does today; the server of any other module starts when its first Robot file is opened.
- The status bar widget shows the versions, the interpreter, the profile selection and the state of the server of the module of the file in the selected editor. Show Language Server Log opens the log of that server. Restart RobotCode Language Server and Clear Cache and Restart RobotCode Language Server act on the servers of all modules.
- A change of the settings, of an interpreter or of the roots restarts only the servers and discoveries whose inputs it changes, so a new interpreter of one module restarts that module's server and discovery alone. A change of a configuration file such as `robot.toml` restarts all of them, as it restarts the one server today.
- The variable hover of the debugger asks the server of the module of the file.
- Each module that is a Robot Framework project gets its own test discovery, with the module's interpreter, folder, roots and profile selection; the run markers of a file come from the discovery of its module, and a failed discovery is reported for its module.
- Each module has its own profile selection. The "General" page shows one for each such module, Select Configuration Profiles... asks for the module when there are several, and the selection stored so far carries over to every module. A run configuration's "Project selection" becomes "Module selection", the selection of its module.
- A run from a test, suite or folder runs in its module: with the module's interpreter and, unless the configuration sets one, the module's folder as working directory. A context run of items from several modules is not offered.
- A Robot file outside every module, such as a resource file opened from a library in an interpreter's `site-packages`, is analyzed by the server of the module whose interpreter or libraries contain it; without exactly one such module, by the server of the only module of the project, and by none in a project with several, as in VS Code.
- The choice of a module goes away: the detection of the Robot Framework projects among the modules, the notification that asks for a choice, and the setting "Module for RobotCode" on the "General" page.
- A project with one module behaves as before: one server, one discovery and one profile selection, with that module's interpreter.

Behaviour that users notice, for the release notes (not breaking): in a project with several modules, each module's Robot files are analyzed, discovered and run with the module's own interpreter, Python path and `robot.toml`, each module has its own profile selection, the setting "Module for RobotCode" is gone, and a saved run configuration with an empty working directory runs in its module's folder.

Not part of this change: Robot settings per module, which stay project-wide; one run across several modules; remote and WSL interpreters, which the planned changes `intellij-wsl-language-server` and `intellij-wsl-runs` cover.

## Capabilities

### New Capabilities

_None._

### Modified Capabilities

- `intellij-language-server`: one language server per module instead of one per project: which server serves a file, also outside every module, its command line, working directory and initialization options, its start at project opening, failed starts and switching off per module, the status bar widget, the log action, the restart actions, and restarts when the inputs of a module's server change.
- `intellij-python-environment`: the interpreter of a Robot file's module decides the banner on the file and its run markers; the module choice, with its detection and notification, is removed.
- `intellij-test-discovery`: one discovery per module, with the module's interpreter, folder, roots and profile selection; run markers, rediscoveries and failures per module.
- `intellij-configuration-profiles`: one profile selection per module, on the "General" page, in Select Configuration Profiles..., in the status bar, in "Module selection" of run configurations, in Run with Profile... and in the notification about a profile that does not exist.
- `intellij-run-configurations`: a run runs in the module of what it runs, with the module's interpreter, folder, discovery and roots; no context run across modules.
- `intellij-settings`: the content and source roots on the Python path are those of the module whose server, discovery or run it is.

## Impact

- `intellij-client/src/main/kotlin/dev/robotcode/robotcode4ij/`:
  - `lsp/RobotCodeLanguageServerFactory.kt`: a workspace folder strategy with one instance per module, the connection provider and the client per instance, and `isEnabled(file)` by the interpreter of the file's module;
  - `lsp/RobotCodeLanguageServer.kt` and `RobotCodeHelpers.kt`: the command line, working directory and roots of a module;
  - `configuration/RobotCodeServerSettings.kt`, `RobotCodeRootPythonPath.kt`: settings tree and initialization options per module;
  - `lsp/RobotCodeLanguageServerManager.kt`, `RobotCodeRestartDecision.kt`, the restart manager in `RobotCodeHelpers.kt`: start, stop, restart, failed starts and restart decisions per module, for servers and discoveries;
  - `RobotCodeEnvironment.kt`, `RobotCodeModuleChoice.kt` (removed), `RobotCodePostStartupActivity.kt`: the interpreter and state per module, without the module choice;
  - `testing/RobotCodeTestManager.kt`, `testing/RobotCodeFileDiscovery.kt`, `actions/RobotCodeRefreshTestsAction.kt`: a discovery and a model per module;
  - `configuration/RobotCodePersonalConfiguration.kt`, `RobotCodeGeneralConfigurable.kt`, `RobotCodeProfiles.kt`, `RobotCodeProfileListCache.kt`, `RobotCodeSelectionCheck.kt`, `RobotCodeProfilesDialog.kt`, `actions/RobotCodeWithProfileActions.kt`: the profile selection per module, and the "General" page without the module row;
  - `execution/RobotCodeRunConfiguration.kt`, `RobotCodeRunConfigurationProducer.kt`, `RobotCodeRunProfileState.kt`, `RobotCodeOptionFragments.kt`, `RobotCodeRunLineMarkerContributor.kt`, `RobotCodeRerunFailed.kt`, `RobotSMTestLocator.kt`: runs in their module;
  - `editor/EditorNotificationProvider.kt`, `editor/RobotCodeStatusBarWidgetFactory.kt`, `lsp/RobotCodeProjectInfoService.kt`, `actions/RobotCodeShowLanguageServerLogAction.kt`, `debugging/RobotCodeDebuggerEvaluator.kt`: the server or interpreter of the file's module;
  - `messages/RobotCode.properties`, `META-INF/plugin.xml`: the texts per module, without those of the module choice and its notification group.
- `docs/src/content/docs/guides/pycharm/`: the pages on configuration, running tests and the comparison with VS Code.
- LSP4IJ: the experimental API for several instances of one language server, available since 0.30.0 (`WorkspaceFolderStrategy.hasServerInstances`, `getServerInstanceRoot`, `LanguageServerFactory.createConnectionProvider(project, instanceRoot)`, `LanguageServerManager` with a file or a root). `verifyPlugin` reports it as experimental API usage of LSP4IJ.
- The planned change `intellij-wsl-language-server` changes the same provider and command builder; whichever lands second adapts to the other.
- No change to the language server, the command line or the VS Code extension.
