# Tasks: sessions-dir-from-environment

## 1. Test first

- [ ] 1.1 In `tests/robotcode/repl/test_sessions.py`, add a test per scenario of the requirement "The folder of the sessions from the environment", each with `ROBOTCODE_SESSIONS_DIR` set by `monkeypatch.setenv` to a fresh short folder (`tempfile.mkdtemp(prefix="rc-")`, removed afterwards): the session's file in that folder and the session in `session list`; `session list` without the variable doesn't list it (in a process of its own whose environment lacks the variable); on Linux a missing folder is created with mode `0700`, and a folder that exists with `0755` keeps it while the session's file has `0600`; an empty value gives the folder from platformdirs. Stop every session a test starts. Run `hatch run test.rf75:test tests/robotcode/repl/test_sessions.py` and verify that the new tests fail, except the one for the empty value.

## 2. The variable

- [ ] 2.1 In `packages/repl/src/robotcode/repl/_session.py`, make `sessions_dir()` return the folder from a non-empty `ROBOTCODE_SESSIONS_DIR` as given (design D1), and make `create_sessions_dir()` create a missing folder with mode `0700` but set `0700` on an existing folder only when it comes from platformdirs (design D2). Verify that the tests from 1.1 pass with the command from 1.1.

## 3. A folder of sessions for the tests

- [ ] 3.1 Add the session-wide autouse fixture of design D3 to `tests/robotcode/conftest.py`, next to `no_cache_dir_from_the_environment`, and change the four tests that move the folder themselves as design D3 lists; remove `test_stop_all_ends_the_sessions_it_finds`. Let `test_start_says_why_where_the_session_cant_open_its_channel` cover the scenario "A path too long for the channel" and run on Linux and macOS. Verify that `tests/robotcode/repl/test_sessions.py` passes on Robot Framework 7.5 and 5.0, and that the listing of the user's folder of sessions (`$XDG_RUNTIME_DIR/robotcode/sessions`) is the same before and after that run.

## 4. Docs

- [ ] 4.1 In "Where a session keeps its files" of `docs/src/content/docs/guides/cli/sessions.md`, name `ROBOTCODE_SESSIONS_DIR`: it moves the folder of the sessions, it takes an absolute path, on Linux and macOS the path has to leave room for the socket, and a `session` command without the same value doesn't find those sessions. Don't present it as a way around a sandbox (requirement "Sandboxes in the guide on sessions"). Check the page in `npm run docs:dev`.

## 5. Verification

- [ ] 5.1 Run `hatch run test:test` (full Robot Framework matrix) and `hatch run lint:all`, and confirm that both pass. Confirm with `git status` that no file under `_regtest_outputs` changed. Start a session with `ROBOTCODE_SESSIONS_DIR` set in a shell, list it there and confirm that `robotcode session list` without the variable doesn't show it; stop it.
