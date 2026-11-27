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

**Plugin, beyond the language server** (checked on 2026-11-27):
- `RobotCodeTestManager` runs one full discovery per project, with the interpreter of the chosen module, `project.basePath` as working directory and `rootPythonPath()` of the chosen module, and keeps one model (`testItems`, `supportsParseInclude`, `diagnostics`); run markers, context runs and the single-file rediscovery read it. `RobotCodeTestManagerEnvironmentListener` clears it when the project interpreter becomes unusable.
- The profile selection is one list in `RobotCodePersonalConfiguration.profiles`. The profile list (`readProfileList`, `RobotCodeProfileListCache`) and the selection check (`RobotCodeSelectionCheck`) run with the project interpreter and the project folder.
- A new run configuration gets the chosen module (`setModule(robotPythonModule)`) and an empty working directory, which PyCharm resolves to the project folder; a run resolves its selection against the one model.

**VS Code**, the model this change follows: each workspace folder has its own language client, its own discovery, its own profile selection (`robotcode.profiles` has the scope `resource`, and Select Configuration Profiles asks for the folder when there are several), and its own run profiles. A file outside every folder gets the client of the only folder, and none when there are several (`getLanguageClientForResource`).

**LSP4IJ 0.30.1** (the API is `@ApiStatus.Experimental`, described in its Developer Guide under "Several Language Server Instances"):
- A `WorkspaceFolderStrategy`, set through the `LSPWorkspaceFolderFeature` of the client features, turns instances on with `hasServerInstances()`. `getServerInstanceRoot(file, project, uriSupport)` gives the root of the instance that serves a file, also for directories of workspace folders, which must give themselves; a file without a root gets no instance, and LSP4IJ says so once. `belongsToServerInstance` decides which workspace folders an instance gets.
- `LanguageServerFactory.createConnectionProvider(project, instanceRoot)` and `createLanguageClient(project, instanceRoot)` create the provider and the client of an instance, on a background thread without a read action. Each instance has client features of its own.
- `LanguageServerManager`: `getLanguageServer(id, file)`, `start(id, root, options)`, `stop(id, root, options)`, `getServerStatus(id, root)`, and `getLanguageServers(id)`, which starts stopped instances. `start(id, options)` with `forceStart` creates no instance. A stop with `willDisable` and too many failed starts switch off one instance; `start` with `willEnable` or a restart switches it on again. `LSPConsoleToolWindowPanel.selectLogTab` has a variant with the root.
- Requests without a file, such as workspace symbols, go to all instances. A moved file goes to the instance of its new place.

**Earlier trial** (2026-11-03 to 11-05, `playground/lsp4ij-multi-instance-pr-design.md`): a copy of RobotCode with a strategy per module ran against the LSP4IJ branch in PyCharm 2026.1 with the modules `a` (Robot Framework 7.5) and `b` (Robot Framework 7.4.2): a file moved from `a` to `b` was served by `b` only, and `stop(id, root of a)` stopped only `a`. The copy's `RobotCodeLanguageServerManager.restart()` stopped both instances when the module detection finished, and its `start()` started nothing while the choice of a module was missing; both need the per-module manager below.

## Goals / Non-Goals

**Goals:**
- Each module is a Robot Framework project of its own, as a workspace folder is in VS Code: its language server, its discovery, its profile selection and the runs of its files use its interpreter, folder, roots and `robot.toml`.
- The choice of a module goes away, with its detection, notification and setting.
- A project with one module keeps one server, one discovery and one profile selection with the same command lines, working directory, roots and settings as before.

**Non-Goals:**
- Robot settings per module: the settings pages stay project-wide and apply to every module.
- One run across several modules.
- An instance per content root or per interpreter.
- A fallback to one server for LSP4IJ versions older than 0.30.

## Decisions

### One instance per module, rooted at its first content root

The strategy extends LSP4IJ's `ProjectWorkspaceFolderStrategy` with `hasServerInstances() = true`. `getServerInstanceRoot` finds the module of the file with `ModuleUtilCore.findModuleForFile` and returns a `WorkspaceFolder` with the URI of the module's first content root and the module's name, so the Language Servers view names the instance after the module. A content root directory gives its own module's root. `getWorkspaceFolders` lists the content roots of all modules, so with LSP4IJ's default `belongsToServerInstance` each instance gets the content roots of its module as workspace folders.

Alternatives:
- LSP4IJ's default, an instance per workspace folder: a module with a test root and a source root would get two processes with one interpreter.
- An instance per interpreter: modules that share an interpreter would share a server, although their folders, `robot.toml` and roots differ.

