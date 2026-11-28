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

**PyCharm 2026.3** (checked on 2026-11-28 in PyCharm 2026.3.0.2 on the Windows VM and in its sources at `pycharm/263.7307.351`):
- "Add Interpreter → On WSL…" still creates the form above: `PyTargetAwareAdditionalData` with a `WslTargetEnvironmentConfiguration`, home path `/usr/bin/python3`, `PythonSdkUtil.isRemote` true.
- "Add Local Interpreter → Select existing" with a path such as `\\wsl.localhost\Ubuntu\usr\bin\python3` creates a second form: a plain `PythonSdkAdditionalData` without a target, home path `//wsl.localhost/Ubuntu/usr/bin/python3`, `isRemote` false. The registry key `python.eel.native`, off by default, does not matter for it. PyCharm 2026.1 and 2026.2 load such an SDK as invalid (`PyInvalidSdk`), so the second form exists from 2026.3 on.
- `GeneralCommandLine` starts a process whose executable lies on a WSL path inside the distribution, through the IDE's WSL agent; it converts arguments that are `\\wsl…` paths and leaves `C:\` paths and the environment as they are. So RobotCode takes such an SDK for a local one today: its probe happens to run inside WSL, but the bundled tool's `C:\` path, the working directory and the server's connection would not work.
- `WslPath.parseWindowsUncPath`, unannotated in 2026.1 to 2026.3, gives the distribution id and the Linux path of such a home path, also in its `//wsl…` form.

