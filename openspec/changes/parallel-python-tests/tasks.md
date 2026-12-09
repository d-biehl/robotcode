# Tasks

## 1. Parallel test runs

- [ ] 1.1 Add `pytest-xdist>=3.8` to the dependencies of `[envs.default]` in `hatch.toml`. Verify that `hatch run test.rf75:python -c "import xdist; print(xdist.__version__)"` and `hatch run devel.py3.10-rf50:python -c "import xdist"` succeed, so the matrices inherit it.
- [ ] 1.2 Turn the three parametrizations over sets in `tests/robotcode/robot/config/test_loader.py` into lists with the same values (design D4). Verify:
  - `hatch run test.rf75:pytest tests/robotcode/robot/config/test_loader.py --collect-only -q` lists the same test IDs as before;
  - `hatch run test.rf75:pytest -n 4 --dist loadfile tests/robotcode/robot/config` passes twice in a row without a fixed `PYTHONHASHSEED` and without "Different tests were collected".
- [ ] 1.3 Change the script `test` in `hatch.toml` to `pytest -n logical --dist loadfile {args}` (design D1 to D3). Verify:
  - `hatch run test.rf75:test` passes with 6616 passed, 104 skipped and 4 xfailed (or the counts of the run in one process, if tests were added meanwhile), clearly faster than in one process (expected: about 80 to 90 s on a machine with 20 logical CPUs). Note the time in this task.
  - `hatch run test.rf75:test -n 0 tests/robotcode/language_server/robotframework/parts/test_hover.py` runs without workers (no "created: … workers" line).
  - `hatch run test.rf75:test --junitxml=<scratch>/r.xml` writes one report with all tests.

## 2. Documentation

- [ ] 2.1 Update "Running Tests" in `CONTRIBUTING.md` (design D6):
  - the tests of `hatch run test:test` and `hatch run test.<rf-env>:test` run in parallel, one worker per logical CPU, and the tests of a file stay on one worker;
  - `-n 0` runs them in one process, for example for `-s` or a debugger, with an example such as `hatch run test.rf75:test -n 0 tests/robotcode/...`;
  - VS Code's test runner runs pytest without workers.

  Verify that the documented commands run as written.

## 3. Integration

- [ ] 3.1 Run `hatch run test:test`. Verify that every Robot Framework environment is green with the same numbers of passed and skipped tests as in one process. Note the time of each environment and of the whole matrix in this task (before: about 70 minutes).
- [ ] 3.2 Run `hatch run lint:all` and verify that ruff and mypy report nothing.
- [ ] 3.3 After the maintainer pushes, verify that the CI's Python tests are green on Linux, Windows and macOS. Note the median time of the "Test Python Packages" step per system and the wall time of the workflow (before, run 48078683211: 12 to 13 minutes per job, 127 minutes for the workflow), and whether any test failed only in parallel.

## Workflow follow-up

- Archive the change after the maintainer's review. The change has no spec deltas, so no main spec is affected.
