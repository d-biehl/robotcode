# Tasks

## 1. Shared cache fixture

- [ ] 1.1 Add `tests/robotcode/analyze/code/conftest.py` with a fixture with `scope="module"` (not `autouse`). It sets `ROBOTCODE_CACHE_DIR` with `pytest.MonkeyPatch.context()` to `tmp_path_factory.mktemp("analysis-cache")` while the module runs. Its docstring says that the module's tests share the analysis cache, so `BuiltIn` and `Easter` are loaded once per module, and that the tests' own files are not cached because they are younger than 2 s. Verify with `hatch run lint:all`, and through its use in group 2.

## 2. The two analyzer modules

- [ ] 2.1 Add `pytestmark = pytest.mark.usefixtures(...)` with the fixture to `test_code_analyzer_import_variables.py` and `test_code_analyzer_python_evaluation.py`. Verify:
  - both modules together pass on Robot Framework 7.5 with 55 passed, as before;
  - each module passes alone, and a single test of each module passes alone;
  - a throw-away pytest plugin outside the repository, which lists the calls of `ImportsManager._run_in_subprocess`, reports `BuiltIn` and `Easter` at most twice each (once per module) for both modules run together, instead of 55 times each;
  - both modules together take clearly less than the 49.5 s measured before on Robot Framework 7.5 (expected: about 18 to 21 s). Note the time in this task.

## 3. Integration

- [ ] 3.1 Run `hatch run test:test`. Verify that every Robot Framework environment is green with the same numbers of passed and skipped tests as before. Note the time of the Robot Framework 7.5 run and of the whole matrix in this task (before: 488 s for Robot Framework 7.5, about 70 minutes for the matrix).
- [ ] 3.2 Run `hatch run lint:all` and verify that ruff and mypy report nothing.
- [ ] 3.3 After the maintainer pushes, verify that the CI's Python tests are green on Linux, Windows and macOS.

## Workflow follow-up

- Archive the change after the maintainer's review. The change has no spec deltas, so no main spec is affected.
