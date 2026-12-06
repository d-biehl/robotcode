# Design: sessions-dir-from-environment

## Context

See proposal.md for the problem. Verified facts:

- **The folder today.** `sessions_dir()` in `packages/repl/src/robotcode/repl/_session.py` returns `platformdirs.user_runtime_dir("robotcode", appauthor=False) / "sessions"`. `create_sessions_dir()` creates it with mode `0700` and also sets `0700` on a folder that exists. Only `session start` writes there; the other `session` commands only read it.
- **What lies in it.** `<id>.json` with the address and the key of the session (written with mode `0600`), on Linux and macOS the Unix socket `<id>.sock` and the FIFO `<id>.pipe` for the output of a run under a wrapper. On Windows the channel is the named pipe `\\.\pipe\robotcode-<id>` and doesn't depend on the folder.
- **Access.** The channel is a `multiprocessing` listener with an `authkey`; a client needs the key from the session's file, which only the user can read. The folder's mode is not what keeps other users out.
- **Path length.** A Unix socket path may have at most 108 characters on Linux and 104 on macOS. A path that is too long makes the session fail to open its channel; `start` then says "Can't open the channel of the session at …" and exits with 252 (requirement "Where sessions can't run", tested on Linux with a long `$XDG_RUNTIME_DIR`).
- **Precedent.** `ROBOTCODE_CACHE_DIR` moves the cache (`get_cache_dir` in `packages/robot/src/robotcode/robot/config/utils.py`): a non-empty value is the folder itself, used as given. The VS Code extension sets it in its terminals to its workspace storage (`vscode-client/extension/index.ts`). `tests/robotcode/conftest.py` removes it for the test run (`no_cache_dir_from_the_environment`).
- **platformdirs overrides.** The folder could be moved without RobotCode's help only on Linux (`$XDG_RUNTIME_DIR`); on Windows `WIN_PD_OVERRIDE_LOCAL_APPDATA` moves the cache too, on macOS only `HOME` moves it, together with everything else.
- **Measured here.** A socket in VS Code's workspace storage of RobotCode would have a path of 126 characters (`~/.config/Code/User/workspaceStorage/<32 hex>/d-biehl.robotcode/sessions/repl-0123abcd.sock`), too long on Linux.
- **Tests.** Only `tests/robotcode/repl/test_sessions.py` starts sessions. `test_start_ends_a_session_that_isnt_ready_in_time` and `test_a_start_that_is_aborted_ends_the_session` compare all entries of the folder before and after; the second failed in a matrix run when three `debug-*` sessions of another process appeared. `test_stop_all_ends_all_sessions_of_the_user` gets a folder of its own through `$XDG_RUNTIME_DIR` (Linux only), `test_stop_all_ends_the_sessions_it_finds` patches `open_sessions` (other platforms). `test_start_says_why_where_the_folder_of_the_sessions_cant_be_written` patches platformdirs, `test_start_says_why_where_the_session_cant_open_its_channel` sets a long `$XDG_RUNTIME_DIR` (Linux only), and `test_no_warning_without_a_runtime_folder_in_the_environment` runs `session list` without `$XDG_RUNTIME_DIR`.

## Goals / Non-Goals

**Goals:**
- One variable moves the folder of the sessions on every platform, as `ROBOTCODE_CACHE_DIR` moves the cache.
- The tests never share the folder with other processes of the user.

**Non-Goals:**
- VS Code or PyCharm setting the variable (Open Questions).
- Keeping the socket somewhere else than the session files.
- A setting in `robot.toml`: the folder has to be the same for every `session` command of the user, also outside a project.

## Decisions

### D1: The value is the folder itself

A non-empty `ROBOTCODE_SESSIONS_DIR` is the folder of the sessions, used as given, without `robotcode/sessions` appended, like `ROBOTCODE_CACHE_DIR`. An empty or missing value keeps the folder from platformdirs. A relative value is taken relative to the current folder of each command, as for the cache; the guide says to give an absolute path.

Alternative considered: append `sessions` to the value. That would differ from `ROBOTCODE_CACHE_DIR` and from the variable's name.

### D2: A folder that exists keeps its permissions

`create_sessions_dir()` creates a missing folder, with parents, with mode `0700`. A folder that exists keeps its mode when it comes from the variable; the folder from platformdirs is still set to `0700`, as today. Another user still gets no access: the session files are `0600`, and the channel needs the key from them.

Alternatives considered:
- Set `0700` on any folder: changes the permissions of a folder the user chose, for example one that other tools use too.
- Refuse a folder that others can open: a check that keeps out nobody the key doesn't keep out already.

### D3: The tests run with a folder of their own

`tests/robotcode/conftest.py` gets a session-wide autouse fixture, next to the one for the cache, that sets `ROBOTCODE_SESSIONS_DIR` to a fresh short folder from `tempfile.mkdtemp(prefix="rc-")` and removes it at the end. The processes the tests start inherit it. On macOS the temporary folder is about 50 characters long, which leaves room for the socket's name.

The tests that move the folder themselves change with it:
- `test_stop_all_ends_all_sessions_of_the_user` sets the variable to a folder of its own and runs on every platform; `test_stop_all_ends_the_sessions_it_finds`, which only existed because the folder couldn't be moved on the other platforms, goes.
- `test_start_says_why_where_the_folder_of_the_sessions_cant_be_written` points the variable below a file instead of patching platformdirs.
- `test_start_says_why_where_the_session_cant_open_its_channel` sets the variable to a long path and runs on Linux and macOS.
- `test_no_warning_without_a_runtime_folder_in_the_environment` removes the variable from the environment of its process, so that it still checks platformdirs' fallback.

Alternative considered: give only the two comparing tests a folder of their own. Every other test would still share the folder with the user's sessions.

## Risks / Trade-offs

- [A folder whose path is too long on Linux or macOS] → `start` says it can't open the channel and exits with 252; the guide says that the path has to be short there.
- [A `session` command without the variable doesn't see sessions started with it, and the other way round] → intended; the guide says so.

## Open Questions

- **Should VS Code and PyCharm set the variable to their workspace storage?** It would keep the files of the sessions next to the IDE's other files and out of the user's runtime folder. Two things stand against it today:
  - On Linux and macOS the socket path there is too long (126 characters measured with VS Code), so the socket would have to live apart from the session files, for example in the runtime folder or a short temporary folder.
  - Sessions started in an IDE terminal would be visible only to processes with the same value; an agent outside those terminals wouldn't find them with `session list`.

  Answering it changes neither this change's behavior nor its tasks; it would be a change of its own.
