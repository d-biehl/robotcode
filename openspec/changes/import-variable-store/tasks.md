# Tasks: import-variable-store

Starting point: the fix of `analysis-python-in-variables` from 2026-12-06 (the permission set by the guarded store, `DefinedValue` made once per definition and hashed by identity) is committed.

## 1. The growing store (D1)

- [x] 1.1 In `packages/robot/src/robotcode/robot/diagnostics/library_doc.py`, factor the store setup that `resolve_robot_variables()` and the import resolution share (default variables, `${EXECDIR}`, command line variables, the guards of `analysis-python-in-variables`), and add a store for the import resolution that grows: definitions and values are added with `overwrite=False`, a name or an argument is resolved with `${CURDIR}` set to a directory and with a given permission, and nothing is resolved that the name doesn't use. Verify with unit tests in `tests/robotcode/robot/diagnostics/` on every Robot Framework version of the matrix: a name resolves with a variable added before it, not with one added after it; of two added values of a name the first one counts; a delayed value that fails is unknown to later resolutions; the existing tests of `test_python_evaluation.py` stay green.

## 2. The import resolution (D1, D2, D3)

- [x] 2.1 `ImportResolver` keeps one store for a file's imports, made when the first name or argument with a variable is resolved, adds the variables each import brings, resolves the names and arguments of the imports against it, and passes the resolved names to the name lookups of the imports manager; failures keep their messages and codes. Verify the scenarios of "An import sees the variables known at its place", "Variables with the same name" and "A variable whose value fails" with tests through `robotcode analyze code` on projects in `tmp_path`.
- [x] 2.2 In `imports_manager.py`, library and variable file entries take resolved names; the import resolver collects the dict of visible variables only when it makes such an entry and keeps it until the next import adds variables; `FailedImport` keeps the resolved name instead of the dict, and the file check in `robot_workspace.py` looks up that name. Verify with the existing tests of the import resolver, the library loading and the file check (`test_file_check.py`) on the matrix.
- [x] 2.3 Add a test that the analysis of a small project with variables in its import paths makes one store per file, and one without them none, counted by spying on the store setup.

## 3. Verification

- [x] 3.1 `hatch run lint:all` and `hatch run test:test` pass. With the generator of #632 in `playground/issue-632/`, the big project with `${CONFIGURATION_NAME}` in its import paths takes at most twice as long as with the paths written out, and both runs report the same diagnostics as before the change; the same for the small project.

## 4. Review fixes (2026-12-07)

- [x] 4.1 `find_file_ex` normalizes an absolute path, and its cache of the `sys.path` directories follows changes of `sys.path`; verify with unit tests and lookups by `${CURDIR}/..` that give the normalized file.
- [x] 4.2 The import resolver resolves the arguments of a library or variable file only when its file or module is found; verify the scenario "The arguments of an import whose file is missing" through `robotcode analyze code`.
- [x] 4.3 The dict for a loading process comes from the store once it is made, the loading process gets the found name, and `as_robot_variables()` lists the variables in precedence order (D3); verify the scenarios "A library argument uses the variable" and "A name written otherwise in a library argument", and an import of a file whose name contains `${` written escaped.
- [x] 4.4 Values the analysis doesn't know get a placeholder and the warning `VariableValueUnknown` (D5), listed in `docs/src/content/docs/guides/cli/analyzing-code.md`; verify the scenarios of "A variable whose value the analysis doesn't know" for names and library arguments.
- [x] 4.5 The unit tests of the store restore the working directory; the imports manager builds the variables dict of a new entry outside its lock.
- [x] 4.6 `hatch run lint:all` and `hatch run test:test` pass; the times of 3.1 hold with both analyzers.
- [x] 4.7 The arguments of a variable file are replaced as Robot Framework replaces them (D2): a variable that doesn't exist or whose value failed makes the import fail; verify the scenarios "A variable file argument with a variable that doesn't exist" and "A variable file argument uses the variable", and that a variable file whose argument needs Python or a value the analysis doesn't know is still loaded; run the full matrix again.

## Workflow follow-up

- Commit only on request; the OpenSpec files in `docs(openspec)` commits; push on request.
- Archive the change.
- On request, answer #632 with what changed.
