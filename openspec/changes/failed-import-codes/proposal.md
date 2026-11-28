# Proposal: failed-import-codes

## Why

A failed import is reported with the class name of the exception as its code (#693). Most of them end up as `DataError`: a library that is not installed, a library, resource or variable file that does not exist, wrong library arguments, a variable in the import name that can't be resolved. A wrong number of arguments in a keyword call has the same code. A resource file with an invalid extension gets `ImportError`, the name of a RobotCode exception class. A tool that reads `robotcode analyze code`, a diagnostics modifier or a `--code` filter can't tell a failed import from other errors, or a missing file or module from other import failures, without matching the message text. That text comes from Robot Framework and differs between versions.

## What Changes

- **A file or module that is not found:** the import is reported with `LibraryNotFound`, `ResourceNotFound` or `VariablesNotFound`. This covers:
  - a library or variable file imported by name whose module can't be found (not installed, misspelled);
  - a name like `mymod.MyLibrary` whose module doesn't contain the class or module after the last dot;
  - a library, resource or variable file whose path does not exist.

  A variable file from the configuration (`variable-files` in `robot.toml`) that doesn't exist is reported with `VariablesNotFound` too.
- **Every other failure of the import itself:** the import is reported with `LibraryImportFailed`, `ResourceImportFailed` or `VariablesImportFailed`. Examples are wrong library arguments, whether the library is imported by name or by path, an `__init__` that raises Robot Framework's `DataError` without a traceback, a variable in the import name that can't be resolved, and a resource file with an invalid extension.
- **Unchanged:**
  - The messages, the severity and the range of these diagnostics.
  - `ImportContainsErrors` for errors inside the imported file. That covers a missing dependency of a library, an exception or a syntax error while it is imported, an exception with a traceback from `__init__`, an unreachable Remote server and errors in a variable file.
  - The codes RobotCode already has for imports (`LibraryTimeoutError`, `LibraryExitError`, `ImportRequiresValue`, `CircularImport`, `ResourceEmpty`, …), and the `VariableNotFound` that a variable in the import name gets on its own.
  - Errors of the default libraries.
- **Not breaking:** a modifier or filter that names `DataError` no longer matches these import failures. Decided by the maintainer.

## Capabilities

### New Capabilities

- `import-failure-diagnostics`: the codes of the diagnostics that RobotCode reports for `Library`, `Resource` and `Variables` imports that fail.

### Modified Capabilities

<!-- none -->

## Impact

- **Code:**
  - `packages/robot/src/robotcode/robot/diagnostics/import_resolver.py`: the codes of failed imports.
  - `packages/robot/src/robotcode/robot/diagnostics/library_doc.py`: marks a file or module that is not found, where the import name is resolved and where the library or variable file is loaded.
  - `packages/robot/src/robotcode/robot/utils/robot_path.py`: `find_file_ex`.
  - `packages/robot/src/robotcode/robot/diagnostics/errors.py`: the six codes.
- **Scope:** affects the language server and `robotcode analyze code` alike, on both analysis paths, in VS Code and PyCharm.
- **Docs:** the list of import diagnostics in [analyzing-code.md](../../../docs/src/content/docs/guides/cli/analyzing-code.md).
- **Tests:**
  - New: a language-server test module for the codes on both analysis paths.
  - `test_code_analyzer_cache_imports.py` and `test_import_resolver_load_diagnostics.py` expect `DataError` for failed imports today and get the new codes.
  - No regression baseline contains a failed import.
- **Interaction:** the open change `analysis-python-in-variables` gives an import whose name needs inline Python its own code, `VariableNeedsPythonEvaluation`. This change keeps RobotCode's own codes, so that code stays.
