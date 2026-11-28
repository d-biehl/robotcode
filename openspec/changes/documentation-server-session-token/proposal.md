# Proposal: documentation-server-session-token

## Why

The language server's documentation server listens on `127.0.0.1`, ports 3100–3199, and answers every request. Its `name` and `args` parameters make it import a library, evaluate `${{…}}` in the name and create the library with the given arguments. It also serves the files below its working directory, which is the workspace. Any program on the machine can send such a request. That includes another user on a shared host, for example with Remote-SSH, and a web page in the user's browser where the browser lets it reach localhost. Such a request runs code as the user and reads workspace files. In VS Code the server starts with the language server.

## What Changes

- **A token for each language server:** the language server creates a random token when it starts. The documentation server answers only requests whose path starts with `/<token>/`. Any other request gets `403 Forbidden`: no library is imported, no expression is evaluated and no file is served. This holds for `GET` and `HEAD`.
- **URLs carry the token:** the token is in the path of every URL the server hands out. That covers "Open Documentation (deprecated)", "Show Documentation (deprecated)" in the Keywords view, and output files opened through `robotcode.run.openOutputTarget`. Relative links inside `log.html` and `report.html` keep working.
- **No Markdown page:** the Markdown documentation page (`type=md`) goes away, and the `type` parameter is ignored. No client opens this page: RobotCode's documentation links open the HTML page. It loads its `marked` script from jsdelivr without a version or integrity check, inside the server's origin, where a script sees the URL with the token. It is also the only route that imports a library in the language server process itself.
- **Escaped error page:** the error page escapes the exception type, message and traceback.
- **No referrer:** every response sends `Referrer-Policy: no-referrer`, so a link or an external resource in a page never passes the URL with the token to another site.
- **Unchanged:**
  - the ports and `robotcode.documentationServer.startOnDemand`
  - the documentation pages the clients open, and the files the server serves
  - where they open: integrated browser, Simple Browser or external browser
  - forwarding with `asExternalUri` in remote setups, since the server does not check the `Host` header
- **Not breaking:** URLs only come from the language server. A URL saved from an earlier session no longer works. A hand-typed URL with `type=md` gets the HTML page.

## Capabilities

### New Capabilities

- `documentation-server`: which requests the language server's documentation HTTP server answers, and how the URLs it hands out are built.

### Modified Capabilities

<!-- none: `vscode-documentation-viewer` ("Libdoc pages open beside the editor") stays as it is; its tab reuse matches scheme and authority, not the path. -->

## Impact

- **Code:**
  - `packages/language_server/src/robotcode/language_server/robotframework/parts/http_server.py`: the token, the check for `GET` and `HEAD`, escaping in the error template, the `Referrer-Policy` header, and the base URL with the token. The Markdown template, `library_doc_to_markdown_content` and the `md` branch are removed.
  - `packages/language_server/src/robotcode/language_server/robotframework/parts/code_action_documentation.py`: `build_url` and `_convert_uri` build their URLs from that base URL.
- **Clients:** no change in the VS Code extension or the PyCharm plugin. VS Code fills in the theme and forwards the URL as it is.
- **Tests:**
  - New: a test module that runs the real server on a free port. It covers requests without or with a wrong token, the documentation page and a file with the token, the escaped error page and the header.
  - `test_code_action_documentation_model.py` stubs `http_server.port` for `build_url` and gets the base URL instead.
  - `test_http_server_markdown.py` is removed. It only tests `library_doc_to_markdown_content`.
  - No regression baseline contains a documentation URL.
- **Docs:** none. The user docs do not describe the server or its URLs.
