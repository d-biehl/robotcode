# Design: failed-import-codes

## Context

See proposal.md for the problem. Verified facts (RobotCode from main, `robotcode analyze code` on RF 7.5 and 5.0, both give the same codes):

- **Measured codes.**

  | Import | Code today |
  |---|---|
  | `Library    NoSuchLibrary`, `Library    ./lib/notalib.txt` (`ModuleNotFoundError`) | `DataError` |
  | `Library    ./lib/NoFile.py`, `Resource    ./res/missing.resource`, `Variables    ./vars/missing.py` (`… does not exist.`) | `DataError` |
  | `Library    ./lib/ArgLib.py    1` (`expected 0 arguments, got 1`) | `DataError`, plus the information `LibraryLoadedWithoutArguments` |
  | `Library`, `Resource` or `Variables` with `${NOPE}` in the name (`Replacing variables from setting '…' failed: …`) | `DataError`, plus `VariableNotFound` on `${NOPE}` |
  | `Variables    ./vars/vars.txt` (`ModuleNotFoundError`) | `DataError` |
  | `Resource    ./res/notres.py` (`Invalid resource file extension '.py'. …`) | `ImportError` |

  A missing dependency inside a library, an exception or `SyntaxError` at import, a failing `__init__`, an unreachable Remote server and errors in a variable file (it raises, wrong `get_variables` arguments, no dict, broken YAML) give `ImportContainsErrors`. An import without a name gives `ImportRequiresValue`.
- **Where the codes come from.** `ImportResolver` reports a failed import in two places:
  - An exception from `_handle_imports` gets the code `type(e).__qualname__` ([import_resolver.py:349](../../../packages/robot/src/robotcode/robot/diagnostics/import_resolver.py)). This is the path for the import-name steps: resolving variables in the name and finding the file.
  - `_report_entry_errors` reports the errors of a loaded document. Errors with an absolute source become `ImportContainsErrors`, the others get `err.type_name` ([import_resolver.py:787](../../../packages/robot/src/robotcode/robot/diagnostics/import_resolver.py), [import_resolver.py:796](../../../packages/robot/src/robotcode/robot/diagnostics/import_resolver.py)).

  The imports manager already puts RobotCode codes into `type_name` for a load that times out or exits (`LibraryTimeoutError`, `LibraryExitError`, [imports_manager.py:1942](../../../packages/robot/src/robotcode/robot/diagnostics/imports_manager.py)).
