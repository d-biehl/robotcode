# Proposal: import-variable-store

## Why

When the name or an argument of an import contains a variable, RobotCode builds a new Robot Framework variable store from all variables visible at that import and resolves every one of them, for each resolution. A project with variables in its import paths, as in #632, analyzes many times slower than the same project with the paths written out: measured on a generated project of 121 files in the manner of #632 (2026-12-06), 449 s against 6.5 s, with 28,371 store builds of 2,437 variables in the median. Robot Framework keeps one store per suite, adds the variables of each import to it, and resolves only what a name uses; a prototype that does the same took 15 s, with identical diagnostics.

## What Changes

- The import resolution of a file keeps one variable store, as Robot Framework does: it starts with the command line, the file's own and the built-in variables, and each `Resource` and `Variables` import adds its variables without replacing those it already has. The names and arguments of imports are resolved against it, and only the variables they use.
- Because of that, a variable whose value fails to resolve at an import stays unknown to the later imports of the file, as in Robot Framework; today RobotCode resolves it again at each import and doesn't report the later ones.
- The caches of the imports manager no longer key on all visible variables, and the variables are no longer collected again for every import.
- A name or argument that uses a variable whose value the analysis doesn't know, a list, a dictionary or an object from a variable file, gets the warning `VariableValueUnknown` instead of "Variable not found".
- No change to which variables an import sees otherwise, to the precedence of variables with the same name, to the hover, the completion or `robotcode doc`, or to running tests.

## Capabilities

### New Capabilities

- `import-name-resolution`: which variables the name and the arguments of an import are resolved with during the analysis, in which order and precedence, what happens to a variable whose value fails, and how long it may take.

### Modified Capabilities

None.

## Impact

- `packages/robot/src/robotcode/robot/diagnostics/import_resolver.py`: the store of a file's import resolution, growing with each import.
- `packages/robot/src/robotcode/robot/diagnostics/library_doc.py`: resolving names and arguments against a given store; the store setup that `resolve_robot_variables()` and the new store share, including the guards of `analysis-python-in-variables`.
- `packages/robot/src/robotcode/robot/diagnostics/imports_manager.py`: the import functions take the store or the resolved name; the keys of `_library_files_cache`, `_resource_files_cache` and `_variables_files_cache`; what the library and variable file entries keep for the loading process.
- `packages/robot/src/robotcode/robot/diagnostics/variable_scope.py`, `namespace.py`: the variables a failed import keeps for the file check of the language server.
- Tests under `tests/robotcode/`.
- `docs/src/content/docs/guides/cli/analyzing-code.md`: the new warning in the list of import diagnostics.
- Overlap: the open change `library-keyword-set-declaration` adds a store builder next to `resolve_args` and describes the arguments variable files receive before `analysis-python-in-variables` (they now get them as written, like libraries); whichever lands second adapts.
- Not affected: the hover, the completion, the Documentation code action, `robotcode doc`, the loading of libraries and variable files in their process, running tests.
