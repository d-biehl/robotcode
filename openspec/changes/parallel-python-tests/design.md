# Design

## Context

See proposal.md for the motivation. The setup today:

- **Hatch:** the default environment's script `test` is `pytest {args}`. The `test` and `devel` matrices inherit the default environment's dependencies and scripts. `pyproject.toml` sets the `addopts` of every pytest call (`-q --tb=short ...`).
- **CI:** each test job runs `hatch run test.<rf-env>:test "--junitxml=..."` on `macos-latest`, `ubuntu-latest` or `windows-latest`. For a public repository these have 4 logical CPUs (Linux, Windows) or 3 (`macos-latest`, M1), according to GitHub's documentation. The Free plan runs at most 20 jobs at once, 5 of them on macOS.
- **State that tests share:**
  - `tests/robotcode/language_server/robotframework/parts/conftest.py` deletes `data/.robotcode_cache` when it is imported, for all Python and Robot Framework versions at once.
  - `test_markdown_suite.py` deletes `data_markdown/.robotcode_cache` in its module fixture.
  - The session fixture `protocol` starts the language server of the regression tests.
  - `tests/robotcode/conftest.py` gives the run its own folder of sessions.

  Everything else lives in `tmp_path`.
- **pytest-xdist** (3.8.0):
  - Each worker is a process of its own, with its own session fixtures.
  - Each worker collects the tests itself. The controller distributes tests only after all workers have collected and only when they collected the same tests in the same order.
  - `-n auto` counts the physical cores when psutil is installed. `-n logical` counts the logical CPUs: through `os.process_cpu_count()` from Python 3.13 on or through psutil, and otherwise it falls back to `auto`, which then uses `os.sched_getaffinity` or `os.cpu_count()` and so also counts logical CPUs. psutil is not installed in the test environments.

**Checked locally on 2026-12-09.** Setup:
- Robot Framework 7.5, Python 3.14, 20 logical CPUs, machine otherwise idle;
- pytest-xdist 3.8.0 installed into a scratch folder and loaded through `PYTHONPATH`, the Hatch environment unchanged;
- `PYTHONHASHSEED=0`, see the first finding below.

Every run had 6616 passed, 104 skipped and 4 xfailed, as the run in one process.

| run | time |
|---|---|
| one process | 418 s |
| `-n 4 --dist loadfile` | 132 s |
| `-n 8 --dist loadfile` | 79 s, 82 s |
| `-n 16 --dist loadfile` | 80 s |
| `-n logical --dist loadfile` (20 workers) | 86 s, 87 s; about 6.4 GB more memory in use |
| `-n 16 --dist load` | 100 s |

A CI runner emulated with `taskset` on 2 cores with 2 threads each, 4 logical CPUs:

| run | time |
|---|---|
| `-n 2` (what `auto` gives with psutil) | 233 s |
| `-n 4` (`logical`) | 162 s |
| `-n 6` | 163 s |
| `-n 8` | 175 s |

Further findings:
- Without a fixed hash seed the run stopped at once with "Different tests were collected". `test_loader.py` parametrizes three tests over sets, whose order depends on the hash seed of each process. No other module showed this.
- With enough workers the run cannot get shorter than its longest file: `repl/test_sessions.py` takes about 59 s on its own.
- Collecting all tests takes 2.9 s. One file (`test_hover.py`) took 12.1 s with 20 workers and 10.6 s with `-n 0`.
- `pytest -n logical ... -n 0` runs in one process: the last `-n` wins.

## Goals / Non-Goals

**Goals:**

- `hatch run test:test`, `hatch run test.<rf-env>:test`, `hatch run devel:test` and the CI run the tests on all logical CPUs.
- Every test passes in parallel as it does in one process, on Linux, Windows and macOS.
- A single test or file can still be run and debugged in one process.

**Non-Goals:**

- Running several Robot Framework environments at the same time.
- Changing a test, apart from the order of the three parametrizations.
- Changing the CI workflow.

## Decisions

### D1 xdist in the Hatch script `test`, not in `addopts`

`test = "pytest -n logical --dist loadfile {args}"`. A plain `pytest` call, VS Code's test runner and the scripts `cov`, `no-cov` and `test-reset` stay in one process. Debugging with breakpoints and the debugger keep working there.

Alternatives considered:
- **In `addopts`:** every pytest call would start workers, also a single test from the editor, where the debugger and `-s` don't work in workers. Every such call would need `-n 0`.
- **A script of its own,** such as `test-parallel`: the default command, which the contribution guide and the CI use, would stay slow.

### D2 `-n logical`

It gives 4 workers on the Linux and Windows runners and 3 on `macos-latest`, and one per logical CPU on a developer's machine.

Alternatives considered:
- **`-n auto`:** with psutil installed it counts only the physical cores, 2 on a runner (233 s instead of 162 s). The test environments don't have psutil today, but another package could bring it in.
- **More workers than logical CPUs:** gives nothing (6 workers 163 s, 8 workers 175 s on 4 logical CPUs).
- **A fixed number or a cap with `--maxprocesses`:** 20 workers took 87 s here, 8 workers 80 s. A cap would save some memory on large machines, but would need a number that fits every machine. Left out for now.

### D3 `--dist loadfile`

The tests of a file run on one worker, so a module's language servers, projects and sessions start once. `--dist load` spreads them over the workers and took 100 s instead of 80 s.

### D4 Lists instead of sets in `test_loader.py`

The three parametrizations get the same values as lists. The test IDs come from the values, so they stay the same.

Alternative considered: setting `PYTHONHASHSEED` for the test environments. It would hide the cause and change the hashing of every test.

### D5 The cache is still deleted when the conftest is imported

Under xdist every worker imports the conftest and deletes `data/.robotcode_cache` while collecting. All workers finish collecting before any test runs, so no worker deletes the cache of a running language server. The deletion would only get in the way of several Robot Framework environments running at the same time, which is not part of this change.

### D6 Documentation in CONTRIBUTING.md

"Running Tests" says:
- that the tests run in parallel, with one worker per logical CPU;
- that `-n 0` runs them in one process, for example to use `-s` or a debugger;
- that VS Code's test runner runs pytest without workers.

The commands in AGENTS.md stay the same, so it doesn't change.

## Risks / Trade-offs

- [The documentation server's port] → Once in seven parallel runs, with 20 workers, a language server's documentation server failed with "Address already in use". It was only a warning, and no test failed. `find_free_port` in `core/utils/net.py` binds a port, closes it again and returns it; `http_server.py` binds it again afterwards, so two servers that start at the same moment can get the same port. The same can happen outside the tests when several language servers start at once. It is not fixed in this change. If a test fails because of it, the fix is a separate change that binds the server in one step.
- [Tests that depend on timing fail more often on slower runners] → An example is the known flake of `test_sessions.py` under load. Task 3.3 checks the CI. A failure with the known signature is rerun once, as before.
- [Hidden dependencies between test files] → The order of the files changes with every run. All runs with 4, 8, 16 and 20 workers, and with `--dist load`, were green. A test that fails only in parallel is fixed in that test.
- [`-s`, `print` output and the debugger don't work in workers] → `-n 0`, or VS Code's test runner.
- [One worker per logical CPU needs memory] → About 6.4 GB more with 20 workers here; 4 workers in the CI.

## Migration Plan

None. To go back, the script `test` gets `pytest {args}` again.