### Files outside every module go to the module whose environment holds them

A Robot file that belongs to no module, such as a resource file opened from a library in the interpreter's `site-packages` with Go to Definition, gets the root of the module whose SDK or libraries contain it: `ProjectFileIndex.getOrderEntriesForFile` lists the order entries that hold the file, and their owner modules are the candidates. With exactly one candidate, that module's instance serves the file. Otherwise the file is served as in VS Code: by the only module of a project with one module, and by no instance in a project with several. (Decided by the maintainer on 2026-11-26 and 2026-11-27.)

Alternatives:
- The first candidate in the order of the project, so that a resource of a virtualenv that two modules share keeps its analysis: declined by the maintainer, for the plain rule of VS Code.
- The first module with Robot Framework files for every file without a single candidate: a file from the environment of `b` would be analyzed with that of `a`.

### The factory creates the instance's provider, client and client features

`createConnectionProvider(project, root)` creates `RobotCodeLanguageServer` for the root's module: the command line of the module's interpreter, with the module's first content root as working directory. `buildRobotCodeCommandLine` takes the interpreter and the working directory as parameters, with the project's as defaults, so discovery and runs keep calling it as they do. `createLanguageClient(project, root)` creates a `RobotCodeLanguageClient` whose settings tree carries the roots of that module. The provider's initialization options use the storage folder `getProjectDataPath("robotcode")/<module name>`, so that two server processes never write the same cache files, and `rootPythonPath(module)`.

`createConnectionProvider(project)` without a root uses the first module of the project: LSP4IJ uses it only when getting the strategy fails, and then one server serves the project.

`createClientFeatures()` sets the workspace folder feature with the strategy, as the other features are set now. Its `isEnabled(file)` decides by the root first, as the LSP4IJ guide asks: false for a file whose module's interpreter is not usable, with a check requested while the state is unknown, as the factory does now; then `super.isEnabled(file)`. The factory's `isEnabled(project)` keeps only the project-wide conditions: RobotCode switched off, disabled for the session.

### The environment answers per module

`RobotCodeEnvironment` answers with `interpreterOf(module)` and `stateOf(module)`. `projectInterpreterAndState`, `projectState` and the defaults that use them go away with the module choice; every caller passes the module or the interpreter it works with. The checks stay keyed by interpreter, so modules that share an interpreter share one check. The texts of the results keep "the Python interpreter of the project" in a project with one module and name the module in a project with several.

### The manager works per instance

- At project opening and after a usable result, the manager starts, with `start(id, root, forceStart)`, the instance of each module that contains Robot Framework suite or resource files or a `robot.toml` or `.robot.toml`, and whose interpreter is usable. The same test decides which modules get a discovery and a "Profiles" row below.
- Every started instance gets its own keep-alive lease, as the one server has today, taken when the client reports `started` for its root and released when it stops.
- `isStartBlocked` becomes the set of roots whose start failed; the provider reports its own root. A restart through the manager clears the set. `isDisabledForSession` stays for the whole definition, because LSP4IJ calls `setEnabled` only for the definition.
- Restart and Clear Cache act on every instance: the cache is cleared on each running instance, then each instance is stopped and the modules above are started again; instances of other modules start again with their files.
- `environmentChanged(interpreter, state)` starts or stops the instances of the modules with that interpreter.
- `status` and `isRunning` mean "any instance", for the callers that only need to know whether RobotCode runs.

### Restart decisions per instance

The restart manager keeps a `ServerSnapshot` per root, recorded by the provider of that root. After a settings change, it builds a fresh snapshot for each root with a running instance and restarts the instances whose snapshot changed, in one debounced restart. A change of `robot.toml` and the other configuration files restarts all instances, as today: the server looks for `robot.toml` in parent folders too, so the plugin cannot tell which modules a file affects. The discovery snapshot is kept per module as well, so a settings change runs again the discoveries whose command line changed.

### Callers find the instance of their file

The status bar widget, the project info and Show Language Server Log use the module of the file in the selected editor, and without one the instance created first. The debugger hover uses `getLanguageServer(id, file)` and the status of the file's instance. `RobotCodeLanguageClient.handleServerStatusChanged` passes its root to the project info, the profile list cache and the selection check, which keep their state per module.

### One discovery per module

