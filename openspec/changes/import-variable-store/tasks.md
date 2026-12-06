# Tasks: import-variable-store

Starting point: the fix of `analysis-python-in-variables` from 2026-12-06 (the permission set by the guarded store, `DefinedValue` made once per definition and hashed by identity) is committed.

## 1. The growing store (D1)

- [ ] 1.1 In `packages/robot/src/robotcode/robot/diagnostics/library_doc.py`, factor the store setup that `resolve_robot_variables()` and the import resolution share (default variables, `${EXECDIR}`, command line variables, the guards of `analysis-python-in-variables`), and add a store for the import resolution that grows: definitions and values are added with `overwrite=False`, a name or an argument is resolved with `${CURDIR}` set to a directory and with a given permission, and nothing is resolved that the name doesn't use. Verify with unit tests in `tests/robotcode/robot/diagnostics/` on every Robot Framework version of the matrix: a name resolves with a variable added before it, not with one added after it; of two added values of a name the first one counts; a delayed value that fails is unknown to later resolutions; the existing tests of `test_python_evaluation.py` stay green.

## 2. The import resolution (D1, D2, D3)

- [ ] 2.1 `ImportResolver` makes the store when it starts resolving a file's imports, adds the variables each import brings, resolves the names and arguments of the imports against it, and passes the resolved names to the name lookups of the imports manager; failures keep their messages and codes. Verify the scenarios of "An import sees the variables known at its place", "Variables with the same name" and "A variable whose value fails" with tests through `robotcode analyze code` on projects in `tmp_path`.
- [ ] 2.2 In `imports_manager.py`, library and variable file entries take resolved names; the import resolver collects the dict of visible variables only when it makes such an entry and keeps it until the next import adds variables; `FailedImport` keeps the resolved name instead of the dict, and the file check in `robot_workspace.py` looks up that name. Verify with the existing tests of the import resolver, the library loading and the file check (`test_file_check.py`) on the matrix.
- [ ] 2.3 Add a test that the analysis of a small project with variables in its import paths makes one store per file, counted by spying on the store setup.

## 3. Verification

- [ ] 3.1 `hatch run lint:all` and `hatch run test:test` pass. With the generator of #632 in `playground/issue-632/`, the big project with `${CONFIGURATION_NAME}` in its import paths takes at most twice as long as with the paths written out, and both runs report the same diagnostics as before the change; the same for the small project.

## Workflow follow-up

- Commit only on request; the OpenSpec files in `docs(openspec)` commits; push on request.
- Archive the change.
- On request, answer #632 with what changed.
