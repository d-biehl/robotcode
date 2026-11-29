# Design

## Context

See proposal.md for the motivation. The current state that shapes the approach, checked on 2026-10-03 against PyCharm 2026.1 (PY-261.22158.340, javap and decompiled classes from the Gradle cache), which the plugin still builds against, and on 2026-11-28 against the code on main, where each module has its own language server, and against the LSP4IJ 0.30.1 sources:

**Plugin code on main:**
- Each module is a Robot Framework project of its own: it has its own language server instance (LSP4IJ's per-folder instances through `RobotCodeModuleWorkspaceFolderStrategy`, one `RobotCodeLanguageServer(project, module)` each), its own discovery and its own profile list. A file outside every module is served by the one module whose SDK or libraries hold it, or else by the only module of the project.
- `buildRobotCodeCommandLine(…, module)` builds every robotcode process of a module as a local `GeneralCommandLine(<interpreter home path>, "-u", "-X", "utf8", <bundled robotcode>, <robotcode arguments>)` with the module's folder, its first content root, as working directory; `robotCodeArguments` is the pure function of the robotcode arguments. The builder throws `CantRunException` with the module's text when the module's interpreter is not usable.
- `RobotCodeEnvironment` keeps one check per interpreter, identified by kind (`NONE`, `LOCAL`, `REMOTE`), SDK name and home path, which the modules with the same interpreter share. `classifyInterpreter` gives the results that need no process, such as "remote, not supported yet" for the `REMOTE` kind or a local path that does not exist; otherwise one probe process runs a snippet that prints the Python and Robot Framework versions as one JSON line, with a 30-second limit. The banner, the builder and the client features (`isServedByItsModule`) read the state of the module's interpreter; the texts name the module in a project with several modules.
- The connection provider listens on `127.0.0.1`, starts `language-server --socket <port>`, waits for the connection with a liveness check, forwards stdout from LSP4IJ's pipe to the log handlers and gives the server two seconds after the exit notification. The initialization options carry the module's storage folder below the IDE's system directory.
- The "Language Server" settings page has one setting, the language server extra args, stored for the current user.
- Runs refuse a remote interpreter in `interpreterRefusal`, before the check and before a command line is built, and the run configuration's editor shows the same error.
- Discovery sends the open documents keyed by `VirtualFile.uri`, which is `Paths.get(file.path).toUri()` (`RobotCodeTestManager.kt`), and matches discovered items by scheme and path of their `uri` (`DataItems.kt`, `isSameUri`). Run markers build their state URL from the item's `source` path (`RobotCodeRunLineMarkerContributor.kt`).

**PyCharm 2026.1:**
- A WSL interpreter is a target-based SDK. Its additional data implements `TargetBasedSdkAdditionalData`, whose target configuration is a `WslTargetEnvironmentConfiguration` (type id `wsl`, which is also how PyCharm's own statistics recognize WSL interpreters), and `RemoteSdkPropertiesPaths`, whose `getInterpreterPath()` is the interpreter's path inside the distribution. `getDistribution()` returns a `WSLDistribution` for the stored id even when that distribution is no longer installed; `WslDistributionManager.getInstalledDistributions()` lists the installed ones (it runs `wsl.exe`, so it must not run on the EDT). None of these carries an `ApiStatus` annotation.
- `WSLDistribution` (no class-level annotation): `patchCommandLine(T, Project, WSLCommandLineOptions)`, `getWslPath(Path)`, `getWindowsPath(String)`, `getMntRoot()` and `getMsId()` are unannotated; `getUNCRootPath()` is `@Experimental`; the variant `patchCommandLine(T, Project, String, boolean)` is deprecated and `@Internal`. `WslPath.parseWindowsUncPath` keeps the prefix a path uses, `\\wsl.localhost\` or `\\wsl$\`; the platform's own default prefix is `\\wsl.localhost\` on Windows 11 and `\\wsl$\` before.
- `patchCommandLine` runs the command through the IDE's WSL agent (IJent) when it is available, and otherwise rewrites it to `wsl.exe --distribution <id> …`. The default options run the command in the user's login shell. With `setExecuteCommandInShell(false)`, both modes run the command directly (`--exec`, or a direct spawn) and take the working directory from the command line's directory: `wsl.exe` translates the Windows working directory, the agent converts it with `getWslPath`. In that mode the agent passes the `ProcessBuilder`'s environment to the process as it is.
- `WslTargetEnvironment` and its request are deprecated in favour of `EelTargetEnvironment` (`@Internal`); the configuration class is not.
- `WslSync.syncWslFolders` makes a folder inside the distribution equal to a Windows folder, comparing hashes and copying only the files that differ; PyCharm brings its helpers into a distribution this way (`~/.pycharm_helpers`). It is internal API: the class carries no annotation, but the `package-info.java` of `com.intellij.execution.wsl.sync` marks the whole package `@ApiStatus.Internal`, and `verifyPlugin` reports every use.

**Eel API** (checked on 2026-11-28 in the 2026.1, 2026.2 and 2026.3 distributions, in the 2026.3 sources and in the Eel documentation of the platform, `platform/eel/docs/api/`, which marks the whole Eel API `@ApiStatus.Experimental`):
- `EelPathUtils.transferLocalContentToRemote(source, target)` copies a local file or folder to an Eel host, such as a WSL distribution. The class is `@ApiStatus.Internal` in 2026.1 and `@ApiStatus.Experimental` from 2026.2 on, and its overloads differ between 2026.1, 2026.2 and 2026.3, so that no call links against all three.
- From 2026.3 on, `EelServerDeploymentUtils.findOrDeployServer(target, pathToCopy)` (`@ApiStatus.Experimental`) deploys a plugin's server files to an Eel host, once per plugin version, below the host's system folder (`server-deployments/<plugin id>/<plugin version>/<name>`). It reuses a copy when a marker `<name>.deployed`, written after the transfer, lies next to it, and repairs no copy.

**PyCharm 2026.3** (checked on 2026-11-28 in PyCharm 2026.3.0.2 on the Windows VM and in its sources at `pycharm/263.7307.351`):
- "Add Interpreter → On WSL…" still creates the form above: `PyTargetAwareAdditionalData` with a `WslTargetEnvironmentConfiguration`, home path `/usr/bin/python3`, `PythonSdkUtil.isRemote` true.
- "Add Local Interpreter → Select existing" with a path such as `\\wsl.localhost\Ubuntu\usr\bin\python3` creates a second form: a plain `PythonSdkAdditionalData` without a target, home path `//wsl.localhost/Ubuntu/usr/bin/python3`, `isRemote` false. The registry key `python.eel.native`, off by default, does not matter for it. PyCharm 2026.1 and 2026.2 load such an SDK as invalid (`PyInvalidSdk`), so the second form exists from 2026.3 on.
- `GeneralCommandLine` starts a process whose executable lies on a WSL path inside the distribution, through the IDE's WSL agent; it converts arguments that are `\\wsl…` paths and leaves `C:\` paths and the environment as they are. So RobotCode takes such an SDK for a local one today: its probe happens to run inside WSL, but the bundled tool's `C:\` path, the working directory and the server's connection would not work.
- `patchCommandLine` runs a command through the agent unless `WSLCommandLineOptions.isLaunchWithWslExe()` is true. A new options object takes that flag from the registry key `wsl.use.remote.agent.for.launch.processes` (default true, no restart needed), and `setLaunchWithWslExe`, unannotated in 2026.1 to 2026.3, sets it per command line. With the key off, the language server ran on the VM as `wsl.exe --distribution <id> --exec …`, below the distribution's `/init`.
- Without the mount of the Windows drives (`[automount] enabled=false`), the IDE's WSL agent does not start (it exits with code 1, and the IDE cannot read the distribution's mount root), and PyCharm opens no project inside the distribution; it opens an empty placeholder project instead (seen on the VM on 2026-11-28).
- `WslPath.parseWindowsUncPath`, unannotated in 2026.1 to 2026.3, gives the distribution id and the Linux path of such a home path, also in its `//wsl…` form, but only on Windows: elsewhere it returns `null` (`WSLUtil.isSystemCompatible()`).

**LSP4IJ 0.30.1:**
- `LSPClientFeatures` (`@Experimental`, already used by the plugin's factory) has `setFileUriSupport(FileUriSupport)`. Its built-in conversion maps a file below `\\wsl.localhost\<distro>\` or `\\wsl$\<distro>\` to a `file://wsl.localhost/<distro>/…` URI and back (`WslUriConverter`); it never produces paths of the distribution.
- Several code paths ignore a client's `FileUriSupport` and use the built-in conversion: `LSPIJUtils.applyWorkspaceEdit`, used for rename, for the edits of code actions and for `workspace/applyEdit`; the code-action request of intention actions (`LSPIntentionAction`); and, as of 0.21.0, navigation links in tooltips and the reopen after a file rename. For an edit in `changes` form whose URI does not resolve, `applyWorkspaceEdit` creates the file.
- `initialize` carries `processId`, the IDE's own process id, and for an instance `rootUri`, the instance root, which is the module's folder, and the workspace folders, which LSP4IJ limits to those that belong to the instance; it sets them before it calls the client features' `initializeParams` hook. The client features have no public access to their instance. `rootPath` is the IDE's path; the server uses `rootUri`. LSP4J marks `rootUri` as deprecated.
- After `start()`, `LanguageServerWrapper` reads the provider's `getPid()`, only to show the id in the Language Servers view. `OSProcessStreamConnectionProvider.getPid()` returns `process.pid()`, which throws `UnsupportedOperationException` for a process that the IDE's WSL agent started (`IjentChildProcessAdapter`), so LSP4IJ fails the start of such a server (seen on the Windows VM on 2026-11-28; unchanged on LSP4IJ's main).
- For a stdio server, `OSProcessStreamConnectionProvider` decodes stdout with the command line's charset and writes it UTF-8 encoded into a pipe, which `getInputStream()` returns. Before the start it looks up an executable given as a bare name in the command line's environment; an executable given as a path, as in a patched WSL command line, stays as it is.

**Server:**
- Every file URI passes through `robotcode.core.uri.Uri`: incoming URIs as `Uri(uri).normalized()`, which converts to a path and back; outgoing ones from `Uri.from_path` (40 call sites in 13 files of the language server, the robot diagnostics, the analyzer and `discover`; `as_uri()` appears only in `uri.py` itself and in the results renderer of `robotcode results`). Rename and code actions answer with `documentChanges` that carry the document's own URI.
- `discover` writes item `uri`s with `Uri.from_path`, `source` as a plain path, and reads the open documents from stdin keyed by `Uri(k).normalized()`.
- The parent-process watcher starts only if `pid_exists(processId)` is true at `initialize`.
- `language-server --socket <port>` connects to a port the client listens on. `language-server --tcp <port>` listens, by default on `127.0.0.1`, and serves every connection until it is ended (`jsonrpc2/server.py`, `start_tcp`); it reports no port that the system chose, and the language server does nothing when a connection closes, so only the exit notification and the parent-process watch end it.
- In stdio mode the protocol goes to `sys.__stdout__.buffer`. Library and variable-file loading capture Python-level output (`_std_capture`); nothing else protects stdout. The read loop reads the descriptor with `os.read` and keeps polling at the end of input, so the process does not end when its input closes. The REPL server runs its JSON-RPC server in a thread and starts its interpreter while that server's input may already be at its end.
- Internal options are hidden global options of the root command (`--default-path`, `--launcher-script`). The bundled libraries are installed with `pip --implementation py`, so they are pure Python.

**VS Code:** `robotcode.languageServer.mode` chooses the connection, `stdio`, `pipe`, `socket` or `tcp`, by default `pipe`; `robotcode.languageServer.tcpPort` connects to a server started beforehand with `--tcp`.

**Measured on the Windows VM** (2026-11-28, PyCharm 2026.3.0.2, Ubuntu 26.04 in WSL 2, a bundled folder of 26 MB):
- From the plugin folder through the drive mount, the language server needed about 145 s until it listened (148 s after `wsl --shutdown`, 143 s warm): Python's imports read many small files over the mount's 9P protocol.
- From a folder inside the distribution, it listened after 2 to 3 s.
- `cp` of the bundled folder from the mount into the distribution took 233 s; a zip file of it (6.9 MB) took 1.4 s to pack and 1.1 s to extract.
- `WslSync` took 1.6 s for the first sync into an empty folder and 1.1 s when nothing had changed.
- With the deployment of this change (task 4.3), extracting the copy took 1 to 2 s at the first check of a version. After `wsl --shutdown`, the project was open 31 to 45 s after the IDE started, and the language server was connected 10 to 17 s after the Robot file was opened; a restart of the server took about 3 s.

**WSL 2 networking:** in the default NAT mode, `127.0.0.1` inside the distribution is not the Windows loopback; with `localhostForwarding`, which is on by default, Windows forwards connections to `localhost:<port>` to a listener inside the distribution. In mirrored mode, Windows and the distribution share the loopback. Windows named pipes and Unix sockets do not cross into a WSL 2 distribution.

**The community fix (#433 report):** it converts in `uri.py`, switched on by environment variables: incoming UNC URIs to Linux paths when `WSL_DISTRO_NAME` or a JetBrains flag is set, incoming drive URIs to `/mnt/<drive>`, and `from_path` to UNC URIs when the flag is set. A Kotlin `FileUriSupport` maps the Linux URIs that still came back to WSL files. It also contains unrelated changes: a semantic model flag, nested variables, cache metadata and CLI aliases.

## Goals / Non-Goals

**Goals:**

- One mapping between the IDE's and the distribution's view of files, computed by the plugin and applied the same way by the plugin and the server.
- No change for local interpreters with the default settings, for VS Code and for the command line.
- A connection to a server in WSL that works without user setup in WSL's default networking, and a choice of connection when it does not.
- The WSL interpreter joins the environment check as one more kind: same results model, consumers and triggers.
- Each module goes by its own interpreter: in a project whose modules use local and WSL interpreters, the processes of each module run where its interpreter is.
- Only non-internal platform API.

**Non-Goals:**

- Run and Debug inside WSL; Docker, SSH and other targets.
- Installing robotcode into the distribution's Python environments, or using a robotcode installed there.
- Translating absolute paths that users type into settings.
- Working around LSP4IJ's own WSL conversion beyond what the server's URIs can do.

## Decisions

### Recognizing a WSL interpreter

A small function returns, for an SDK, the WSL distribution and the interpreter path in two cases: when the SDK's additional data is a `TargetBasedSdkAdditionalData` with a `WslTargetEnvironmentConfiguration` and implements `RemoteSdkPropertiesPaths` (an interpreter added "On WSL"), and when the SDK has no target and `WslPath.parseWindowsUncPath` parses its home path (a WSL Python added as a local interpreter, from PyCharm 2026.3 on); the distribution then comes from the parsed path. The tests that need such a path run on Windows only, as in the CI's `windows-latest` job, because the platform parses it nowhere else. Otherwise it returns `null`. `pythonInterpreterOf` gives both the new kind `WSL`, before it tests for the generic `REMOTE` kind; the rest of this design does not tell the two forms apart. The interpreter's identity stays kind, SDK name and home path.

Alternatives:
- `PyTargetAwareAdditionalData` from the Python plugin: the same data, but a class of a PythonCore module, while the platform interfaces suffice.
- The type id `wsl` alone: it does not give the distribution.
- A parser of the plugin's own, so that these tests run on Linux as well: it would rebuild the platform's rules for WSL paths, which can change with PyCharm.
- Leaving the second form to PyCharm's own WSL start of local command lines: it translates neither the bundled tool's `C:\` path nor the working directory nor the server's file locations.

### Starting processes inside the distribution

One function builds the WSL form of a command line for the interpreter and its arguments: `<interpreter path> <arguments>`, with an optional IDE path as working directory, no parent environment and UTF-8, handed to `WSLDistribution.patchCommandLine` with `setExecuteCommandInShell(false)`. The result is still a `GeneralCommandLine`, so LSP4IJ's provider and `CapturingProcessHandler` start it unchanged. `buildRobotCodeCommandLine` calls it for a module whose interpreter has the WSL kind, with the module folder as working directory and `-u -X utf8 <the tool in the distribution's copy of the bundled folder> <the module's mapping options> <robotcode arguments>`, so every robotcode process of the module (its language server, both discovery calls and its profile list) gets the WSL form. The environment probe and the deployment snippet call it without a working directory, because they belong to the interpreter, not to a module, and run before the state allows the builder. Process creation through the agent blocks; all callers already run on background threads. The connection provider overrides `getPid()` and returns `null` when the process throws `UnsupportedOperationException`, as a process of the agent does, because LSP4IJ would otherwise fail the start of every server in WSL; the override can go once LSP4IJ handles such a process itself.

- No shell: the default login shell reads the user's startup files, and anything they print would end up in the server's protocol stream.
- No parent environment: the agent passes the `ProcessBuilder`'s environment unchanged, so the IDE's Windows `PATH` and other variables would reach the Linux process.

Alternatives:
- PyCharm's target API (`TargetEnvironmentRequest`, `@Experimental`): an asynchronous environment preparation that yields a `Process`, which LSP4IJ's provider cannot take, for processes that need no upload and no port.
- A hand-built `wsl.exe` command: duplicates the platform and skips the agent.

### The bundled robotcode, deployed into the distribution once per version

The check of a WSL interpreter deploys the bundled folder (`data/bundled`) into the distribution the way `findOrDeployServer` does, with public API only:
- The plugin packs the folder once per plugin version into a zip file below the IDE's system directory, through a temporary file that it renames when the file is complete.
- After a usable probe, the check runs a deployment snippet with the interpreter. It reads the zip file through the distribution's mount of the Windows drives, extracts it into a temporary folder next to `~/.cache/robotcode/intellij/<plugin version>/bundled`, renames that folder to `bundled` and only then writes the marker `bundled.deployed` beside it. A `bundled` folder with its marker is used as it is, so a later check only starts the snippet. The snippet also removes the folders of other versions and prints the copy's path.
- A usable result keeps that path, and the builder starts every robotcode process of the module with the tool in it (`<copy>/tool/robotcode`).

A folder per version keeps an IDE with a newer plugin from replacing files under a server that still runs. Deployments into one distribution run one at a time. A `TODO:` comment at the deployment names `findOrDeployServer` as its replacement once 2026.3 is the plugin's minimum version; the copy then moves below the distribution's system folder.

Alternatives:
- Reading the bundled folder through the distribution's mount of the Windows drives: no copy, but about 145 s until the server listened, against 2 to 3 s from a copy.
- Copying the folder with `cp` over the mount: 233 s.
- `WslSync`: it compares hashes and repairs changed files at every check in about 1 s, but it is internal API.
- `EelServerDeploymentUtils.findOrDeployServer`: the platform's helper for exactly this, but only from 2026.3 on; the plugin builds against 2026.1, where `transferLocalContentToRemote` is internal and its overloads differ from the later versions.
- A zip file shipped in the plugin: the plugin file grows by 6.9 MB.
- Importing robotcode from a zip file (`zipimport`): code that reads files next to its modules through `__file__` breaks.
- A robotcode installed in the WSL environment: the version would drift from the plugin's.

### The connection mode is a setting

The "Language Server" page gets the setting "Mode", after VS Code's `robotcode.languageServer.mode`, stored for the current user like the extra args, with the values "Automatic", the default, "stdio", "socket" and "tcp". "Automatic" is socket for a module with a local interpreter, as today, and tcp for a module with a WSL interpreter. Each module's provider takes the mode of its interpreter's kind when it starts, so a project whose modules use both kinds runs both connections side by side, and a changed mode restarts the servers through the existing snapshot of their command lines. VS Code's `pipe` is left out: it does not cross into a WSL 2 distribution, and locally the socket mode serves the same purpose.

Alternatives:
- A fixed connection per kind, without a setting: no way out when WSL's localhost forwarding is off or blocked.
- tcp as the default for every kind: changes the local connection that works today.
- A setting only for modules with a WSL interpreter: a setting that VS Code has would act differently in PyCharm.

### tcp: the server listens, the plugin connects

In tcp mode, the plugin takes a port that is free on the Windows loopback, starts `language-server --tcp <port>` with the one-client option (next decision), and connects to `127.0.0.1:<port>`, trying again until the server listens, with the liveness check and the 60-second limit of the socket mode. For a server inside WSL, the connection reaches the listener on the distribution's loopback through WSL's localhost forwarding in NAT mode, and directly in mirrored mode. The plugin chooses the port because the server reports none; a port that is taken inside the distribution ends the server with its error before the plugin connects, which fails the start like any failed start. stdout carries no protocol in this mode, so the provider forwards it to the log as in socket mode.

Alternatives:
- The server chooses the port and reports it: the plugin would have to read it from the server's output, or from a file written over the drive mount.
- socket mode for a server in WSL: in NAT mode, the server would have to connect to the Windows host's address on WSL's virtual adapter, where the plugin would have to listen instead of on the loopback, behind a firewall rule. It stays available as a mode for mirrored networking.

### A tcp server for one client

A hidden option of `language-server`, internal for IDE clients like `--path-mapping`, makes the tcp mode serve one client: the server stops listening when the first connection is made and shuts down when that connection closes, the way it does after the exit notification. The plugin passes it in tcp mode for every interpreter kind, so that a server whose IDE ended without stopping it ends with the connection, also inside WSL, where no process id tells the server that the IDE is gone. Without the option, tcp mode serves every connection as before, so a server started by hand for VS Code's `robotcode.languageServer.tcpPort` keeps accepting VS Code after a window reload.

Alternatives:
- Ending every tcp server with its first connection: breaks that VS Code workflow.

### stdio: the protocol on standard input and output

In stdio mode, the provider starts `language-server --stdio`, opens no socket, and lets LSP4IJ's base class provide the streams. It does not forward the stdout pipe to the log, because that pipe carries the protocol. The mode needs no network at all, so it is the way out when WSL's localhost forwarding is off or blocked.

### A stdio mode that keeps stdout clean and ends with its input

In `jsonrpc2/server.py`, `start_stdio` writes the protocol to a duplicate of file descriptor 1 and points file descriptor 1 at stderr, so that `print`, native writes and child processes, such as the library-loading workers, end up on stderr, which LSP4IJ shows in the server's log. The read loop ends when a read returns no data, which on the blocking standard input means the end of input; the server then shuts down the way it does after the exit notification. The redirect applies to every server on standard input and output; the end with the input applies to the language server, because the REPL server starts its interpreter while its server's input may already be at its end.

Alternatives:
- Redirecting only `sys.stdout`: native writes and inherited descriptors of child processes still reach the protocol.
- Keeping the parent-process watch as the only end: the IDE's process id means nothing inside the distribution (next decision).

### No IDE process id for a server in WSL

The factory's client features override `initializeParams`: they take the module whose first content root, the root of its instance, is among the params' workspace folders, and set `processId` to `null` when that module's interpreter has the WSL kind; `rootUri` would name the same folder, but LSP4J marks it as deprecated. Otherwise the server's `pid_exists` check runs against an unrelated Linux process with the same number, and could end the server when that process ends.

### URIs are translated by the server, from a table the plugin passes

The plugin passes a module's mapping as one hidden global option per root, `--path-mapping <client URI root>=<local path root>`, to the module's language server and to its `discover` calls. `robotcode.core.uri` keeps the table for the process:
- an incoming `file:` URI whose scheme, host and first path segment (drive letter or distribution) match a client root, ignoring case, becomes the local root plus the unquoted rest;
- `Uri.from_path` turns a path below a local root into the client root plus the quoted rest; the longest root wins;
- with an empty table, nothing changes.

The plugin builds the roots in exactly the form the IDE's own URIs have:
- the interpreter's distribution with the prefix the module's folder uses, for example `file://wsl.localhost/Ubuntu/=/`, or the platform's default prefix for a module on a Windows drive;
- each Windows drive root that exists, for example `file:///C:/=/mnt/c/`, with the distribution's mount root.

The plugin installs no `FileUriSupport`.

Why the server, compared with the community fix:
- LSP4IJ applies rename and code-action edits and builds the intention requests with its built-in conversion, which bypasses a `FileUriSupport`. A mapping only in the plugin therefore breaks rename and quick fixes, or creates files for `changes` edits. The built-in conversion does understand `file://wsl.localhost/<distro>/…`, so a server that speaks the IDE's URIs works with every LSP4IJ code path, and a second mapping layer in the plugin could only disagree with it.
- The server already funnels every URI through `Uri`, so one mapping covers the language server and `discover`.
- An explicit table instead of environment heuristics: `WSL_DISTRO_NAME` is set in every WSL process, so the fix's conversion also runs where nobody asked for it, for example under VS Code Remote - WSL.
- Both directions for drive files: the fix sent `/mnt/c/…` back as `file://wsl.localhost/<distro>/mnt/c/…`, which the IDE opens as a second copy of the file.
- Exact client forms: `\\wsl$\` and `\\wsl.localhost\` are different roots in the IDE's file system, and `isSameUri` compares paths case-sensitively, so the server must write the drive letter and the prefix as the IDE does.
- The fix's unrelated changes are not part of this change.

Alternatives:
- Plugin only, with a `FileUriSupport`: incomplete, see above.
- Rewriting every message in the plugin's own stream: parsing and re-serializing every message, and guessing which strings are URIs.

### The plugin maps its own paths with the same table

A pure Kotlin mapper over strings holds a module's roots, with the prefix of the module's folder from `WslPath.parseWindowsUncPath` (its `wslRoot`), and converts paths in both directions with the same longest-root rule. It gives whether the module's folder can be reached from the distribution (next decision), the distribution path of the zip file with the bundled folder, the distribution paths of the Python path entries that the switches for content and source roots add, for discovery and the server's settings, leaving out an entry without a mapping, and the IDE path of each discovered item's `source`, which the run markers use for their state URL. The open documents that discovery receives keep their IDE URIs; the server translates them. Java writes the URI of a `\\wsl$\` path as `file:////wsl$/…`, so the test manager writes its file URIs in the server's form `file://wsl$/…`, which the server translates and the discovered items' URIs match. The mapper itself takes the prefix as a parameter and calls no Windows-only API, so its unit tests run on Linux.

### The environment check for the WSL kind

The check of a WSL interpreter stays a check of the interpreter, which the modules that use it share. Before it runs the interpreter, it checks that the distribution is among the installed ones and reads the distribution's mount root, in the background like the probe. Then it runs the probe snippet through the WSL command-line function, and with a usable answer the deployment snippet (decision above), so that an interpreter that is too old gets its own result and nothing is deployed for it. A deployment that fails, or a zip file that does not lie on a drive the distribution mounts, gives the result about the bundled files. A usable result of a WSL interpreter keeps the distribution, its mount root and the copy's path. Time limit, logging and retry of the probe are those of a local interpreter; the deployment gets a limit of its own, 2 minutes, because a first deployment reads the zip file through the drive mount, and a deployment that times out is logged as such.

Whether a module's folder can be reached from the distribution is a result of the module, decided without a process: the module's mapper, built from the distribution and mount root of the usable result, converts the folder's IDE path. A folder without a mapping, such as a folder of another distribution or on a network share, gives the module the result that its folder cannot be reached from the interpreter's distribution, and the module gets no server and no discovery. The state of a module, which the banner, the builder and the client features read, is that result when it applies and otherwise the state of its interpreter, so the other modules with the same interpreter keep theirs. The results and their texts are those of the spec, with the module's name in a project with several modules, as for the other results.

Alternatives:
- The module folder as part of the check's identity: one probe process per module, also for modules with the same interpreter, while a cold WSL start takes seconds; and the triggers, an SDK change and Retry, would have to find every variant.
- The folders of all modules in the interpreter's check: one module that cannot be reached would make the interpreter unusable for every module that uses it.

### Runs stay refused for the WSL kind

`interpreterRefusal` refuses the WSL kind as it refuses the other remote kinds, with the same text, before the check and before a command line is built, so the WSL form of the builder never starts a run; the run configuration's editor shows the same error. The requirement "Runs with remote interpreters" of `intellij-run-configurations` already says this for WSL interpreters, so the spec adds none.

### The environment results as modified requirements

The spec modifies the two requirements on remote interpreters in `intellij-python-environment`: the "not supported yet" result no longer applies to WSL interpreters, and a WSL interpreter is recognized without a local process as well. Both blocks are copied from the main spec as of 2026-11-28.

## Risks / Trade-offs

- [`LSPClientFeatures` is `@Experimental`] → The plugin already depends on it; the change adds one override. `verifyPlugin` against 261 and the newer configured versions reports changes.
- [PyCharm moves WSL interpreters to another configuration class, as the deprecation of `WslTargetEnvironment` in favour of an internal Eel environment suggests] → Recognition lives in one function with a test; an SDK it does not recognize falls back to the "remote, not supported yet" result, not to a broken server.
- [The agent and `wsl.exe` modes differ: the environment of a process started without shell, and the translation of the working directory in `wsl.exe` mode] → On the VM, both modes gave the language server the module's folder as working directory, and completion, Go to Definition and hover worked in both; the manual check covers the environment (task 4.3).
- [WSL's localhost forwarding is off (`localhostForwarding=false`), or does not reach a listener on the distribution's loopback] → The start of a WSL module's server in tcp mode fails with the connection's time limit, and its message names the stdio mode as the way out; task 4.3 checks NAT and mirrored mode and `localhostForwarding=false`.
- [Another local process connects to the tcp listener before the plugin] → The server serves only that client and the plugin's start fails; it is the same window as the socket mode's listener on the loopback.
- [In stdio mode, output before the server points file descriptor 1 at stderr, such as a `.pth` file that prints when the interpreter starts, reaches the protocol stream] → It does not concern the default modes; task 4.3 notes how LSP4IJ reacts to it.
- [A copy that is damaged later, for example by a user who deletes files in it, is not repaired] → As with `findOrDeployServer`; removing the version's folder makes the next check deploy it again.
- [A rebuilt plugin with an unchanged version keeps the old zip file and the old copy] → Only local builds; development builds have versions of their own (`-dev.N`).
- [A deployment that is interrupted leaves a temporary folder, or a `bundled` folder without its marker] → The next deployment removes it and extracts again.
- [Two IDEs with different RobotCode versions use the same distribution] → Each deployment removes the other version's folder, and the other IDE's next check deploys it again; a server of the other version that is running can fail on a later import and is restarted.
- [Disk space] → One version folder of about 26 MB inside the distribution and one zip file of about 7 MB in the IDE's system directory; packing a new version's zip file removes those of other versions.
- [LSP4IJ asks the server's process for its id, which a process of the IDE's WSL agent does not have] → The provider's `getPid()` returns `null` for it until LSP4IJ handles such a process.
- [A cache location in the IDE's system directory is written over the drive mount] → It works through the drive root of the table; the "Project folder" location keeps the cache inside WSL.
- [LSP4IJ cannot find the file of a WSL URI whose path has characters that must be encoded, such as spaces: `UriConverterManager.findResourceFor` URL-decodes every URI with a `%` before `WslUriConverter` parses it with `new URI`, which rejects the decoded space] → Outside RobotCode. On the VM, in a project below `~/robot project`, completion, definitions and discovery worked, but no diagnostics appeared; the guide names the limitation, and it goes to LSP4IJ as an issue.
- [A cold WSL start takes longer than the probe's 30 seconds] → The check reports a timeout and checks again on the next trigger; task 4.3 records the time after `wsl --shutdown`.
- [A file outside every module, such as a resource file from the WSL interpreter's `site-packages`, is served by the one module whose SDK roots hold it] → PyCharm keeps a WSL SDK's library roots as `//wsl.localhost/` paths in both forms. On the VM, the module whose SDK held such a file served it; with two modules on the same WSL SDK, none did, as for any project with several modules; in a project with one module, the only module serves it anyway.
- [Absolute paths typed into settings, such as a Python path entry, reach the server unchanged] → In a module with a WSL interpreter they must be distribution paths or relative paths.
- [The second form depends on PyCharm 2026.3 keeping a WSL Python as a local SDK with a UNC home path] → Recognition lives in the same function, with a test per form; task 4.3 adds such an interpreter on the VM.
- [The copied requirement blocks drift from the main spec] → Copy them again if another change modifies them before this change is archived.
- [Long command lines, one mapping option per drive] → Only existing drive roots, usually a handful.

## Migration Plan

None. The new "Mode" setting starts at "Automatic", which keeps today's connection for local interpreters, and the server's new options are only passed by the plugin.

## Open Questions

None. Whether the maintainer's PyCharm can be switched to `wsl.exe` launching for the manual check was answered on 2026-11-28: the registry key `wsl.use.remote.agent.for.launch.processes` does it (see Context).