- **Import-name steps.** `_find_library_internal`, `_find_variables_internal` and `find_file` in `library_doc.py`, and `find_file_ex` in `robot_path.py` (the paths without variables), each first replace the variables in the name. They raise `DataError("Replacing variables from setting '…' failed: …")` when that fails. Then they look the file up with Robot Framework's `find_file` or RobotCode's `find_file_ex`, both of which raise `DataError("… does not exist.")`. `ImportError` for the extension is Python's built-in exception, raised in `imports_manager.py:405`.
- **Loading.** Libraries and variable files load in a worker process (`ProcessPoolExecutor`). `get_library_doc` first imports the module (`_import_test_library`, Robot Framework's `Importer`), then creates the library with the arguments (`_get_test_library`). `get_variables_doc` finds and imports the file in one `try`.
  - Robot Framework's `Importer` raises `DataError` inside its `except`, so the original exception stays at the end of the `__context__` chain. For `Library    NoSuchLibrary` the chain is `DataError ← DataError ← ModuleNotFoundError(name='NoSuchLibrary')`. For a library that imports a missing module it ends in `ModuleNotFoundError(name='not_installed_dep_xyz')`. For a library that raises at import it ends in `RuntimeError`.
- **Codes.** `errors.Error` holds RobotCode's codes as string constants. No language-server feature, client or quick fix reads `DataError` or `ImportError`. No regression baseline contains a failed import.
- **Tests that change.** `test_code_analyzer_cache_imports.py` expects `DataError` for a library, resource and variable file that is no longer found (lines 103–105, 145). `test_import_resolver_load_diagnostics.py` expects `DataError` for a mocked library error without a source (line 115).
- **Open change `analysis-python-in-variables`** (not committed yet). An import whose name needs inline Python is to be reported as a warning with the code `VariableNeedsPythonEvaluation`, raised as a `DataError` subclass of that name during variable replacement.

## Goals / Non-Goals

**Goals:**
- Six codes, one "not found" and one "import failed" per import kind, decided without reading messages.
- Same codes on both analysis paths and in `analyze code`, as all of them go through `ImportResolver`.

**Non-Goals:**
- Own codes for a missing dependency or wrong arguments. The message says which it is, and errors inside the imported file stay `ImportContainsErrors` (maintainer).
- The default libraries (`Can't import default library …`, [import_resolver.py:262](../../../packages/robot/src/robotcode/robot/diagnostics/import_resolver.py)).
- Imports of imported files, which are reported as `ImportContainsErrors` at the import of the file that contains them.
- A resource file with a `*** Test Cases ***` section, which is reported as `ResourceEmpty` while Robot Framework rejects it. That is a separate bug.
- The `VariableNotFound` that an unresolved variable in an import name gets in addition.

## Decisions

### D1: The lookup marks "not found" with its own exception

Where the import-name steps look up the file (after the variables are replaced), a failure raises `ImportNotFoundError`, a new `DataError` subclass with the same message. This happens in `_find_library_internal`, `_find_variables_internal`, `find_file` and `find_file_ex`. A failed variable replacement stays a plain `DataError`. Callers that catch `DataError` keep working.

Alternative considered: read the message (`does not exist`). It is Robot Framework's text, and that is what the change wants to avoid.

### D2: The loader marks a module that is not found

When `_import_test_library` in `get_library_doc`, or the find-and-import step in `get_variables_doc`, fails, the loader walks the `__context__` chain of the exception to its end. If that is a `ModuleNotFoundError` whose `name` is the import name, or a package that the import name starts with (`import_name.startswith(name + ".")`), the error gets `type_name` `LibraryNotFound` or `VariablesNotFound`. An `ImportNotFoundError` from D1 raised in the worker gets the same `type_name`. This is how the imports manager already sets `LibraryTimeoutError`. A `ModuleNotFoundError` for another module (a missing dependency) leaves the error as it is, so it stays `ImportContainsErrors` through its traceback.

Alternatives considered:
- `module_spec is None` in `get_library_doc`. It is also `None` for libraries imported by path, so it says nothing there.
- Classify in the analyzing process. The exception only exists in the worker; only the `Error` crosses the process boundary.

### D3: The resolver maps by import kind

The kind comes from the import (`LibraryImport`, `ResourceImport`, `VariablesImport`). In `_handle_imports` (top-level imports):
- an `ImportNotFoundError` gets `<Kind>NotFound`;
- an exception whose class name is one of RobotCode's codes keeps it;
- any other exception gets `<Kind>ImportFailed`.

In `_report_entry_errors`, an error without an absolute source keeps its `type_name` when that is one of RobotCode's codes (`LibraryTimeoutError`, `LibraryNotFound` from D2, …). Otherwise it gets `<Kind>ImportFailed`. "One of RobotCode's codes" means one of the string constants of `errors.Error`.

The import with a name that needs inline Python, from `analysis-python-in-variables`, then keeps `VariableNeedsPythonEvaluation` as long as that change adds the code to `errors.Error`. Whichever change lands second checks this.

Alternative considered: name the exception classes after the codes. That would tie class names to codes, and `type(e).__qualname__` would remain the mechanism for every other exception.

### D4: Names

`LibraryNotFound`, `ResourceNotFound`, `VariablesNotFound`, `LibraryImportFailed`, `ResourceImportFailed`, `VariablesImportFailed`. The `Variables…` prefix follows the existing codes for variable files (`VariablesAlreadyImported`, `VariablesTimeoutError`) and Robot Framework's setting. Chosen by the maintainer despite its one-letter distance to `VariableNotFound`. Rejected: `VariableFileNotFound`.

## Risks / Trade-offs

- [Modifiers or filters that name `DataError` no longer match failed imports] → Not breaking by the maintainer's decision. The guide lists the new codes.
- [A `ModuleNotFoundError` whose name happens to equal the import name, raised from inside an existing library] → The module would then really be missing under that name. Accepted.
- [Old codes from the analysis cache] → The disk cache is cleared when the RobotCode version changes (`app_version` in `data_cache.py`), and library documents with errors are not reused from it (`meta.has_errors`).
