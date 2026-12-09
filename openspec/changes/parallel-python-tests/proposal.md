# Proposal

## Why

The Python tests run in one process, on one core. Robot Framework 7.5 takes about 418 s, `hatch run test:test` takes about 70 minutes for its nine versions, and a CI test job takes 12 to 13 minutes. Most of the machine stays idle. In the CI, macOS is the bottleneck: GitHub runs at most five macOS jobs at once, so in the run of 2026-12-08 the macOS jobs waited 1223 minutes in the queue for 326 minutes of running. The workflow took 127 minutes.

Measured on 2026-12-09 with pytest-xdist loaded from a scratch folder, Robot Framework 7.5 takes 79 to 87 s with 8 to 20 workers on this machine, and 162 s with 4 workers on 4 logical CPUs (2 cores with 2 threads each, like a CI runner). Every run passed with the same counts as the run in one process.

## What Changes

- The tests run in parallel with pytest-xdist. The Hatch script `test` calls `pytest -n logical --dist loadfile`:
  - `logical` starts one worker per logical CPU: 4 on the Linux and Windows runners, 3 on `macos-latest`. `auto` would count only the physical cores when psutil is installed, 2 on those runners.
  - `loadfile` keeps the tests of a file on one worker, so the language servers and projects that a module shares start once.
- `pytest -n 0` or `hatch run test.<rf-env>:test -n 0` runs the tests in one process again, for example to debug. A plain `pytest` call and VS Code's test runner stay in one process.
- The three parametrizations over sets in `tests/robotcode/robot/config/test_loader.py` become lists. Today their order depends on the hash seed of the process, so the xdist workers would collect the tests in different orders and the run would stop.
- CONTRIBUTING.md says how the tests run in parallel and how to run them in one process.

Not part of this change:
- running several Robot Framework environments at the same time;
- the race of the documentation server's port that the parallel runs showed once (design.md, "Risks / Trade-offs");
- fewer macOS combinations in the CI, or a higher limit of concurrent jobs.

## Capabilities

### New Capabilities

<!-- none -->

### Modified Capabilities

<!-- none -->

None, so the change sets `skip_specs: true` in `.openspec.yaml`. Only the way the tests run changes. RobotCode's behaviour stays the same. The requirement of `development-container` that `hatch run test:test` runs in the dev container still holds.

## Impact

- `hatch.toml`: `pytest-xdist` in the dependencies of the default environment, which the `test` and `devel` matrices inherit, and the `test` script.
- `tests/robotcode/robot/config/test_loader.py`: three parametrizations; the test IDs stay the same.
- `CONTRIBUTING.md`: "Running Tests".
- CI: no change to the workflow. It calls `hatch run test.<rf-env>:test` and so runs in parallel too. xdist merges the JUnit report of the workers.
- Expected times: about 1.5 minutes per Robot Framework version on this machine, about 13 minutes for `hatch run test:test`, and a third or less of today's CI test job.
