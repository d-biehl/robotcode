# Tasks

## 1. Parallel test runs

- [x] 1.1 Add `pytest-xdist>=3.8` to the dependencies of `[envs.default]` in `hatch.toml`. Verify that `hatch run test.rf75:python -c "import xdist; print(xdist.__version__)"` and `hatch run devel.py3.10-rf50:python -c "import xdist"` succeed, so the matrices inherit it.
- [x] 1.2 Turn the three parametrizations over sets in `tests/robotcode/robot/config/test_loader.py` into lists with the same values (design D4). Verify:
  - `hatch run test.rf75:pytest tests/robotcode/robot/config/test_loader.py --collect-only -q` lists the same test IDs as before;
  - `hatch run test.rf75:pytest -n 4 --dist loadfile tests/robotcode/robot/config` passes twice in a row without a fixed `PYTHONHASHSEED` and without "Different tests were collected".
- [x] 1.3 Change the script `test` in `hatch.toml` to `pytest -n logical --dist loadfile {args}` (design D1 to D3). Verify:
  - `hatch run test.rf75:test` passes with 6616 passed, 104 skipped and 4 xfailed (or the counts of the run in one process, if tests were added meanwhile), clearly faster than in one process (expected: about 80 to 90 s on a machine with 20 logical CPUs). Note the time in this task.
  - `hatch run test.rf75:test -n 0 tests/robotcode/language_server/robotframework/parts/test_hover.py` runs without workers (no "created: … workers" line).
  - `hatch run test.rf75:test --junitxml=<scratch>/r.xml` writes one report with all tests.

  Note (2026-12-09):
  - 1.1: `test.rf75` and `devel.py3.10-rf50` (Python 3.10.22) both import xdist 3.8.0.
  - 1.2: the collected test IDs of `test_loader.py` are identical before and after (18). `pytest -n 4 --dist loadfile tests/robotcode/robot/config` passed twice without `PYTHONHASHSEED` (90 passed).
  - 1.3, Robot Framework 7.5 with 20 logical CPUs: 6616 passed, 104 skipped, 4 xfailed in 92.1 s. The load was already about 2.9 before the run.
  - The JUnit report has 6724 tests: 108 skipped (the 104 skipped and the 4 xfailed), no failures, no errors.
  - Because of `-q` in the `addopts`, xdist prints "bringing up nodes..." instead of "created: … workers". With `-n 0`, `test_hover.py` ran without that line: 356 passed in 10.6 s.

## 2. Documentation

- [x] 2.1 Update "Running Tests" in `CONTRIBUTING.md` (design D6):
  - the tests of `hatch run test:test` and `hatch run test.<rf-env>:test` run in parallel, one worker per logical CPU, and the tests of a file stay on one worker;
  - `-n 0` runs them in one process, for example for `-s` or a debugger, with an example such as `hatch run test.rf75:test -n 0 tests/robotcode/...`;
  - VS Code's test runner runs pytest without workers.

  Verify that the documented commands run as written.

  Note (2026-12-09): `hatch run test.rf75:test -n 0 tests/robotcode/robot/config/test_loader.py` ran in one process (18 passed), and without `-n 0` with workers. `.vscode/settings.json` passes only `tests` to pytest, so VS Code's test runner runs without workers.

## 3. Integration

- [x] 3.1 Run `hatch run test:test`. Verify that every Robot Framework environment is green with the same numbers of passed and skipped tests as in one process. Note the time of each environment and of the whole matrix in this task (before: about 70 minutes).

  Note (2026-12-09): all nine environments are green, with the same counts as the run in one process of the same day (change `analyzer-tests-shared-cache`, task 3.1). The matrix took 13 min 42 s from start to end, instead of about 70 minutes.

  | env | passed | skipped | xfailed | time |
  |---|---|---|---|---|
  | rf50 | 6107 | 611 | 6 | 88.1 s |
  | rf60 | 6184 | 534 | 6 | 88.7 s |
  | rf61 | 6226 | 492 | 6 | 102.7 s |
  | rf70 | 6361 | 359 | 4 | 87.0 s |
  | rf71 | 6364 | 356 | 4 | 86.9 s |
  | rf72 | 6367 | 353 | 4 | 85.7 s |
  | rf73 | 6387 | 333 | 4 | 80.8 s |
  | rf74 | 6381 | 339 | 4 | 95.1 s |
  | rf75 | 6616 | 104 | 4 | 92.6 s |

  In rf72 and rf74 the run reported one warning each: the documentation server of a language server failed with "Address already in use" (design.md, "Risks / Trade-offs"). No test failed. With the one of the check before the plan, that is three such warnings in about 16 parallel runs.
- [x] 3.2 Run `hatch run lint:all` and verify that ruff and mypy report nothing.

  Note (2026-12-09): run after the last code edit; ruff check, ruff format (1842 files) and mypy (557 source files) report nothing.
- [ ] 3.3 After the maintainer pushes, verify that the CI's Python tests are green on Linux, Windows and macOS. Note the median time of the "Test Python Packages" step per system and the wall time of the workflow (before, run 48078683211: 12 to 13 minutes per job, 127 minutes for the workflow), and whether any test failed only in parallel.

## Workflow follow-up

- Archive the change after the maintainer's review. The change has no spec deltas, so no main spec is affected.
