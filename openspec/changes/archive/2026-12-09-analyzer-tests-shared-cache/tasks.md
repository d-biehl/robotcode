# Tasks

## 1. Shared cache fixture

- [x] 1.1 Add `tests/robotcode/analyze/code/conftest.py` with a fixture with `scope="module"` (not `autouse`). It sets `ROBOTCODE_CACHE_DIR` with `pytest.MonkeyPatch.context()` to `tmp_path_factory.mktemp("analysis-cache")` while the module runs. Its docstring says that the module's tests share the analysis cache, so `BuiltIn` and `Easter` are loaded once per module, and that the tests' own files are not cached because they are younger than 2 s. Verify with `hatch run lint:all`, and through its use in group 2.

## 2. The two analyzer modules

- [x] 2.1 Add `pytestmark = pytest.mark.usefixtures(...)` with the fixture to `test_code_analyzer_import_variables.py` and `test_code_analyzer_python_evaluation.py`. Verify:
  - both modules together pass on Robot Framework 7.5 with 55 passed, as before;
  - each module passes alone, and a single test of each module passes alone;
  - a throw-away pytest plugin outside the repository, which lists the calls of `ImportsManager._run_in_subprocess`, reports `BuiltIn` and `Easter` at most twice each (once per module) for both modules run together, instead of 55 times each;
  - both modules together take clearly less than the 49.5 s measured before on Robot Framework 7.5 (expected: about 18 to 21 s). Note the time in this task.

  Note (2026-12-09, Robot Framework 7.5):
  - The fixture is `analysis_cache_of_the_module`.
  - Both modules together: 55 passed. `test_code_analyzer_import_variables.py` alone: 38 passed. `test_code_analyzer_python_evaluation.py` alone: 17 passed. A single test of each passed alone.
  - The plugin listed `BuiltIn` and `Easter` twice each.
  - The machine was busy with a virtual machine (load about 5 to 9), so the times were measured in pairs. A throw-away plugin ignored `ROBOTCODE_CACHE_DIR` for the "before" runs. Before: 64.7 s and 57.7 s. After: 20.1 s and 20.5 s.

## 3. Integration

- [x] 3.1 Run `hatch run test:test`. Verify that every Robot Framework environment is green with the same numbers of passed and skipped tests as before. Note the time of the Robot Framework 7.5 run and of the whole matrix in this task (before: 488 s for Robot Framework 7.5, about 70 minutes for the matrix).

  Note (2026-12-09):
  - The matrix run was stopped by the end of the session while it ran Robot Framework 7.5. Up to that point all eight environments were green:

    | env | passed | skipped | xfailed | time |
    |---|---|---|---|---|
    | rf50 | 6107 | 611 | 6 | 476 s |
    | rf60 | 6184 | 534 | 6 | 483 s |
    | rf61 | 6226 | 492 | 6 | 527 s |
    | rf70 | 6361 | 359 | 4 | 446 s |
    | rf71 | 6364 | 356 | 4 | 430 s |
    | rf72 | 6367 | 353 | 4 | 429 s |
    | rf73 | 6387 | 333 | 4 | 419 s |
    | rf74 | 6381 | 339 | 4 | 419 s |

    A virtual machine was running during the first environments, so these times are too high.
  - Robot Framework 7.5 was then run alone, on an idle machine, with a throw-away plugin that only counts processes: 6616 passed, 104 skipped, 4 xfailed, as before the change, in 418 s (488 s before, under load).
  - No numbers of passed and skipped tests from before the change exist for the other environments. Only the setup of the two modules changed, so their counts cannot have changed through this change.
- [x] 3.2 Run `hatch run lint:all` and verify that ruff and mypy report nothing.

  Note (2026-12-09): run after the last code edit; ruff check, ruff format and mypy (557 source files) report nothing.
- [ ] 3.3 After the maintainer pushes, verify that the CI's Python tests are green on Linux, Windows and macOS.

## Workflow follow-up

- Archive the change after the maintainer's review. The change has no spec deltas, so no main spec is affected.
