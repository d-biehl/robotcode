# Design

## Context

See proposal.md for the motivation. The current state that shapes the approach, checked on 2026-10-29 against the code on main, PyCharm's sources at the tags `pycharm/261.22158.340` (2026.1) and `pycharm/262.10968.92` (2026.2.3), and the debugger package, and on 2026-11-28 against the code on main, PyCharm 2026.3.0.2 on the Windows VM and its sources at `pycharm/263.7307.351`:

**Builds on other changes.**
- Implemented and archived (2026-11-29): `intellij-wsl-language-server`, which this change builds on:
  - the WSL interpreter kind, for an interpreter added "On WSL" and for a WSL Python added as a local interpreter, with its probe and results. A usable result keeps the distribution, its mount root and the path of the distribution's copy of the bundled folder, `~/.cache/robotcode/intellij/<plugin version>/bundled`, which the check deploys once per plugin version;
  - the pure Kotlin path mapper (`WslPathMapper`), built from the distribution, its mount root, the existing drive roots and the UNC form of a folder, which gives whether a folder can be reached from the distribution, and `Project.wslPathMapperOf(module)` for a module's own interpreter;
  - `rootPythonPath`, which maps the Python path entries of the switches for content and source roots with the module's mapper for a module with a WSL interpreter;
  - the refusal of runs for the WSL kind in `interpreterRefusal`, which this change removes.

  Its "Mode" setting concerns only the language server. Its findings that concern runs, from the check on the Windows VM:
  - Reading the bundled folder through the drive mount took about 145 s until the language server listened, against 2 to 3 s from the copy.
  - A process that the IDE's WSL agent starts has no process id on the Windows side: its `pid()` throws `UnsupportedOperationException`.
  - WSL's localhost forwarding carried the language server's tcp connection in NAT and in mirrored networking mode; with `localhostForwarding=false`, that connection failed.
  - Without the mount of the Windows drives, the IDE's WSL agent does not start, and PyCharm opens no project inside the distribution.
- Implemented and archived:
  - `intellij-debugger-attach-python` (2026-10-30) and `intellij-attach-python-pycharm-2026-3` (2026-11-06): with "Attach Python", Debug starts the run through `RobotCodePythonDebugRunner`. It holds a subclass of PyCharm's `PyDebugRunner` and delegates every start to it, because `execute(environment)` is final in 2026.3. The Robot Framework session keeps the run's handler and test tree, and the Python session runs on the stand-in handler `RobotCodePythonSessionHandler` with PyCharm's Python debug console.
  - `intellij-language-server-per-module` (2026-11-28): an empty working directory of a run configuration is the folder of its module.
  - Earlier: `intellij-run-configuration-target`, `intellij-debugger-breakpoints`, `intellij-test-result-events`, `intellij-async-run-and-debug`, `intellij-run-stop` and `intellij-python-interpreter`.

  The plugin code below is their result.

**Plugin code on main:**
- `RobotCodeRunConfiguration` extends PyCharm's Python run configuration base, and `RobotCodeRunProfileState` extends `PythonCommandLineState`.
- `getState` refuses an interpreter for which `interpreterRefusal(pythonInterpreterOf(sdk))` gives a reason. Today that is every remote interpreter (`PythonSdkUtil.isRemote`). It then waits for the state of the run's interpreter with `ensureUsableForRun`; that state belongs to the interpreter, not to a module.
- `buildPythonExecution(request)` does three things:
  - refuses the same interpreters;
  - picks the run's debugger port with `freeDebugPort()`, an OS-assigned port;
  - returns a `PythonScriptExecution` of the bundled robotcode's local path (`RobotCodeHelpers.robotCodePath`, below the plugin's `data/bundled` folder, which holds `tool` and `libs`) with `-u -X utf8` and `--no-pager -dp . debug [--no-debug] --tcp <port> … [-- <robot arguments>]`.

  A "Files and folders" target puts its paths after `--`. `createProcessHandler(Process, String, TargetEnvironment, TargetedCommandLine)` returns `RobotCodeProcessHandler`. Both runners call `state.execute(executor)` on a background thread.
