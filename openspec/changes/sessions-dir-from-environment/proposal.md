# Proposal: sessions-dir-from-environment

## Why

The `robotcode session` commands keep the files of all sessions, and on Linux and macOS their Unix sockets, in one folder per user that platformdirs picks: `$XDG_RUNTIME_DIR/robotcode/sessions` on Linux, `~/Library/Caches/TemporaryItems/robotcode/sessions` on macOS, `%LOCALAPPDATA%\Temp\robotcode\sessions` on Windows. Nothing can move it. Users who can't or don't want to use that folder, for example where the system folders are locked down or where development happens on another Windows drive, have no way out.

The tests share that folder with everything else of the user. Two tests compare all of its entries before and after a start and fail when another process opens or ends a session meanwhile; a matrix run failed that way while another session ran its own tests. Only the `stop --all` tests get a folder of their own, and only on Linux, through `$XDG_RUNTIME_DIR`.

## What Changes

- New environment variable `ROBOTCODE_SESSIONS_DIR`: when it is set and not empty, every `robotcode session` command uses that folder as the folder of the sessions, in the same way as `ROBOTCODE_CACHE_DIR` moves the cache. Only processes with the same value see the sessions in it.
- A missing folder is created, open only to the user. An existing folder keeps its permissions; the session files in it stay readable only by the user, and a session's channel still takes only requests with the key from its file.
- On Linux and macOS a session's Unix socket lies in that folder, so the path of the folder has to leave room for the socket's name; a path that is too long gives the existing error "Can't open the channel of the session at …" with exit code 252. Windows uses named pipes, which don't depend on the folder.
- The guide on sessions names the variable in "Where a session keeps its files".
- The tests run with a folder of sessions of their own on every platform, through the variable; the `stop --all` tests no longer need their Linux-only setup and their patched session list.
- Not part of this change: VS Code and PyCharm setting the variable (see the open question in design.md).

## Capabilities

### New Capabilities

<!-- none -->

### Modified Capabilities

- `cli-sessions`: a new requirement for the folder of the sessions set by `ROBOTCODE_SESSIONS_DIR`.

## Impact

- `packages/repl/src/robotcode/repl/_session.py`: `sessions_dir()` and `create_sessions_dir()`.
- `docs/src/content/docs/guides/cli/sessions.md`: the section "Where a session keeps its files".
- Tests: `tests/robotcode/conftest.py` (a folder of sessions for the test run), `tests/robotcode/repl/test_sessions.py` (new tests for the variable; the tests that move the folder themselves use the variable or unset it).
- No change to the VS Code extension or the PyCharm plugin.
