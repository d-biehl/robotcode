# Tasks

## 1. Each documentation server on a port of its own

- [ ] 1.1 In `http_server.py`, let `_run_server` create `DualStackServer` for the ports from `start_port` to `end_port` and then for port 0, keep the first that starts, and set `_port` from its address before it sets `_documentation_server_started` (design D1, D2). Set `allow_reuse_address` of `DualStackServer` to `False` on Windows (D3). When no server starts, log the error and leave `_port` at `None` (D4). Verify with `hatch run lint:all` and through the tests of 1.2.
- [ ] 1.2 Add `tests/robotcode/language_server/robotframework/test_documentation_server_port.py` with one test for each scenario of the spec `documentation-server` (design D5). Verify:
  - the module passes on Robot Framework 7.5, alone and with `hatch run test.rf75:test`, which runs it in parallel;
  - with `http_server.py` as it was before 1.1, "Language servers that start at the same time" fails in at least one of ten runs on Linux (note the count in this task), and with 1.1 it passes ten runs out of ten;
  - with 1.1, pytest reports no `PytestUnhandledThreadExceptionWarning` from the thread `http_server` for the module.

## 2. Integration

- [ ] 2.1 Run `hatch run test:test`. Verify that every Robot Framework environment is green and that the log holds no "Address already in use".
- [ ] 2.2 Run `hatch run lint:all` and verify that ruff and mypy report nothing.
- [ ] 2.3 After the maintainer pushes, verify that the CI's Python tests are green on Linux, Windows and macOS, including the scenario "Start port used by another program" on Windows (design, "Risks / Trade-offs").

## Workflow follow-up

- Archive the change after the maintainer's review. The archive adds the requirement to the main spec `documentation-server`.