The test manager keeps a model per module: the test items, the parse-include support, the problems and the top-level suite. Each module with Robot Framework suite or resource files or a `robot.toml` or `.robot.toml`, the same modules whose servers start at opening, gets its own full discovery with the module's interpreter, its folder as working directory, its roots and its profile selection, once its interpreter is usable. The discoveries keep running one at a time on the manager's dispatcher. A file event, a run marker and the rediscovery of a single file go to the model of the file's module; a file outside every module has none. A change of a configuration file and the Refresh action run every discovery again; a settings change runs again those whose snapshot changed; an unusable result clears the models of the modules with that interpreter only. A failure shows one notification per module, which names the module in a project with several, and "Open robot.toml" opens the `robot.toml` of the module's folder.

Alternative: one discovery process for all modules: a process has one interpreter and one working directory.

### A profile selection per module

`RobotCodePersonalConfiguration` keeps the selected names per module name, in `.idea/workspace.xml` as today. A module without its own entry uses the list stored so far, so the selection carries over and an older version still finds it. The language server, the discovery, the profile list, its cache and the selection check of a module pass and check that module's selection.

- The "General" page shows "Profiles" once per module whose server starts at opening, with the module's name in a project with several; with one module it looks as today.
- Tools | RobotCode | Select Configuration Profiles... asks for the module first when there are several, with the module of the file in the selected editor at the top, as VS Code asks for the folder.
- The status bar widget shows the selection of the module of the file in the selected editor.
- The run configuration choice "Project selection" becomes "Module selection", the selection of the configuration's module; the stored value stays, so existing configurations keep their choice. Run with Profile... and Debug with Profile... offer the profiles of the module of what they run.
- The notification about a selected profile that does not exist comes per module and names the module in a project with several.

Alternative: one selection for all modules: declined by the maintainer on 2026-11-27, because a name that one module's `robot.toml` does not define would stop that module's discovery and runs.

### A run runs in the module of what it runs

A context configuration gets the module of its file or folder, so it runs with the module's interpreter. An empty working directory means the module's folder, instead of the project folder. A run takes its selection, its top-level suite and the parse-include support from the model of its module's discovery, and the roots of the Robot page from its module. A configuration added with "+" and the template get PyCharm's default module, the first module of the project, as PyCharm's own Python configurations do. A context run of items from several modules is not offered: a run configuration starts one process, and VS Code's way, one run per folder, has no counterpart in PyCharm.

### The module choice goes away

The detection of Robot Framework projects among the modules (`isRobotFrameworkModule` with its `pyproject.toml` and `requirements.txt` part, `resolveModuleChoice`), the notification, the banner text that asks for a choice, and the row "Module for RobotCode" on the "General" page are removed, with the setting `pythonModule`; PyCharm drops its stored value at the next save of `.idea/workspace.xml`. The test which modules are Robot Framework projects is the one of the server start above.

Alternative: keep the choice as the module of configurations added with "+": PyCharm's own default module does that without a RobotCode setting.

## Risks / Trade-offs

- [One process per module costs memory and start time in projects with many modules] → Only modules with Robot Framework files start at opening; the others start with their first opened Robot file.
- [Several discoveries take longer than one in projects with many modules] → Only the modules whose servers start at opening are discovered, one after another in the background, as the one discovery runs today.
- [A saved configuration with an empty working directory runs in its module's folder instead of the project folder] → In a project with one module whose content root is the project folder, which is the usual layout, nothing changes; the release notes name it for projects with several modules.
- [The selection stored so far applies to every module, also to one whose `robot.toml` does not define its names] → That module reports them with "Remove from Selection", which changes the selection of that module only.
- [The API is experimental in LSP4IJ and may change in a later release] → `verifyPlugin` reports it as experimental usage of LSP4IJ, which the project accepts; the plugin builds against a fixed LSP4IJ version, so a change shows at the next upgrade.
- [A user with LSP4IJ older than 0.30 gets `NoSuchMethodError` from the manager calls with a root] → IntelliJ cannot require a version of a plugin dependency; LSP4IJ 0.30 is the stable Marketplace version since 2026-11-19, and the IDE updates plugins. The release notes name LSP4IJ 0.30 as needed.
- [The cache moves into a folder per module, so existing caches are analyzed again once] → The cache layout carries no compatibility promise.
- [Nested modules: a module whose content root lies inside another module's] → `findModuleForFile` gives the inner module, and LSP4IJ's `belongsToServerInstance` keeps the inner root's folders away from the outer instance; a test covers it.
- [This change and the planned `intellij-wsl-language-server` both change the provider and the command builder] → Whichever lands second adapts; the WSL kind then applies to each module's interpreter.

## Migration Plan

The profile selection moves into an entry per module; a module without one uses the list stored so far, which stays stored. The stored module choice is dropped. The analysis caches are rebuilt in the new folders. A rollback restores one server and one discovery per project and finds the old profile list.

## Open Questions

None.
