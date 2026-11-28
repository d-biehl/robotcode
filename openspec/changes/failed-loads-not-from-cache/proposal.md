# Proposal: failed-loads-not-from-cache

## Why

When a variable file fails to load, RobotCode stores the failed result in its disk cache and takes it from there in every later session, as long as the variable file itself is unchanged. The error and its consequences, such as `VariableNotFound` for every variable of the file, stay after the cause is fixed: a package the variable file imports is installed, a project module it imports is repaired, or a file that `get_variables` reads is created. A new `robotcode analyze code` run doesn't help, and neither does restarting the editor; only deleting the cache or saving the variable file does. A library in the same situation is loaded again in the next session. Found while working on #693 and reproduced with a variable file and a library that both import a missing module, and that both read a file that doesn't exist yet.

## What Changes

- A variable file whose load reported errors is loaded again in the next session and in the next `robotcode analyze code` run instead of being taken from the disk cache, as a library already is.
- The rule is written down for both: a failed load is not taken from the disk cache. So far no requirement says so, also not for libraries.
- Unchanged:
  - Within one session (a language server run, or one `robotcode analyze code` run) a failed load is kept as before.
  - A variable file or library that loaded without errors still comes from the disk cache.
  - Timed-out and exited loads keep their own rules.

## Capabilities

### New Capabilities

<!-- none -->

### Modified Capabilities

- `library-imports`: a new requirement that a load with errors is not taken from the disk cache in a later session, for libraries and variable files.

## Impact

- `packages/robot/src/robotcode/robot/diagnostics/imports_manager.py`: `_get_variables_libdoc`.
- Tests: `tests/robotcode/robot/diagnostics/test_library_loading.py`.
- Affects the language server and `robotcode analyze code` alike. No docs, settings or client changes.
