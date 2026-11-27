# Tasks: failed-import-codes

## 1. Test first

- [ ] 1.1 Add `tests/robotcode/language_server/robotframework/parts/test_failed_import_codes.py` following `test_deprecated_keyword_diagnostics.py`. Use a module-scoped language server per analysis path (`legacy`, `model`) and check `namespace.semantic_model` against the path. Write the files of the spec scenarios to the temp directory: `lib/ArgLib.py`, `lib/DepMissingLib.py`, `lib/RaisingLib.py` and `res/notres.py`. For each scenario of the delta spec, open a suite with the import and compare the code, severity and message of its diagnostic at the import, using the expected message from the spec. For "Wrong library arguments", also check the `LibraryLoadedWithoutArguments` information. For the unresolved names, also check the `VariableNotFound`. For "Suppressed", check that no diagnostic is left. Run `hatch run test.rf75:test -- tests/robotcode/language_server/robotframework/parts/test_failed_import_codes.py -p no:cacheprovider` and verify that on both paths the scenarios with a new code fail and those of "Errors inside the imported file keep their code" pass.

## 2. Codes

- [ ] 2.1 Add the six codes to `packages/robot/src/robotcode/robot/diagnostics/errors.py` (design D4). Add `ImportNotFoundError` (a `DataError`) and raise it where the file lookup fails in `_find_library_internal`, `_find_variables_internal` and `find_file` (`library_doc.py`) and in `find_file_ex` (`robot_path.py`), keeping the message (design D1).
- [ ] 2.2 In `get_library_doc` and `get_variables_doc` (`library_doc.py`), set `type_name` to `LibraryNotFound` or `VariablesNotFound` when the failed import ends in a `ModuleNotFoundError` for the import name or a package of it, or is an `ImportNotFoundError` (design D2).
- [ ] 2.3 In `import_resolver.py`, map the codes of failed top-level imports in `_handle_imports` and of errors without an absolute source in `_report_entry_errors` by import kind, keeping RobotCode's own codes (design D3). Verify that the module from 1.1 passes on both paths with the command from 1.1.
- [ ] 2.4 Update the expected codes in `tests/robotcode/analyze/code/test_code_analyzer_cache_imports.py` (`LibraryNotFound`, `ResourceNotFound`, `VariablesNotFound`) and in `tests/robotcode/robot/diagnostics/test_import_resolver_load_diagnostics.py` (`LibraryImportFailed`), and verify that both modules pass with `hatch run test.rf75:test -- <module> -p no:cacheprovider`.

## 3. Guide

- [ ] 3.1 In `docs/src/content/docs/guides/cli/analyzing-code.md`, add the six codes to the list of import diagnostics: "not found" for a missing file or module, "import failed" for other failures of the import, and `ImportContainsErrors` for errors inside the imported file. Check the page in the docs dev server (`npm run docs:dev`).

## 4. Verification

- [ ] 4.1 Run `hatch run test:test` (full Robot Framework matrix) and `hatch run lint:all` and confirm that both pass. Confirm with `git status` that no file under `_regtest_outputs` changed. Run `robotcode analyze code` on a suite with the failing imports of the spec and confirm the codes from the spec in the output.
