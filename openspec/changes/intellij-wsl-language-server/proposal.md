# Proposal

## Why

PyCharm on Windows lets a project use a Python interpreter inside WSL, and many Robot Framework projects live in WSL for exactly that reason. RobotCode does not work with such an interpreter: the plugin recognizes it as a remote interpreter and says that it is not supported yet, so the language server, test discovery and runs stay off. Issue #433 collects reports from version 1.0.3 to 2.5.1, and a community fix shows that users patch the plugin themselves to get there. The maintainer decided that remote interpreters are a goal, starting with WSL; this change brings the editor features, the next one brings runs.

## What Changes

- With a WSL interpreter, the RobotCode language server of a module runs inside the interpreter's WSL distribution. Completion, diagnostics, hover, inlay hints, Go to Definition, Find Usages, rename and quick fixes work in the module's Robot files, both for a module inside the distribution (opened as `\\wsl.localhost\<distro>\...` or `\\wsl$\<distro>\...`) and for a module on a Windows drive that uses a WSL interpreter. This holds for an interpreter added with "On WSL…" and, from PyCharm 2026.3 on, for a WSL Python chosen as a local interpreter (`\\wsl.localhost\<distro>\…\python3`). In a project whose modules use local and WSL interpreters, the server of each module runs where its interpreter is.
- Test discovery of such a module runs inside WSL as well, so run markers appear in the gutter. Every other robotcode process the plugin starts for the module, such as its profile list, runs there too.
- The environment check runs the interpreter inside WSL and reports the same results as for a local interpreter, for example a Python older than 3.10 or a missing Robot Framework. Three new messages name what is wrong with the WSL setup itself: the interpreter's distribution is not installed, RobotCode's bundled files cannot be copied into WSL, or the module's folder cannot be reached from the interpreter's distribution. The last one concerns only that module; other modules with the same interpreter keep working.
- RobotCode copies its bundled robotcode into the distribution, below `~/.cache/robotcode/intellij/<plugin version>`, through the distribution's mount of the Windows drives, and removes the copies of other versions. The copy is made once per plugin version, so after the first start the server starts within seconds. The interpreter needs only Python 3.10 or newer with Robot Framework 5.0 or newer; nothing else has to be installed in WSL.
- By default, the plugin connects to a server in WSL over TCP through WSL's localhost forwarding, which works in WSL's default networking without any setup. A new setting "Mode" on the Language Server page, after VS Code's `robotcode.languageServer.mode`, chooses the connection of every server: "Automatic", the default, which is a socket for local interpreters as today and TCP for WSL interpreters, or "stdio", "socket" or "tcp". stdio needs no network at all, for setups where the forwarding is off. The server's messages appear in the Language Servers tool window, as for a local interpreter.
- In TCP mode, the language server accepts only the plugin's connection and ends when it closes, through an internal option that only the IntelliJ plugin passes. Started with `--tcp` in any other way, for example for VS Code's `robotcode.languageServer.tcpPort`, it behaves as before.
- The language server and discovery accept and report file locations in the form the IDE uses for WSL files, through an internal option that only the IntelliJ plugin passes. VS Code and the command line behave as before.
- In standard-input/output mode, the language server keeps its standard output for protocol messages, so a library that prints while it is loaded cannot break the connection, and it ends when its standard input closes. This applies to every client that starts the server in this mode.
- Run and Debug with a WSL interpreter are not part of this change. They keep the IDE's "Error running" message that Robot Framework runs with remote interpreters are not supported yet.

Behaviour that users notice, for the release notes (not breaking): RobotCode's editor features and run markers work in modules with a WSL interpreter, and the new "Mode" setting chooses how PyCharm connects to the language server. Docker, SSH and other remote interpreters keep the "not supported yet" message.

Not part of this change: running and debugging tests with a WSL interpreter; Docker, SSH and other remote interpreters; installing robotcode into a Python environment in WSL, or using a robotcode installed there; translating absolute paths that users type into settings; VS Code's `pipe` mode in PyCharm.

## Capabilities

### New Capabilities

_None._

### Modified Capabilities

- `intellij-python-environment`: WSL interpreters are recognized and checked inside their distribution, with their own results, and whether a module's folder can be reached from the distribution is a result of the module; every robotcode process of a module with a WSL interpreter runs there; the "not supported yet" result no longer applies to WSL interpreters.
- `intellij-language-server`: the server of a module with a WSL interpreter runs inside the distribution; the "Mode" setting chooses socket, TCP or stdio for every server, with TCP by default for WSL; servers on TCP and on standard input and output end with their connection; file locations reach the server and come back in the form each side uses.
- `intellij-test-discovery`: discovery of a module with a WSL interpreter runs inside the distribution and marks the module's tests in the gutter.
- `intellij-settings`: the Language Server page gets the "Mode" setting, stored for the current user like the extra arguments.

## Impact

- `intellij-client/src/main/kotlin/dev/robotcode/robotcode4ij/`:
  - a new WSL support file: recognizing a WSL interpreter, its distribution and its interpreter path, and the path mapping between the IDE's and the distribution's view of files;
  - `RobotCodeHelpers.kt`: the command builder starts robotcode inside the distribution for a module with a WSL interpreter;
  - `RobotCodeEnvironment.kt`: the WSL kind, its probe, its results and the result of a module whose folder cannot be reached;
  - `lsp/RobotCodeLanguageServer.kt`: the socket, TCP and stdio connections; `lsp/RobotCodeClientFeatures.kt`: no IDE process id in `initialize` for the server of a module with a WSL interpreter;
  - `configuration/RobotCodeLanguageServerConfigurable.kt` and `configuration/RobotCodePersonalConfiguration.kt`: the "Mode" setting;
  - `testing/RobotCodeTestManager.kt`: the discovered sources in the IDE's form;
  - `execution/RobotCodeRunProfileState.kt`: `interpreterRefusal` covers the WSL kind.
- `intellij-client/src/main/resources/messages/RobotCode.properties`: the WSL messages and the texts of the "Mode" setting; `intellij-client/README.md`: one line on WSL interpreters under Requirements; in the PyCharm guide's `guides/pycharm/configuration.mdx`, the sentence on remote interpreters and the Language Server row of the settings table.
- `packages/core/src/robotcode/core/uri.py`: the mapping between client URIs and local paths; `src/robotcode/cli/__init__.py`: the hidden global option that sets it; `packages/jsonrpc2/src/robotcode/jsonrpc2/server.py`: standard output and end of input in stdio mode, and the TCP server for one client; `packages/language_server/src/robotcode/language_server/cli.py`: the hidden option that selects it.
- New tests under `intellij-client/src/test/kotlin/`, `tests/robotcode/core/`, `tests/robotcode/runner/cli/discover/` and `tests/robotcode/jsonrpc/`.
- No change to the VS Code extension or to `robot.toml`.
