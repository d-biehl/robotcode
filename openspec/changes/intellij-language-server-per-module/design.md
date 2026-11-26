# Design

## Context

See proposal.md for the motivation. The current state that shapes the approach, checked on 2026-11-26 against the code on main (after e1c92054d, which builds against LSP4IJ 0.30.1) and the sources of LSP4IJ 0.30.1:

**Plugin:**
- One server definition, `RobotCode`, from `RobotCodeLanguageServerFactory`. Its `isEnabled(project)` returns false while the start is blocked, the server is disabled for the session or RobotCode is switched off, and otherwise asks `robotCodeEnvironment.projectInterpreterAndState`, the interpreter of the chosen module.
- `RobotCodeLanguageServer` builds its command line in `start()` through `buildRobotCodeCommandLine`, which takes the project interpreter and `project.basePath` as working directory, and records a `ServerSnapshot` for the restart decisions. `getInitializationOptions` and the client's `createSettings` take `storageUri` from `project.getProjectDataPath("robotcode")` and the roots from `rootPythonPath(robotPythonModule)`.
- `RobotCodeLanguageServerManager` holds one keep-alive lease from `getLanguageServer(id)`, starts with `start(id, forceStart)`, stops with `stop(id)`, reads the status with `getServerStatus(id)`, and keeps `isStartBlocked` and `isDisabledForSession` for the project. `environmentChanged` starts or stops the server when the state of the project interpreter changes.
- The environment checks are already kept per interpreter (`EnvironmentChecks`, keyed by `PythonInterpreter`), and `RobotCodeEnvironmentListener` reports each interpreter's state. Only the choice of the module decides which interpreter is the project's.
- The restart manager in `RobotCodeHelpers.kt` keeps one `ServerSnapshot` and one `DiscoverySnapshot` and compares them with fresh ones after a settings change (`RobotCodeRestartDecision.kt`).
- Callers that reach the server by its id only: the status bar widget through `RobotCodeProjectInfoService`, the debugger's variable hover in `RobotCodeDebuggerEvaluator`, Show Language Server Log (`selectLogTab(definition, project)`), Clear Cache, and `RobotCodeLanguageClient.handleServerStatusChanged`, which tells the project info, the profile list cache and the selection check that the server started.
- The banner (`EditorNotificationProvider`) and the status bar show `projectInterpreterAndState`.

**LSP4IJ 0.30.1** (the API is `@ApiStatus.Experimental`, described in its Developer Guide under "Several Language Server Instances"):
- A `WorkspaceFolderStrategy`, set through the `LSPWorkspaceFolderFeature` of the client features, turns instances on with `hasServerInstances()`. `getServerInstanceRoot(file, project, uriSupport)` gives the root of the instance that serves a file, also for directories of workspace folders, which must give themselves; a file without a root gets no instance, and LSP4IJ says so once. `belongsToServerInstance` decides which workspace folders an instance gets.
- `LanguageServerFactory.createConnectionProvider(project, instanceRoot)` and `createLanguageClient(project, instanceRoot)` create the provider and the client of an instance, on a background thread without a read action. Each instance has client features of its own.
- `LanguageServerManager`: `getLanguageServer(id, file)`, `start(id, root, options)`, `stop(id, root, options)`, `getServerStatus(id, root)`, and `getLanguageServers(id)`, which starts stopped instances. `start(id, options)` with `forceStart` creates no instance. A stop with `willDisable` and too many failed starts switch off one instance; `start` with `willEnable` or a restart switches it on again. `LSPConsoleToolWindowPanel.selectLogTab` has a variant with the root.
- Requests without a file, such as workspace symbols, go to all instances. A moved file goes to the instance of its new place.

