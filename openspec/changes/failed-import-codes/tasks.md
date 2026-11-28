# Tasks: failed-import-codes

## 1. Test first

- [x] 1.1 Add `tests/robotcode/language_server/robotframework/parts/test_failed_import_codes.py` following `test_deprecated_keyword_diagnostics.py`. Use a module-scoped language server per analysis path (`legacy`, `model`) and check `namespace.semantic_model` against the path. Write the files of the spec scenarios to the temp directory: `lib/ArgLib.py`, `lib/DepMissingLib.py`, `lib/RaisingLib.py` and `res/notres.py`. For each scenario of the delta spec, open a suite with the import and compare the code, severity and message of its diagnostic at the import, using the expected message from the spec. For "Wrong library arguments", also check the `LibraryLoadedWithoutArguments` information. For the unresolved names, also check the `VariableNotFound`. For "Suppressed", check that no diagnostic is left. Run `hatch run test.rf75:test -- tests/robotcode/language_server/robotframework/parts/test_failed_import_codes.py -p no:cacheprovider` and verify that on both paths the scenarios with a new code fail and those of "Errors inside the imported file keep their code" pass.
- [x] 1.2 Add the scenarios "Class that the module doesn't contain" and "Library that raises AttributeError while it is imported" to the module from 1.1. Write `lib/mymod.py` with the class `MyLibrary` and `lib/AttrErrLib.py` with `None.foo`, and put `lib` on the Python path of the language server. Run the command from 1.1 and verify that on both paths the first scenario fails and the second passes.
- [x] 1.3 Add the scenarios from the review to the module from 1.1, writing `lib/flatmod.py`, `lib/InitDataErrorLib.py` and `lib/InitFailLib.py`:
  - "Name below a module that is not a package"
  - "Variable file imported by a module name that doesn't exist"
  - "Path with a variable"
  - "Wrong arguments for a library imported by name"
  - "`__init__` that raises Robot Framework's DataError"
  - "`__init__` that raises an exception"

  Add a test for "Missing variable file in robot.toml" that builds an `ImportsManager` with `variable_files=["missing_vars.py"]` (as `test_library_loading.py` does), calls `get_command_line_variables()` and checks the code of its diagnostic. Run the command from 1.1 (and for the new test its module) and record which scenarios fail before 2.6.

## 2. Codes

- [x] 2.1 Add the six codes to `packages/robot/src/robotcode/robot/diagnostics/errors.py` (design D4). Add `ImportNotFoundError` (a `DataError`) and raise it where the file lookup fails in `_find_library_internal`, `_find_variables_internal` and `find_file` (`library_doc.py`) and in `find_file_ex` (`robot_path.py`), keeping the message (design D1).
- [x] 2.2 In `get_library_doc` and `get_variables_doc` (`library_doc.py`), set `type_name` to `LibraryNotFound` or `VariablesNotFound` when the failed import ends in a `ModuleNotFoundError` for the import name or a package of it, or is an `ImportNotFoundError` (design D2).
- [x] 2.3 In `import_resolver.py`, map the codes of failed top-level imports in `_dispatch_import` and of errors without an absolute source in `_report_entry_errors` by import kind, keeping RobotCode's own codes (design D3). Verify that the module from 1.1 passes on both paths with the command from 1.1.
- [x] 2.4 Update the expected codes in `tests/robotcode/analyze/code/test_code_analyzer_cache_imports.py` (`LibraryNotFound`, `ResourceNotFound`, `VariablesNotFound`) and in `tests/robotcode/robot/diagnostics/test_import_resolver_load_diagnostics.py` (`LibraryImportFailed`), and verify that both modules pass with `hatch run test.rf75:test -- <module> -p no:cacheprovider`.
- [x] 2.5 Extend `_mark_not_found` in `library_doc.py` with the `AttributeError` case of design D2, and clear the error's source and line when it marks an error as not found. Verify that the module from 1.1 passes on both paths with the command from 1.1.
- [x] 2.6 Apply the review corrections:
  - In `_mark_not_found`, use the first link of the chain that isn't a `DataError`, with a guard against cycles, and say in its docstring that the `ImportNotFoundError` branch is for variable files (design D2).
  - In `get_library_doc`, give the error from `_get_test_library` no default source and line (design D5).
  - In `get_command_line_variables` (`imports_manager.py`), report an `ImportNotFoundError` with `VariablesNotFound` (design D6).

  Verify that the tests from 1.1 to 1.3 pass with the command from 1.1.

## 3. Guide

- [x] 3.1 In `docs/src/content/docs/guides/cli/analyzing-code.md`, add the six codes to the list of import diagnostics: "not found" for a missing file or module (also a class or module that the named module doesn't contain), "import failed" for other failures of the import, and `ImportContainsErrors` for errors inside the imported file. Check the page in the docs dev server (`npm run docs:dev`).

## 4. Verification

- [x] 4.1 Run `hatch run test:test` (full Robot Framework matrix) and `hatch run lint:all` and confirm that both pass. Confirm with `git status` that no file under `_regtest_outputs` changed. Run `robotcode analyze code` on a suite with the failing imports of the spec and confirm the codes from the spec in the output.
