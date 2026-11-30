# Tasks: rejected-resource-files

## 1. Test first

- [ ] 1.1 In `tests/robotcode/language_server/robotframework/parts/test_failed_import_codes.py`, add tests for the scenarios of the delta spec, on both analysis paths. Write `res/withtasks.robot`, `res/onlytests.robot` and `res/unknownheader.resource` to the temp directory as the scenarios describe. For the suite scenarios, check the code and message at the import and the `KeywordNotFound` of the call. Mark the scenario for 6.1 and newer with `RF_VERSION >= (6, 1)` and the one for older versions with `RF_VERSION < (6, 1)`. For "The resource file itself", open `unknownheader.resource` and check that its only diagnostic is `InvalidHeader`. Run `hatch run test.rf75:test tests/robotcode/language_server/robotframework/parts/test_failed_import_codes.py` and verify that the three scenarios with `ResourceImportFailed` fail and "The resource file itself" passes.

## 2. Fix

- [ ] 2.1 In `packages/robot/src/robotcode/robot/diagnostics/library_doc.py`, add `import_error: Optional[Error]` to `ResourceDoc` and set it in `get_model_doc` from the first token Robot Framework treats as fatal for a resource file, `INVALID_HEADER` from 6.1 on and `FATAL_ERROR` before (design D1).
- [ ] 2.2 In `_import_resource` (`packages/robot/src/robotcode/robot/diagnostics/import_resolver.py`), raise `DataError(import_error.message)` before creating the entry when the doc has an `import_error` (design D2). Verify that the module from 1.1 passes on both paths with the command from 1.1, and on Robot Framework 6.0 with `hatch run test.rf60:test` and the same path.

## 3. Verification

- [ ] 3.1 Run `hatch run test:test` (full Robot Framework matrix) and `hatch run lint:all` and confirm that both pass. Confirm with `git status` that no file under `_regtest_outputs` changed, or explain each changed baseline. Run `robotcode analyze code` on a suite that imports `withtasks.robot` and `unknownheader.resource` and confirm the diagnostics from the spec.