**Earlier trial** (2026-11-03 to 11-05, `playground/lsp4ij-multi-instance-pr-design.md`): a copy of RobotCode with a strategy per module ran against the LSP4IJ branch in PyCharm 2026.1 with the modules `a` (Robot Framework 7.5) and `b` (Robot Framework 7.4.2): a file moved from `a` to `b` was served by `b` only, and `stop(id, root of a)` stopped only `a`. The copy's `RobotCodeLanguageServerManager.restart()` stopped both instances when the module detection finished, and its `start()` started nothing while the choice of a module was missing; both need the per-module manager below.

## Goals / Non-Goals

**Goals:**
- The language server of a module runs with the module's interpreter, folder and roots, and nothing project-wide about the server depends on the choice of a module.
- A project with one module keeps one server with the same command line, working directory, roots and settings as before.

**Non-Goals:**
- Test discovery, the profile list and the defaults of new run configurations per module (Open Question 2).
- An instance per content root or per interpreter.
- A fallback to one server for LSP4IJ versions older than 0.30.

## Decisions

### One instance per module, rooted at its first content root

The strategy extends LSP4IJ's `ProjectWorkspaceFolderStrategy` with `hasServerInstances() = true`. `getServerInstanceRoot` finds the module of the file with `ModuleUtilCore.findModuleForFile` and returns a `WorkspaceFolder` with the URI of the module's first content root and the module's name, so the Language Servers view names the instance after the module. A content root directory gives its own module's root. `getWorkspaceFolders` lists the content roots of all modules, so with LSP4IJ's default `belongsToServerInstance` each instance gets the content roots of its module as workspace folders.

Alternatives:
- LSP4IJ's default, an instance per workspace folder: a module with a test root and a source root would get two processes with one interpreter.
- An instance per interpreter: modules that share an interpreter would share a server, although their folders, `robot.toml` and roots differ.

### The factory creates the instance's provider, client and client features

`createConnectionProvider(project, root)` creates `RobotCodeLanguageServer` for the root's module: the command line of the module's interpreter, with the module's first content root as working directory. `buildRobotCodeCommandLine` takes the interpreter and the working directory as parameters, with the project's as defaults, so discovery and runs keep calling it as they do. `createLanguageClient(project, root)` creates a `RobotCodeLanguageClient` whose settings tree carries the roots of that module. The provider's initialization options use the storage folder `getProjectDataPath("robotcode")/<module name>`, so that two server processes never write the same cache files, and `rootPythonPath(module)`.

`createConnectionProvider(project)` without a root stays as it is, with the chosen module: LSP4IJ uses it when getting the strategy fails, and then one server serves the project as today.

`createClientFeatures()` sets the workspace folder feature with the strategy, as the other features are set now. Its `isEnabled(file)` decides by the root first, as the LSP4IJ guide asks: false for a file whose module's interpreter is not usable, with a check requested while the state is unknown, as the factory does now; then `super.isEnabled(file)`. The factory's `isEnabled(project)` keeps only the project-wide conditions: RobotCode switched off, disabled for the session.

### The environment answers per module

`RobotCodeEnvironment` gets `interpreterOf(module)` and `stateOf(module)`, next to `projectInterpreterAndState`, which keeps meaning the chosen module. The checks stay keyed by interpreter, so modules that share an interpreter share one check. The banner and the status bar ask for the module of their file.

### The manager works per instance

- At project opening and after a usable result, the manager starts, with `start(id, root, forceStart)`, the instance of each module that contains Robot Framework suite or resource files or a `robot.toml` or `.robot.toml`, and whose interpreter is usable. The test for the files is the one `isRobotFrameworkModule` makes without its `pyproject.toml` and `requirements.txt` part, which the spec of the language server's start does not name.
- Every started instance gets its own keep-alive lease, as the one server has today, taken when the client reports `started` for its root and released when it stops.
- `isStartBlocked` becomes the set of roots whose start failed; the provider reports its own root. A restart through the manager clears the set. `isDisabledForSession` stays for the whole definition, because LSP4IJ calls `setEnabled` only for the definition.
- Restart and Clear Cache act on every instance: the cache is cleared on each running instance, then each instance is stopped and the modules above are started again; instances of other modules start again with their files.
- `environmentChanged(interpreter, state)` starts or stops the instances of the modules with that interpreter. It no longer compares with the project interpreter, so a change of the module choice restarts no server.
- `status` and `isRunning` mean "any instance", for the callers that only need to know whether RobotCode runs.

