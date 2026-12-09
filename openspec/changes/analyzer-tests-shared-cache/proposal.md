# Proposal

## Why

The Python tests take about 8 minutes per Robot Framework version (Robot Framework 7.5: 6616 tests, 488 s), against about 3.6 minutes on 2026-10-23. `hatch run test:test` now runs about 70 minutes, and the CI's Python test jobs went from 10.7 h to 21.4 h of runner time. Most of the growth is new tests. Two of the new test modules of `robotcode analyze code` spend most of their time loading the same two libraries again and again:

- `test_code_analyzer_import_variables.py`: 42 s, 38 tests;
- `test_code_analyzer_python_evaluation.py`: 13.5 s, 17 tests.

Each of their tests writes its project into a new `tmp_path` and analyzes it with the helper `_problems`. The analysis cache lies in that project, so it is empty in every test. RobotCode therefore loads `BuiltIn` and `Easter` in a new subprocess in each test, at about 0.3 s per import: 110 of the 163 imports of the two modules.

## What Changes

- The two modules share one analysis cache folder per module. A module-scoped fixture sets `ROBOTCODE_CACHE_DIR` to a temporary folder while the module runs. `BuiltIn` and `Easter` are then loaded once per module and read from the cache in the module's later tests.
- Each test still writes and analyzes its own project. Its own files are never taken from the cache, because RobotCode does not cache a file younger than 2 s.
- The tests and their assertions stay as they are.

Not part of this change:
- `test_code_analyzer_cache_imports.py` and `test_code_analyzer_cache_cleanup.py`, which test the cache itself;
- the other slow spots of the test run: the REPL session tests with their fixed waits, the parity tests between the two analyzers, and the language-server tests with their own `tmp_path` projects;
- the language server's start on the `data` workspace, which takes about 1 s longer than on 2026-10-23.

## Capabilities

### New Capabilities

<!-- none -->

### Modified Capabilities

<!-- none -->

None, so the change sets `skip_specs: true` in `.openspec.yaml`. Only the setup of tests changes. RobotCode's behaviour, and with it every requirement under `openspec/specs/`, stays the same. The shorter run time is a goal that design.md and tasks.md check, not a requirement of RobotCode.

## Impact

- New `tests/robotcode/analyze/code/conftest.py` with the module-scoped fixture.
- `test_code_analyzer_import_variables.py` and `test_code_analyzer_python_evaluation.py` use it through `pytestmark`.
- Test time of the two modules together, measured on 2026-12-09 with a scratch plugin that gave each module its own cache folder:

  | Robot Framework | today | one cache per module |
  |---|---|---|
  | 5.0 | 54.8 s | 15.9 s |
  | 6.0 | 70.5 s | 16.0 s |
  | 7.2 | 52.2 s | 19.1 s |
  | 7.5 | 49.5 s | 17.9 s |

  That is 33 to 55 s less per Robot Framework version, about 5 minutes over the nine versions of `hatch run test:test`.
- No production code, no new dependency.