- For an interpreter added "On WSL", `WslTargetEnvironment.createProcess` waits with `runBlockingCancellable`, which needs a Job or a progress indicator in the thread (2026.3; PyCharm's own runner starts its states in a coroutine for that). The runners therefore call `state.execute(executor)` with a progress indicator.
- `RobotCodeRunConfiguration.checkConfiguration` reports the same `interpreterRefusal` as an error in the editor, besides the result of the environment check.
- The handshake runs in the run's coroutine scope once the handler has started:
  - `connectDebugger` connects to `127.0.0.1:<port>` within the run's connection timeout, and ends a run that does not connect with a console message.
  - `handshake` sends `initialize`, the configuration requests after `initialized`, `attach` with an empty map, and `configurationDone`.
  - Stop goes through `RobotCodeStopPolicy`: `terminate`, and the inherited destroy when the debugger does not confirm within five seconds.
- The converter builds the location hint as `robotcode:///` plus `Urls.newLocalFileUrl(source)` plus `?line=` (`RobotOutputToGeneralTestEventsConverter.kt`). The run markers build the same URL from the discovered item's `source`, which the WSL language server change maps to the IDE path. `RobotSMTestLocator` resolves the URL's path with `LocalFileSystem`.
- Breakpoints send `file.toNioPath().toString()` as `source.path` (`RobotCodeDebugProcess.kt`); frames open `frame.source.path` with `VfsUtil.findFile` (`RobotCodeStackFrame.kt`).
- The protocol client receives `robotEnqueued`, `robotStarted`, `robotEnded`, `robotSetFailed`, `robotLog`, `robotMessage` and `robotExited`, and fires one signal per event (`RobotCodeDebugProtocolClient.kt`).
  - Their path fields carry debuggee paths: `attributes.source` and the `source` of each failed keyword in the execution events, the `source` of log messages, and the output, log and report files of `robotExited`.
  - `robotEnqueued` and the event ids carry ids only.

**The debugger:**
- `robotcode debug --tcp <port>` listens on `127.0.0.1` unless `--bind` is given (`run.py`, `_debug_adapter_server_async`).
- `attach` accepts `pathMappings`, a list of `localRoot`/`remoteRoot` pairs (`server.py`).
  - `map_path_to_client` maps a debuggee path with the first pair whose `remoteRoot` contains it, not the longest, and builds a Windows path when `localRoot` looks like one (`debugger.py`).
  - It is applied to the sources of executing keywords before they are compared with the breakpoints, which the debugger keeps under the client's paths (a `PureWindowsPath`, case-insensitive, for a UNC or drive path), to stack frames and to the sources of output events.
- Robot events are not mapped: their ids (`<path>;<longname>[;<line>]`) and sources are debuggee paths (`listeners.py`).

**PyCharm, for an interpreter added "On WSL":**
- `PythonCommandLineState.getTargetPath(TargetEnvironmentRequest, Path)` (protected, unannotated) resolves a local path through the SDK's path mappings, or else through the request's upload roots with `TargetEnvironmentFunctions.targetPath` (`@ApiStatus.Experimental`).
- `TargetEnvironmentRequest`, `TargetEnvironment`, `PythonExecution` and `PythonScriptExecution` are `@ApiStatus.Experimental`. `TargetEnvironment.UploadRoot`, `TargetPath.Temporary`, `TargetPortBinding` and `LocalPortBinding` are data classes nested in `TargetEnvironment` without annotations of their own.
- `LocalTargetEnvironment` resolves every target and local port binding to `127.0.0.1:<port>`.
- In 2026.1 the WSL target environment hands uploads and port bindings to the IDE's WSL agent (an internal Eel environment), and its request does not copy volumes unless asked to. This was read from 2026.1's classes on 2026-10-03; the WSL target's sources are not at the tags' paths.
- For a non-local target, `PythonCommandLineState.createProcessHandler` gives PyCharm's own Python runs a handler that maps paths with a `PyTargetPathMapper` built from the target environment and the SDK's path mappings. That handler class, `ProcessHandlerWithPyPositionConverter`, is `internal`.

**PyCharm 2026.3, for a WSL Python added as a local interpreter** (an SDK without a target whose home path is `//wsl.localhost/<distro>/…`; 2026.1 and 2026.2 load such an SDK as invalid):
- `PythonCommandLineState` hands `buildPythonExecution` a plain local request and prepares a `LocalTargetEnvironment`. The process runs inside the distribution only because `GeneralCommandLine` starts an executable on a WSL path through the IDE's WSL agent; the executable is the SDK's home path.
- On that route:
  - An upload root is the local folder itself, and nothing is copied. `getTargetPath` returns a path unchanged.
  - The launcher converts an argument that is a `\\wsl…` path to the Linux path, and leaves a `C:\` path, paths inside an argument such as `--x=<path>`, and environment values as they are.
  - A working directory must lie on the same WSL path: a `C:\` directory throws an `IllegalArgumentException`, and a `\\wsl…` directory becomes the Linux path.
  - The Windows parent environment is dropped. PyCharm still joins `PYTHONPATH` with `;`.
- A `TargetPortBinding` resolves to `127.0.0.1:<port>` on both sides, with no forwarding. A listener on the distribution's loopback is reachable from Windows only through WSL's localhost forwarding in NAT mode, or directly in mirrored mode.
- For Python debugging, `PyDebugRunner` opens a tunnel from the distribution to the IDE's debug server for such an SDK and hands pydevd its address, for any `PythonCommandLineState`, ours included. The tunnel class is `@ApiStatus.Internal`. pydevd gets the script path as the state builds it.
- Breakpoint and frame mapping for such an SDK comes from PyCharm's own debug process handler (`PyEelDebugProcessHandler`, `internal`). `PyDebugProcess` takes a converter only from a handler that implements `PositionConverterProvider`, and otherwise maps nothing.
- Public and unannotated in 2026.1 to 2026.3: `PositionConverterProvider`, `PyRemotePositionConverter(PyDebugProcess, PathMappingSettings)`, `PythonCommandLineState.getPythonExecutionWorkingDir`, `WslPath.parseWindowsUncPath` and `WSLDistribution.getWslPath`. `PyRemotePathMapper` carries an internal opt-in in 2026.3.

**PyCharm's Python debugging, otherwise:**
- `PyDebugRunner`'s client mode registers a `TargetEnvironment.LocalPortBinding` for the IDE's debug server socket on the target request. Once the environment is prepared, it rebinds that socket to the address the target resolved for the binding, and passes pydevd the host and port as the target sees them (`--client <host> --port <port>`). This was read from 2026.1; in 2026.3 the start still goes through `createSessionUsingTargetsApi`, and the server mode is gone.
- `PyDebugProcess` maps paths with the converter of its process handler when that handler implements the public `PositionConverterProvider`, and otherwise with `PyLocalPositionConverter`, which maps nothing.

## Goals / Non-Goals

**Goals:**

- WSL runs on the run-configuration base, through PyCharm's own start of the interpreter, for both forms of a WSL interpreter, instead of a second process launcher.
- One path mapping for the language server, the debugger's path mappings, the Python debugger's path mapping and the plugin's own event locations.
- Local runs keep their command line, connection address, handler and events exactly.

**Non-Goals:**

- Docker, SSH and other targets.
- A robotcode installed in the WSL environment.
- Path mappings that users configure on the interpreter, beyond the automatic WSL mapping.
- Attaching to a debugger started outside the IDE.

## Decisions

### WSL interpreters pass the run gate

`interpreterRefusal` refuses only remote interpreters that are not of the WSL kind. `getState`, `buildPythonExecution` and `checkConfiguration` all use it, so a WSL interpreter of either form is neither refused at the start of a run nor flagged in the editor. It goes through the environment state as every interpreter does: a usable result starts the run, and any other result fails it with its message. Problems of a WSL interpreter, such as a distribution that is not installed, come from that result. The WSL language server change adds the WSL kind and refuses runs for it; that refusal goes away here.

### The path mapping of a run

A run builds its mapper from the usable result of the run's interpreter, which may differ from the module's, and from the UNC form of the run's working directory: the configured one, or else the module's folder. When the mapper has no mapping for the working directory, the run fails before it starts, with the result that the folder cannot be reached from the interpreter's distribution, named for the run configuration as the other results are. Both forms of interpreter, the debugger's path mappings, the Python session's mapping and the event translation use this one mapper. The run also passes the Python path entries of the switches for content and source roots from the unmapped entries, as path arguments like the others, not mapped with the module's mapper that `rootPythonPath` uses, because the run's interpreter may differ from the module's: the run's mapper maps them for a WSL Python added as a local interpreter, the target for an interpreter added "On WSL".

### Paths of an interpreter added "On WSL": the target's own mapping

The script of a WSL run is the tool in the distribution's copy of the bundled folder (`<copy>/tool/robotcode`), whose path the usable result of the run's interpreter keeps. It is already a path inside the distribution, so `buildPythonExecution` passes it as it is, for both forms of interpreter. A local run keeps the bundled robotcode's local path.

Every argument that is an absolute local path, the paths of a "Files and folders" target and any other option that takes a path, is passed as a target value resolved with `getTargetPath`, so the path inside the distribution reaches robotcode; a relative path stays relative to the working directory. The working directory comes from the base class. `getTargetPath` resolves only paths below the request's upload roots, which PyCharm registers for the project and the module's content roots, so the run registers an upload root for a path argument or a working directory outside them; the WSL target maps an upload root to the distribution's path without copying. Arguments that are not paths, such as test names, stay as they are.

Alternatives:
- `PythonModuleExecution` of `robotcode.cli`: needs robotcode installed in the distribution, in a version that may differ from the plugin's.
- The bundled folder as an upload root, read through the distribution's mount of the Windows drives: the language server took about 145 s to start that way.
- Computing `/mnt/c/…` for the path arguments with the plugin's own mapper: bypasses the target's own mapping, and would be wrong for a target that copies uploads.

### Paths of a WSL Python added as a local interpreter: the run's mapper

On this route the request is local, so `getTargetPath` and upload roots change nothing. The argument list, which stays a pure function of a path resolver, therefore gets the run's mapper for this form:
- the script is the tool in the distribution's copy, as for the other form;
- the target's paths become the paths of the same files inside the distribution.

`getPythonExecutionWorkingDir` gives the working directory as the UNC form of its path inside the distribution, for example `\\wsl.localhost\Ubuntu\mnt\c\work\p` for `C:\work\p`, because the launcher accepts only a working directory on the same WSL path and turns that into the Linux path. A folder inside the distribution keeps its own UNC path.

Alternatives:
- The `\\wsl…` form for every argument, which the launcher converts itself: it leaves paths inside options alone, and the bundled tool lies on a Windows drive.
- The bundled tool below the distribution's mount folder: slow to start, see above.

### The debugger port

The run's port, the OS-assigned one that `freeDebugPort()` picks, becomes the target side of a `TargetPortBinding` that `buildPythonExecution` registers on the request. `createProcessHandler` reads the binding's resolved local endpoint from the `TargetEnvironment` and keeps host and port for the handshake, and `connectDebugger` connects to that host instead of `127.0.0.1`. Inside the distribution the debugger keeps listening on `127.0.0.1`.
- For the local target, the endpoint is `127.0.0.1:<port>`, the address runs use today.
- For an interpreter added "On WSL", PyCharm's forwarding reaches the debugger, in NAT and in mirrored networking mode.
  - That forwarding accepts the IDE's connection at once and ends it again while the debugger does not listen yet, often with an abort instead of a close. So a connection that ends before the debugger answers `initialize` is made again, within the run's connection timeout, and the input of a WSL run's connection takes an abort as its end, so that the protocol client does not report it as an error.
- For a WSL Python added as a local interpreter, the local environment also gives `127.0.0.1:<port>`, and the connection reaches the debugger through WSL's localhost forwarding, as the language server's default connection does. When such a run does not connect, its console message names WSL's localhost forwarding.

Alternatives:
- `--bind 0.0.0.0` and a connection to the distribution's IP address: the port is then open beyond the loopback, it works only in NAT mode, and Windows may ask for a firewall rule.
- The debugger connects to the IDE: a connect-back mode that the debugger does not have.
- A tunnel through the IDE's WSL agent for the second form (`EelTunnelsApi`, `@ApiStatus.Experimental`): independent of WSL networking, but one more experimental API, used nowhere else in the plugin.

### Path mappings for the debugger

For a WSL run, `attach` carries `pathMappings` built from the run's mapper: one pair per root, `localRoot` in the IDE's Windows form (for example `\\wsl.localhost\Ubuntu\` or `C:\`) and `remoteRoot` the distribution's path (`/`, `/mnt/c/`).
- The pairs are ordered by descending length of `remoteRoot`, because the debugger takes the first pair that contains a path, and `/` contains every path.
- The debugger then compares executing sources with the breakpoints' IDE paths, and maps frames and output sources to IDE paths.
- Local runs send no mappings, as today.
- `attach` precedes `configurationDone` in the handshake, so the mappings are in place before the first keyword runs.
- The planned attach configuration (`intellij-robot-remote-attach`) sends `attach` with path mappings as well; whichever of the two changes lands first gives the handshake a path-mappings parameter, and the other passes its own list.

### Robot event paths translated in the protocol client

For a WSL run, the state gives the protocol client the mapper's distribution-to-IDE direction, and the client translates the path fields of every Robot event before it fires the signal: `attributes.source` and the sources of failed keywords, the sources of log messages, and the output, log and report files of `robotExited`.
- The converter, and every later consumer such as failure links, the log tab or opening the report, then see IDE paths, and the location URLs match those of the run markers, which use the mapped discovery sources.
- Ids, also those of `robotEnqueued`, are not translated: the results tree compares them only with ids of the same run.

Navigation from the results tree goes through `RobotSMTestLocator`, which parses the location URL back into a path and a line and looks the path up with `LocalFileSystem`. So far it has only seen drive and POSIX paths. A UNC path such as `//wsl.localhost/Ubuntu/…` must keep its leading double slash through `newLocalFileUrl` and the parsing. The parsing becomes a pure function with tests for UNC, drive and POSIX paths, and is fixed if it loses the double slash.

Alternatives:
- Translating in each consumer: every consumer has to remember it.
- Letting the debugger translate its events with `pathMappings`: it changes the event fields for every client, and VS Code matches event ids against discovery ids built from debuggee paths.

### One process handler for local and WSL runs

`createProcessHandler` keeps returning the plugin's handler, also for the process of a WSL run of either form, so Stop goes through the debugger's `terminate` there as well and the output files are written. Its fallback destroys the process. That the WSL agent then ends the process inside the distribution is an assumption that task 3.3 checks.

Alternative: PyCharm's own handler for target processes. Stop would then send no `terminate`, and a paused run would not end gracefully.

### Python debugging of WSL runs

With "Attach Python", a WSL run goes through `RobotCodePythonDebugRunner` as a local run does. Two things differ:
- **The connection back to the IDE:** pydevd in the distribution connects to the IDE's debug server socket the way PyCharm debugs its own Python runs on WSL. For an interpreter added "On WSL" that is the local port binding that `PyDebugRunner` registers on the target request; for a WSL Python added as a local interpreter, it is the tunnel that `PyDebugRunner` opens. The plugin adds nothing for either. The Robot Framework connection keeps the port of the decision above, in the other direction.
- **Paths:** for a WSL run, `RobotCodePythonSessionHandler` implements `PositionConverterProvider` and returns a `PyRemotePositionConverter` with `PathMappingSettings` built from the run's mapper: one pair per root, the local root in the IDE's Windows form and the remote root the distribution's path, the longest remote root first, as for the robot debugger's `pathMappings`.
  - Python breakpoints set on the IDE's files then reach pydevd with the distribution's paths, and Python frames open the IDE's files, for a module inside the distribution and for one on a Windows drive.
  - For a local run the handler provides no converter, so `PyDebugProcess` keeps its local one.

Alternative: PyCharm's own handlers for target and WSL processes, which bring a converter. They are `internal`, and the run keeps the plugin's handler for the graceful Stop (see "One process handler for local and WSL runs").

## Risks / Trade-offs

- [Experimental API: `TargetEnvironmentRequest` for port bindings, `TargetEnvironment` for the resolved binding, `TargetEnvironmentFunctions.targetPath` behind `getTargetPath`, `PythonScriptExecution`] → Confined to `buildPythonExecution` and `createProcessHandler`, as on the run-configuration base; `verifyPlugin` reports changes on 261 and the newer configured versions.
- [The target port is chosen before the environment exists, without knowing whether it is free inside the distribution] → A taken port makes the debugger fail to listen, and the run ends with the "did not connect" message; ephemeral ports collide rarely.
- [Port forwarding and uploads run through the IDE's internal WSL agent] → Only public target API is used; the Windows check covers NAT and mirrored mode.
- [The second form's debugger connection depends on WSL's localhost forwarding] → The same as the language server's default connection; the "did not connect" message names it, and task 3.3 checks `localhostForwarding=false`.
- [On the second form's route, PyCharm builds `PYTHONPATH` for Windows, joined with `;`] → robotcode receives its own paths as arguments; task 3.3 checks a run and an "Attach Python" run with this form, and a follow-up handles `PYTHONPATH` if it breaks them.
- [The second form's launcher may change how it converts arguments and working directories] → The plugin passes Linux paths and a UNC working directory itself, so it relies only on the executable's WSL path; task 3.3 covers a module inside WSL and one on `C:`.
- [A fallback kill in `wsl.exe` mode, or through the agent, may leave the robot process inside the distribution] → It runs only after a graceful stop failed; the Windows check looks for leftover processes after Stop and after Kill.
- [The plugin's handler extends `KillableColoredProcessHandler`, and a process of the IDE's WSL agent has no process id on the Windows side] → Task 3.3 checks Stop and Kill of a WSL run of either form; a path of the handler that asks the process for its id gets the same fallback as the language server's provider.
- [Translating the path fields of events misses a field that a later consumer reads] → All path fields are translated in one place, with a unit test per field.
- [pydevd's connection from the distribution to the IDE, Windows' firewall and WSL's mirrored networking mode are PyCharm's behavior] → The Windows check covers "Attach Python" with both forms in NAT and mirrored mode, and notes any firewall prompt.
- [The Python session maps only the WSL roots of the run's mapper] → Path mappings that users configure on the interpreter stay out of scope, as for the robot debugger.
- [The modified block of "Runs with remote interpreters" drifts from the main spec] → Copy it again if the main spec changes before this change is archived.

## Migration Plan

None. Stored configurations keep their values; a configuration with a WSL interpreter starts to run instead of failing.