### Restart decisions per instance

The restart manager keeps a `ServerSnapshot` per root, recorded by the provider of that root. After a settings change, it builds a fresh snapshot for each root with a running instance and restarts the instances whose snapshot changed, in one debounced restart. A change of `robot.toml` and the other configuration files restarts all instances, as today: the server looks for `robot.toml` in parent folders too, so the plugin cannot tell which modules a file affects. The discovery snapshot stays one per project.

### Callers find the instance of their file

The status bar widget, the project info and Show Language Server Log use the module of the file in the selected editor, and without one the instance created first. The debugger hover uses `getLanguageServer(id, file)` and the status of the file's instance. `RobotCodeLanguageClient.handleServerStatusChanged` passes its root to the project info, which keeps the versions per root; the profile list cache and the selection check stay project-wide.

### The module choice keeps its other jobs

The detection, the notification and the "General" page stay. The choice decides discovery, the profile list and the defaults of new run configurations, as the specs of this change say. The banner on a Robot file follows the interpreter of the file's module, so it no longer asks to choose a module; the notification does. The comment of the module setting on the "General" page says what the choice still decides.

Alternative: remove the choice now. Discovery, profiles and run defaults would then need a module per file or per run, which Open Question 2 covers.

## Risks / Trade-offs

- [One process per module costs memory and start time in projects with many modules] → Only modules with Robot Framework files start at opening; the others start with their first opened Robot file.
- [The API is experimental in LSP4IJ and may change in a later release] → `verifyPlugin` reports it as experimental usage of LSP4IJ, which the project accepts; the plugin builds against a fixed LSP4IJ version, so a change shows at the next upgrade.
- [A user with LSP4IJ older than 0.30 gets `NoSuchMethodError` from the manager calls with a root] → IntelliJ cannot require a version of a plugin dependency; LSP4IJ 0.30 is the stable Marketplace version since 2026-11-19, and the IDE updates plugins. The release notes name LSP4IJ 0.30 as needed.
- [The cache moves into a folder per module, so existing caches are analyzed again once] → The cache layout carries no compatibility promise.
- [Nested modules: a module whose content root lies inside another module's] → `findModuleForFile` gives the inner module, and LSP4IJ's `belongsToServerInstance` keeps the inner root's folders away from the outer instance; a test covers it.
- [This change and the planned `intellij-wsl-language-server` both change the provider and the command builder] → Whichever lands second adapts; the WSL kind then applies to each module's interpreter.

## Migration Plan

None. Nothing stored changes; the analysis caches are rebuilt in the new folders. A rollback restores one server per project.

## Open Questions

1. **Robot files outside every module**, for example a resource file opened from a library in the interpreter's `site-packages` with Go to Definition. With one module, today's server serves such a file. Options:
   - No server: the file gets no completion, diagnostics or hover, as in VS Code with several folders. Projects with one module lose that for such files compared to today.
   - The server of the chosen module serves it: as today with one module; with several modules, the file is analyzed with the chosen module's environment, which may not be the one it came from.
   - The server of the module whose interpreter or libraries contain the file, through `ProjectFileIndex.getOrderEntriesForFile`; with no or several such modules, one of the two options above.

   Whichever is chosen adds a requirement to `intellij-language-server` and fills the conditional task 3.3.
2. **What the module choice decides in the end.** Options:
   - As in this change: discovery, the profile list and the defaults of new run configurations follow the chosen module; the detection and the notification stay.
   - All of them per module too, and the choice goes away: one discovery per module with its interpreter and folder, the profiles of each module's `robot.toml`, and new run configurations with the interpreter of the file's module. That changes `intellij-test-discovery`, `intellij-configuration-profiles` and `intellij-run-configurations` and needs its own change, after this one.
