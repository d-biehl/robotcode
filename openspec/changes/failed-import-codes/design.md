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
  - An exception from `_dispatch_import` (called by `_handle_imports` for each import) gets the code `type(e).__qualname__` ([import_resolver.py:349](../../../packages/robot/src/robotcode/robot/diagnostics/import_resolver.py)). This is the path for the import-name steps: resolving variables in the name and finding the file.
  - `_report_entry_errors` reports the errors of a loaded document. Errors with an absolute source become `ImportContainsErrors`, the others get `err.type_name` ([import_resolver.py:787](../../../packages/robot/src/robotcode/robot/diagnostics/import_resolver.py), [import_resolver.py:796](../../../packages/robot/src/robotcode/robot/diagnostics/import_resolver.py)).

  The imports manager already puts RobotCode codes into `type_name` for a load that times out or exits (`LibraryTimeoutError`, `LibraryExitError`, [imports_manager.py:1942](../../../packages/robot/src/robotcode/robot/diagnostics/imports_manager.py)).
- **Import-name steps.** `_find_library_internal`, `_find_variables_internal` and `find_file` in `library_doc.py`, and `find_file_ex` in `robot_path.py` (the paths without variables), each first replace the variables in the name. They raise `DataError("Replacing variables from setting '…' failed: …")` when that fails. Then they look the file up with Robot Framework's `find_file` or RobotCode's `find_file_ex`, both of which raise `DataError("… does not exist.")`. `ImportError` for the extension is Python's built-in exception, raised in `imports_manager.py:405`.
- **Loading.** Libraries and variable files load in a worker process (`ProcessPoolExecutor`). `get_library_doc` first imports the module (`_import_test_library`, Robot Framework's `Importer`), then creates the library with the arguments (`_get_test_library`). `get_variables_doc` finds and imports the file in one `try`.
  - Robot Framework's `Importer` raises `DataError` inside its `except`, so the original exception is the first link after the `DataError`s in the `__context__` chain. For `Library    NoSuchLibrary` the chain is `DataError ← DataError ← ModuleNotFoundError(name='NoSuchLibrary')`. For a library that imports a missing module the first other link is `ModuleNotFoundError(name='not_installed_dep_xyz')`. For a library that raises at import it is `RuntimeError`. Python can chain more behind it. For `flatmod.sub.Thing`, where `flatmod` is a module and not a package, the chain is `… ← ModuleNotFoundError(name='flatmod.sub') ← AttributeError('__path__')`. RF 5.0 and 7.5 give the same chains.
  - For a dotted name such as `mymod.MyLibary`, the `Importer` imports the module before the last dot and takes the rest with `getattr`. A name that the module doesn't contain ends the chain in `AttributeError(name='MyLibary', obj=<module mymod>)`, and the message is `Module 'mymod' does not contain 'MyLibary'.`. The same happens for `mypkg.Missing`, a package without that module. `get_module_spec` finds the module and gives its file as the error's source, so today such an import is reported as `ImportContainsErrors`, pointing at line 1 of `mymod.py`. A module that runs `None.foo` at import ends in `AttributeError(name='foo', obj=None)`. `name` and `obj` of `AttributeError` exist since Python 3.10, the project's minimum.
  - An error while the library is created with the arguments (`_get_test_library`) gets `source or module_spec.origin if module_spec is not None else None` as its default source. That is the module's file for an import by name, and `None` for an import by path, because `module_spec` is `None` there (operator precedence). The default applies when the message has no traceback: wrong arguments, or an `__init__` that raises Robot Framework's `DataError`. So `Library    ArgLib    1` is `ImportContainsErrors` while `Library    ./lib/ArgLib.py    1` is not. An exception with a traceback, such as `ValueError` in `__init__`, gets its source from the traceback in both cases.
- **Variable files of the configuration.** `ImportsManager.get_command_line_variables` reports a variable file from `variable-files` that can't be found with the code `type(e).__name__` (`imports_manager.py:1226`). After D1 that is the class name `ImportNotFoundError`.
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

When `_import_test_library` in `get_library_doc`, or the find-and-import step in `get_variables_doc`, fails, the loader takes the first link of the `__context__` chain that isn't a `DataError`: the exception Robot Framework's `Importer` wrapped. Links already seen end the walk, so a cyclic chain can't hang the worker. If that link is a `ModuleNotFoundError` whose `name` is the import name, or a package that the import name starts with (`import_name.startswith(name + ".")`), the error gets `type_name` `LibraryNotFound` or `VariablesNotFound`. An `ImportNotFoundError` from D1 gets the same `type_name`. That happens for variable files, whose lookup is inside the `try`. A library's file is looked up in the analyzing process first (D3), and in the worker before the `try`. This is how the imports manager already sets `LibraryTimeoutError`. A `ModuleNotFoundError` for another module (a missing dependency) leaves the error as it is, so it stays `ImportContainsErrors` through its traceback.

The same holds when that link is an `AttributeError` raised on a module object for the part of the import name after the last dot, with the module's name the part before it. That covers a class or module that the named module doesn't contain. Such an error also loses its source and line, the file of the module. Without that, the resolver would still report it as `ImportContainsErrors`, although the import's name is what is wrong. An `AttributeError` from the module's own code doesn't match and stays as it is.

Alternatives considered:
- The last link of the chain. It is importlib's `AttributeError('__path__')` for `flatmod.sub.Thing`, not the exception the `Importer` wrapped (found in review).
- `module_spec is None` in `get_library_doc`. It is also `None` for libraries imported by path, so it says nothing there.
- Classify in the analyzing process. The exception only exists in the worker; only the `Error` crosses the process boundary.

### D3: The resolver maps by import kind

The kind comes from the import (`LibraryImport`, `ResourceImport`, `VariablesImport`). In `_dispatch_import` (top-level imports):
- an `ImportNotFoundError` gets `<Kind>NotFound`;
- an exception whose class name is one of RobotCode's codes keeps it;
- any other exception gets `<Kind>ImportFailed`.

In `_report_entry_errors`, an error without an absolute source keeps its `type_name` when that is one of RobotCode's codes (`LibraryTimeoutError`, `LibraryNotFound` from D2, …). Otherwise it gets `<Kind>ImportFailed`. "One of RobotCode's codes" means one of the string constants of `errors.Error`.

The import with a name that needs inline Python, from `analysis-python-in-variables`, then keeps `VariableNeedsPythonEvaluation` as long as that change adds the code to `errors.Error`. Whichever change lands second checks this.

Alternative considered: name the exception classes after the codes. That would tie class names to codes, and `type(e).__qualname__` would remain the mechanism for every other exception.

### D4: Names

`LibraryNotFound`, `ResourceNotFound`, `VariablesNotFound`, `LibraryImportFailed`, `ResourceImportFailed`, `VariablesImportFailed`. The `Variables…` prefix follows the existing codes for variable files (`VariablesAlreadyImported`, `VariablesTimeoutError`) and Robot Framework's setting. Chosen by the maintainer despite its one-letter distance to `VariableNotFound`. Rejected: `VariableFileNotFound`.

### D5: Errors while the library is created have no default source

An error from `_get_test_library` (creating the library with the import's arguments) gets no default source and line. Only a traceback in the message gives it a source:
- An exception with a traceback from `__init__` stays `ImportContainsErrors`.
- Wrong arguments and an `__init__` that raises Robot Framework's `DataError` are reported as `LibraryImportFailed`, for imports by name and by path alike.

Without a traceback the two can't be told apart, and both mean "correct the import or its configuration". Decided by the maintainer.

Rejected: `ImportContainsErrors` for both forms. Wrong arguments for an import by name would then stay there too, against "Other failures of an import".

### D6: A missing variable file of the configuration

`get_command_line_variables` reports an `ImportNotFoundError` with `VariablesNotFound`. Other errors keep the code they have today.

Alternative considered: keep `DataError`. The class name of the subclass from D1 would otherwise appear as a code, and the file is a variable file that is not found like any other.

## Risks / Trade-offs

- [Modifiers or filters that name `DataError` no longer match failed imports] → Not breaking by the maintainer's decision. The guide lists the new codes.
- [A `ModuleNotFoundError` whose name happens to equal the import name, raised from inside an existing library] → The module would then really be missing under that name. Accepted.
- [The error page of the documentation server names `ImportNotFoundError` instead of `DataError` for a file that doesn't exist] → Accepted. The type is accurate, and the page is not a diagnostic.
- [Old codes from the analysis cache] → The disk cache is cleared when the RobotCode version changes (`app_version` in `data_cache.py`). Library documents with errors are not reused from it (`meta.has_errors`), but a variable-file document with errors can be: during development, with the same version, `Variables    flatmod.sub.Thing` kept its old code until the cache was deleted.
