# Tasks

## 1. Each documentation server on a port of its own

- [x] 1.1 In `http_server.py`, let `_run_server` create `DualStackServer` for the ports from `start_port` to `end_port` and then for port 0, keep the first that starts, and set `_port` from its address before it sets `_documentation_server_started` (design D1, D2). Set `allow_reuse_address` of `DualStackServer` to `False` on Windows (D3). When no server starts, log the error and leave `_port` at `None` (D4). Verify with `hatch run lint:all` and through the tests of 1.2.
- [x] 1.2 Add `tests/robotcode/language_server/robotframework/test_documentation_server_port.py` with one test for each scenario of the spec `documentation-server` (design D5). Verify:
  - the module passes on Robot Framework 7.5, alone and with `hatch run test.rf75:test`, which runs it in parallel;
  - with `http_server.py` as it was before 1.1, "Language servers that start at the same time" fails in at least one of ten runs on Linux (note the count in this task), and with 1.1 it passes ten runs out of ten;
  - with 1.1, pytest reports no `PytestUnhandledThreadExceptionWarning` from the thread `http_server` for the module.

  Note (2026-12-09):
  - 1.1: The loop is the method `_create_server`. Besides `OSError` it also moves on after `OverflowError`, which a port above 65535 in the settings raises (design D2). Checked: with `end_port` 70000 the server started on 65534.
  - 1.2: The test sets the port range with `monkeypatch` on `HttpServerProtocolPart.config`; `start_language_server` keeps its parameters. A test of this process cannot tell the documentation servers apart by the content of a file, because they all serve from the current folder. It tells them apart by the token instead: `200` instead of `403` (design D5, updated).
  - Module alone, Robot Framework 7.5: 4 passed in 2.2 s.
  - "Language servers that start at the same time" with `http_server.py` from `HEAD`: failed in 6 of 10 runs, with two servers handing out port 43100. With 1.1: passed 10 of 10 runs with `-W error::pytest.PytestUnhandledThreadExceptionWarning`.
  - `hatch run test.rf75:test` (parallel): 6632 passed, 104 skipped, 4 xfailed in 87.9 s, and no "Address already in use" in the log.

## 2. Integration

- [x] 2.1 Run `hatch run test:test`. Verify that every Robot Framework environment is green and that the log holds no "Address already in use".

  Note (2026-12-09): all nine environments are green in 12 min 43 s. The log holds no "Address already in use" and no warnings summary.

  | env | passed | skipped | xfailed | time |
  |---|---|---|---|---|
  | rf50 | 6123 | 611 | 6 | 82.8 s |
  | rf60 | 6200 | 534 | 6 | 83.7 s |
  | rf61 | 6242 | 492 | 6 | 93.7 s |
  | rf70 | 6377 | 359 | 4 | 81.2 s |
  | rf71 | 6380 | 356 | 4 | 83.5 s |
  | rf72 | 6383 | 353 | 4 | 81.2 s |
  | rf73 | 6403 | 333 | 4 | 81.6 s |
  | rf74 | 6397 | 339 | 4 | 83.5 s |
  | rf75 | 6632 | 104 | 4 | 86.2 s |
- [x] 2.2 Run `hatch run lint:all` and verify that ruff and mypy report nothing.

  Note (2026-12-09): run after the last code edit; ruff check, ruff format (1854 files) and mypy (558 source files) report nothing.
- [ ] 2.3 After the maintainer pushes, verify that the CI's Python tests are green on Linux, Windows and macOS, including the scenario "Start port used by another program" on Windows (design, "Risks / Trade-offs").

## Workflow follow-up

- Archive the change after the maintainer's review. The archive adds the requirement to the main spec `documentation-server`.
