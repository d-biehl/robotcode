# Tasks: failed-loads-not-from-cache

## 1. Test first

- [x] 1.1 In `tests/robotcode/robot/diagnostics/test_library_loading.py`, add a class `TestFailedLoadIsLoadedAgain` with one test per failure scenario of the delta spec:
  - a variable file whose `get_variables` reads `mode.txt` next to it;
  - a variable file that imports a module from a folder put on `sys.path` with `monkeypatch.syspath_prepend`;
  - a library whose `__init__` reads `config.txt` next to it.

  Write the file with `_write_trusted`, load it once and check that the result has errors. Then create the missing file or module, load it in a next session (`_create_imports_manager` on the same folder) and check that the result has no errors and that `_run_in_subprocess` was called once. The scenario "Load without errors" is covered by the existing `test_argument_sets_are_stored_separately` and `test_variable_file_argument_sets_are_stored_separately`. Run `hatch run test.rf75:test tests/robotcode/robot/diagnostics/test_library_loading.py` and verify that the two variable-file tests fail and the library test passes.
- [x] 1.2 Tighten the tests from 1.1 after the review:
  - after the first load, check that the disk cache holds the failed result with `meta.has_errors` set (`read_entry(CacheSection.VARIABLES, …)` / `CacheSection.LIBRARY`);
  - let all three tests run the next session through one helper;
  - type the helper's result as the document it returns.

  Add a class `TestFailedLoadOfTheSameFile`: load a variable file and a library first with an argument that fails and then with one that works, and check that `get_cached_variables_meta` / `get_cached_library_meta` returns a meta equal to the working one, which is the comparison `validate_namespace_meta` makes (design D2). A test through two `robotcode analyze code` runs (`test_code_analyzer_cache_imports.py`) passed already before 2.2, because the order in which the suites are checked and loaded isn't fixed there, and was dropped. Verify with `hatch run test.rf75:test tests/robotcode/robot/diagnostics/test_library_loading.py` that the two new tests fail before 2.2 and the tightened tests pass.

## 2. Fix

- [x] 2.1 In `_get_variables_libdoc` (`packages/robot/src/robotcode/robot/diagnostics/imports_manager.py`), set `meta.has_errors = bool(result.errors)` before `_save_import_cache` and skip a stored entry whose `meta.has_errors` is set, with the debug message `_get_library_libdoc` uses (design D1). Verify that the module from 1.1 passes with the command from 1.1.
- [x] 2.2 Make `LibraryMetaData.has_errors` a `field(default=False, compare=False)` (design D2), and change the debug messages of `_get_library_libdoc` and `_get_variables_libdoc` to say that the stored entry is not used because its load reported errors (design D1). Verify that the modules from 1.2 pass.

## 3. Verification

- [x] 3.1 Run `hatch run test:test` (full Robot Framework matrix) and `hatch run lint:all` and confirm that both pass. Run `robotcode analyze code` twice on a suite with `Variables ./mode_vars.py` as in the spec, creating `mode.txt` in between, and confirm that the second run reports no error.
