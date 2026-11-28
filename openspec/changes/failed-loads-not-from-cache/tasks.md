# Tasks: failed-loads-not-from-cache

## 1. Test first

- [ ] 1.1 In `tests/robotcode/robot/diagnostics/test_library_loading.py`, add a class `TestFailedLoadIsLoadedAgain` with one test per failure scenario of the delta spec:
  - a variable file whose `get_variables` reads `mode.txt` next to it;
  - a variable file that imports a module from a folder put on `sys.path` with `monkeypatch.syspath_prepend`;
  - a library whose `__init__` reads `config.txt` next to it.

  Write the file with `_write_trusted`, load it once and check that the result has errors. Then create the missing file or module, load it in a next session (`_create_imports_manager` on the same folder) and check that the result has no errors and that `_run_in_subprocess` was called once. The scenario "Load without errors" is covered by the existing `test_argument_sets_are_stored_separately` and `test_variable_file_argument_sets_are_stored_separately`. Run `hatch run test.rf75:test tests/robotcode/robot/diagnostics/test_library_loading.py` and verify that the two variable-file tests fail and the library test passes.

## 2. Fix

- [ ] 2.1 In `_get_variables_libdoc` (`packages/robot/src/robotcode/robot/diagnostics/imports_manager.py`), set `meta.has_errors = bool(result.errors)` before `_save_import_cache` and skip a stored entry whose `meta.has_errors` is set, with the debug message `_get_library_libdoc` uses (design D1). Verify that the module from 1.1 passes with the command from 1.1.

## 3. Verification

- [ ] 3.1 Run `hatch run test:test` (full Robot Framework matrix) and `hatch run lint:all` and confirm that both pass. Run `robotcode analyze code` twice on a suite with `Variables ./mode_vars.py` as in the spec, creating `mode.txt` in between, and confirm that the second run reports no error.
