# Tasks

## 1. Remove the Markdown page

- [ ] 1.1 Remove the `md` branch of `LibDocRequestHandler.do_GET`, `MARKDOWN_TEMPLATE`, `library_doc_to_markdown_content` and the imports only they use, and delete `tests/robotcode/language_server/robotframework/parts/test_http_server_markdown.py` (design D8). Verify with `hatch run lint:all`.

## 2. Token check in the documentation server

- [ ] 2.1 Create the token in `HttpServerProtocolPart.__init__` with `secrets.token_urlsafe(32)`, let `DualStackServer` carry it, and add the `base_url` property `http://localhost:<port>/<token>` (design D2, D4). Verify with `hatch run lint:all`.
- [ ] 2.2 In `LibDocRequestHandler`, refuse `GET` and `HEAD` with `403` unless the first path segment matches the token (`secrets.compare_digest`), before the query is parsed or a file is touched. Let `translate_path` drop the token segment and leave `self.path` as it is (design D3). Verify with the tests of 2.3.
- [ ] 2.3 Add `tests/robotcode/language_server/robotframework/parts/test_http_server_token.py`. It runs the real `DualStackServer` with `LibDocRequestHandler` on port 0 in a thread, with `monkeypatch.chdir(tmp_path)` and a library file in `tmp_path` that writes a marker file when it is imported. Cover:
  - no token and a wrong token: `403`, no marker
  - a file without the token: `403`, no content
  - `HEAD` without the token: `403`
  - the token with the library: `200`, marker written
  - the token with a file: `200`, content
  - a directory without a trailing slash: the redirect `Location` keeps the token

  Verify with `hatch run test:test -- tests/robotcode/language_server/robotframework/parts/test_http_server_token.py`.

## 3. URLs with the token

- [ ] 3.1 Build the URLs in `build_url` and `_convert_uri` (`code_action_documentation.py`) on `self.parent.http_server.base_url` (design D4). Verify with 3.2.
- [ ] 3.2 In `test_code_action_documentation_model.py`, stub `http_server.base_url` instead of `http_server.port`, assert that `build_url` starts with `<base_url>/?`, and add a test that `_convert_uri` turns `<folder>/results/log.html` into `<base_url>/results/log.html`. Verify with `hatch run test:test -- tests/robotcode/language_server/robotframework/parts/test_code_action_documentation_model.py`.

## 4. Escaping and referrer

- [ ] 4.1 Escape `type`, `message` and `stacktrace` in `HTML_ERROR_TEMPLATE` with `html.escape` (design D6). Add tests to `test_http_server_token.py`:
  - a library named `</title><b>x</b>` that does not exist: the error page shows the name escaped
  - a library file that raises an error whose message contains `<b>x</b>` on import: the error page shows it escaped

  Verify with the test module.
- [ ] 4.2 Add `Referrer-Policy: no-referrer` in an `end_headers` override of `LibDocRequestHandler` (design D7). Add tests that a documentation page, a file and a `403` response carry the header, and verify with the test module.

## 5. Integration checks

- [ ] 5.1 Before/after check with the advisory's two paths, against the real handler on a free port with cross-site headers and a foreign `Host`: `${{…}}` in `name`, and `subprocess.Popen` with `shell=True`, each with `type=md` and without `type`. Before: the marker files are written. After: `403` and no markers without the token, and the HTML documentation page with the token. Record the commands and results in the apply notes.
- [ ] 5.2 Smoke run in the VS Code harness (`playground/robotcode-demo/vscode/`, desktop VS Code). Check that:
  - after a run with `robotcode.run.openOutputAfterRun: log`, `log.html` opens beside the editor and its link to the report opens `report.html`
  - "Open Documentation (deprecated)" on `Library    Collections` shows the page
  - "Show Documentation (deprecated)" in the Keywords view shows the page
  - the same URL opened with `simpleBrowser.api.open` shows the page
  - `curl` against the harness's port without the token gets `403`
- [ ] 5.3 Run `hatch run test:test` and `hatch run lint:all`, and verify both pass.