**LSP4IJ 0.30.1:**
- `LSPClientFeatures` (`@Experimental`, already used by the plugin's factory) has `setFileUriSupport(FileUriSupport)`. Its built-in conversion maps a file below `\\wsl.localhost\<distro>\` or `\\wsl$\<distro>\` to a `file://wsl.localhost/<distro>/…` URI and back (`WslUriConverter`); it never produces paths of the distribution.
- Several code paths ignore a client's `FileUriSupport` and use the built-in conversion: `LSPIJUtils.applyWorkspaceEdit`, used for rename, for the edits of code actions and for `workspace/applyEdit`; the code-action request of intention actions (`LSPIntentionAction`); and, as of 0.21.0, navigation links in tooltips and the reopen after a file rename. For an edit in `changes` form whose URI does not resolve, `applyWorkspaceEdit` creates the file.
- `initialize` carries `processId`, the IDE's own process id, and for an instance `rootUri`, the instance root, which is the module's folder; LSP4IJ sets both before it calls the client features' `initializeParams` hook. The client features have no public access to their instance. `rootPath` is the IDE's path; the server uses `rootUri`.
- For a stdio server, `OSProcessStreamConnectionProvider` decodes stdout with the command line's charset and writes it UTF-8 encoded into a pipe, which `getInputStream()` returns. Before the start it looks up an executable given as a bare name in the command line's environment; an executable given as a path, as in a patched WSL command line, stays as it is.

**Server:**
- Every file URI passes through `robotcode.core.uri.Uri`: incoming URIs as `Uri(uri).normalized()`, which converts to a path and back; outgoing ones from `Uri.from_path` (40 call sites in 13 files of the language server, the robot diagnostics, the analyzer and `discover`; `as_uri()` appears only in `uri.py` itself and in the results renderer of `robotcode results`). Rename and code actions answer with `documentChanges` that carry the document's own URI.
- `discover` writes item `uri`s with `Uri.from_path`, `source` as a plain path, and reads the open documents from stdin keyed by `Uri(k).normalized()`.
- The parent-process watcher starts only if `pid_exists(processId)` is true at `initialize`.
- `language-server --socket <port>` connects to a port the client listens on. `language-server --tcp <port>` listens, by default on `127.0.0.1`, and serves every connection until it is ended (`jsonrpc2/server.py`, `start_tcp`); it reports no port that the system chose, and the language server does nothing when a connection closes, so only the exit notification and the parent-process watch end it.
- In stdio mode the protocol goes to `sys.__stdout__.buffer`. Library and variable-file loading capture Python-level output (`_std_capture`); nothing else protects stdout. The read loop polls `peek(1)` and keeps polling at the end of input, so the process does not end when its input closes.
- Internal options are hidden global options of the root command (`--default-path`, `--launcher-script`). The bundled libraries are installed with `pip --implementation py`, so they are pure Python.

**VS Code:** `robotcode.languageServer.mode` chooses the connection, `stdio`, `pipe`, `socket` or `tcp`, by default `pipe`; `robotcode.languageServer.tcpPort` connects to a server started beforehand with `--tcp`.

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
- Copying robotcode into the distribution, or using a robotcode installed there.
- Translating absolute paths that users type into settings.
- Working around LSP4IJ's own WSL conversion beyond what the server's URIs can do.

## Decisions

### Recognizing a WSL interpreter

A small function returns, for an SDK, the WSL distribution and the interpreter path in two cases: when the SDK's additional data is a `TargetBasedSdkAdditionalData` with a `WslTargetEnvironmentConfiguration` and implements `RemoteSdkPropertiesPaths` (an interpreter added "On WSL"), and when the SDK has no target and `WslPath.parseWindowsUncPath` parses its home path (a WSL Python added as a local interpreter, from PyCharm 2026.3 on); the distribution then comes from `WslDistributionManager` by the parsed id. Otherwise it returns `null`. `pythonInterpreterOf` gives both the new kind `WSL`, before it tests for the generic `REMOTE` kind; the rest of this design does not tell the two forms apart. The interpreter's identity stays kind, SDK name and home path.

Alternatives:
- `PyTargetAwareAdditionalData` from the Python plugin: the same data, but a class of a PythonCore module, while the platform interfaces suffice.
- The type id `wsl` alone: it does not give the distribution.
- Leaving the second form to PyCharm's own WSL start of local command lines: it translates neither the bundled tool's `C:\` path nor the working directory nor the server's file locations.

### Starting processes inside the distribution

One function builds the WSL form of a command line for the interpreter and its arguments: `<interpreter path> <arguments>`, with an optional IDE path as working directory, no parent environment and UTF-8, handed to `WSLDistribution.patchCommandLine` with `setExecuteCommandInShell(false)`. The result is still a `GeneralCommandLine`, so LSP4IJ's provider and `CapturingProcessHandler` start it unchanged. `buildRobotCodeCommandLine` calls it for a module whose interpreter has the WSL kind, with the module folder as working directory and `-u -X utf8 <bundled robotcode, distribution path> <the module's mapping options> <robotcode arguments>`, so every robotcode process of the module (its language server, both discovery calls and its profile list) gets the WSL form. The environment probe calls it with its snippet and without a working directory, because it belongs to the interpreter, not to a module, and runs before the state allows the builder. Process creation through the agent blocks; all callers already run on background threads.

- No shell: the default login shell reads the user's startup files, and anything they print would end up in the server's protocol stream.
- No parent environment: the agent passes the `ProcessBuilder`'s environment unchanged, so the IDE's Windows `PATH` and other variables would reach the Linux process.

Alternatives:
- PyCharm's target API (`TargetEnvironmentRequest`, `@Experimental`): an asynchronous environment preparation that yields a `Process`, which LSP4IJ's provider cannot take, for processes that need no upload and no port.
- A hand-built `wsl.exe` command: duplicates the platform and skips the agent.

### The bundled robotcode through the drive mount

The tool path inside the distribution is `distribution.getWslPath(<bundled robotcode>)`, by default `/mnt/c/…/robotcode4ij/data/bundled/tool/robotcode`. The probe tells whether the folder is visible inside the distribution, so a distribution without the Windows drive mount gets a clear result instead of a failing server.

Alternatives:
- Copying the tool into the distribution, per plugin version: faster imports, but a copy that must be versioned, refreshed and cleaned up, which nobody asked for. If the start over the mount proves too slow (task 4.3), a follow-up can add it.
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

In `jsonrpc2/server.py`, `start_stdio` writes the protocol to a duplicate of file descriptor 1 and points file descriptor 1 at stderr, so that `print`, native writes and child processes, such as the library-loading workers, end up on stderr, which LSP4IJ shows in the server's log. The read loop ends when a read returns no data, which on the blocking standard input means the end of input; the server then shuts down the way it does after the exit notification. Both apply to every stdio client.

Alternatives:
- Redirecting only `sys.stdout`: native writes and inherited descriptors of child processes still reach the protocol.
- Keeping the parent-process watch as the only end: the IDE's process id means nothing inside the distribution (next decision).

### No IDE process id for a server in WSL

The factory's client features override `initializeParams`: they take the module whose folder the params' `rootUri` is, as the connection provider takes it from the instance root, and set `processId` to `null` when that module's interpreter has the WSL kind. Otherwise the server's `pid_exists` check runs against an unrelated Linux process with the same number, and could end the server when that process ends.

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

A pure Kotlin mapper over strings holds a module's roots and converts paths in both directions with the same longest-root rule. It gives the tool path inside the distribution (for the builder), whether the module's folder can be reached from the distribution (next decision), and the IDE path of each discovered item's `source`, which the run markers use for their state URL. The open documents that discovery receives keep their IDE URIs; the server translates them. Because the mapper does not call Windows-only API, its unit tests run on Linux.

### The environment check for the WSL kind

The check of a WSL interpreter stays a check of the interpreter, which the modules that use it share. Before it runs the interpreter, it checks that the distribution is among the installed ones and reads the distribution's mount root, in the background like the probe. Then it runs the probe snippet through the WSL command-line function, with the bundled folder's distribution path as an argument, and the snippet reports one more field: whether that folder exists. A usable result of a WSL interpreter keeps the distribution and its mount root. Time limit, logging and retry are those of a local interpreter.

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
- [The agent and `wsl.exe` modes differ: the environment of a process started without shell, and the translation of the working directory in `wsl.exe` mode] → The manual check covers the environment (task 4.3) and the working directory through the markers; if the translation fails, the builder sets the platform's working-directory option with a non-login shell instead.
- [WSL's localhost forwarding is off (`localhostForwarding=false`), or does not reach a listener on the distribution's loopback] → The start of a WSL module's server in tcp mode fails with the connection's time limit, and its message names the stdio mode as the way out; task 4.3 checks NAT and mirrored mode and `localhostForwarding=false`.
- [Another local process connects to the tcp listener before the plugin] → The server serves only that client and the plugin's start fails; it is the same window as the socket mode's listener on the loopback.
- [In stdio mode, output before the server points file descriptor 1 at stderr, such as a `.pth` file that prints when the interpreter starts, reaches the protocol stream] → It does not concern the default modes; task 4.3 notes how LSP4IJ reacts to it.
- [Slow start, because Python reads the bundled robotcode over the drive mount] → Measured in task 4.3; copying the tool is the fallback.
- [A cache location in the IDE's system directory is written over the drive mount] → It works through the drive root of the table; the "Project folder" location keeps the cache inside WSL.
- [LSP4IJ's built-in WSL conversion uses `URI.create`, which fails for paths with characters that must be encoded, such as spaces] → Outside RobotCode; task 4.3 checks a project path with a space, and the maintainer decides whether to report it to LSP4IJ.
- [A cold WSL start takes longer than the probe's 30 seconds] → The check reports a timeout and checks again on the next trigger; task 4.3 records the time after `wsl --shutdown`.
- [A file outside every module, such as a resource file from the WSL interpreter's `site-packages`, is served by the module whose SDK roots hold it, and it is not known whether PyCharm keeps a WSL SDK's library roots as `\\wsl.localhost\` paths] → In a project with one module, the only module serves it anyway; task 4.3 checks a project with two modules.
- [Absolute paths typed into settings, such as a Python path entry, reach the server unchanged] → In a module with a WSL interpreter they must be distribution paths or relative paths.
- [The second form depends on PyCharm 2026.3 keeping a WSL Python as a local SDK with a UNC home path] → Recognition lives in the same function, with a test per form; task 4.3 adds such an interpreter on the VM.
- [The copied requirement blocks drift from the main spec] → Copy them again if another change modifies them before this change is archived.
- [Long command lines, one mapping option per drive] → Only existing drive roots, usually a handful.

## Migration Plan

None. The new "Mode" setting starts at "Automatic", which keeps today's connection for local interpreters, and the server's new options are only passed by the plugin.

## Open Questions

- Can the maintainer's PyCharm be switched to `wsl.exe` launching for the manual check, for example through a registry key? If not, the check runs in the agent mode only; the approach stays the same.
