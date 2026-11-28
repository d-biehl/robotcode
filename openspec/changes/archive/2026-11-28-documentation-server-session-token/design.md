# Design: documentation-server-session-token

## Context

`HttpServerProtocolPart` (`parts/http_server.py`) starts a `ThreadingHTTPServer` on `127.0.0.1` and a free port in `startPort`–`endPort`. In VS Code this happens when the language server is initialized. In PyCharm it happens when something first needs a URL (`startOnDemand`). Its handler, `LibDocRequestHandler`, has two routes:

- **With a `name` parameter:** for `type=md`, `get_library_doc` runs in the language server process and a Markdown page renders the result with `marked` from jsdelivr. Otherwise `get_robot_library_html_doc_str` runs in a spawned process and returns Libdoc's HTML page.
- **Without:** `SimpleHTTPRequestHandler`, which serves files below the process's working directory. That directory is the workspace folder, and directory listings are refused.

Two places build the URLs:

- `build_url` in `code_action_documentation.py`, used by "Open Documentation (deprecated)" and by the Keywords view, builds `http://localhost:<port>/?&name=…`.
- `_convert_uri` (`robot/documentationServer/convertUri`), used for `log.html` and `report.html`, builds `http://localhost:<port>/<path relative to the folder>`.

The VS Code extension takes these URLs as they are. `robotcode.showDocumentation` only fills in `${theme}`, maps the URL through `asExternalUri` (keeping path, query and fragment) and opens it. It opens in the integrated browser, with a tab-reuse filter on `scheme://authority/**`, or otherwise in the Simple Browser, which is an iframe inside a webview.

## Goals / Non-Goals

**Goals:**

- Only a client of the language server that started the documentation server can use it.
- Clients keep working as they are: neither the VS Code extension nor the PyCharm plugin changes.

**Non-Goals:**

- Changing the default of `startOnDemand` or the port range.
- Removing the `name` route of the HTML page together with the deprecated actions. That belongs in its own change, once the Keywords view uses the Documentation Viewer.
- Checking `Host`, `Origin` or `Sec-Fetch-Site` (see D5).
- Removing the token from the handler's request log (see Risks).

## Decisions

### D1: The token is the first path segment

URLs look like `http://localhost:<port>/<token>/?&name=…` and `http://localhost:<port>/<token>/results/log.html`.

- **Why the path:** relative links and resources in `log.html` and `report.html` resolve against the page's path, so they keep the token without any change to Robot Framework's output. The browsers RobotCode opens cannot send extra headers.
- **Rejected, query parameter:** relative links drop the query, so `report.html` and the images of a log would fail.
- **Rejected, cookie set by a first request with the token:** the VS Code server does this. It needs a redirect and cookie handling for a server that only ever gets URLs from its own client, and the first request carries the token in the URL anyway.

### D2: One token for each language server process

`HttpServerProtocolPart.__init__` creates `secrets.token_urlsafe(32)` (256 bits, URL-safe, so no encoding issues in paths). The token stays the same when the server is stopped and started again inside the same process. A new process gets a new token. The handler compares with `secrets.compare_digest`.

- **Rejected, a token for each server start inside the process:** `port` and the URLs already handed out would go stale without any gain, because both belong to the same client.

### D3: Check first, then the existing routes

`do_GET` and `do_HEAD` split `urlsplit(self.path).path`. If the first segment does not match the token, they answer `send_error(403)` before parsing the query, importing a library or touching the file system.

`translate_path` drops the token segment before `SimpleHTTPRequestHandler` maps the rest to a file. `self.path` itself stays unchanged, so the standard redirect from `/<token>/dir` to `/<token>/dir/` keeps the token. The `name` route reads its query from `self.path` as before.

- **Rejected, rewriting `self.path` after the check:** simpler, but the directory redirect would then point to a path without the token.

### D4: The server instance carries the token

`DualStackServer` holds the token. The handler reads it from `self.server`, and `HttpServerProtocolPart` passes it in when it creates the server. A new property, `base_url`, returns `http://localhost:<port>/<token>` and, like `port`, starts the server when needed. `build_url` and `_convert_uri` build on `base_url`, so only one place knows the URL layout.

### D5: No checks on `Host`, `Origin` or `Sec-Fetch-Site`

The token already covers what these checks would add. A web page, a page after DNS rebinding, and another local user do not know the token.

The checks would also break existing paths. In remote setups `asExternalUri` hands the browser a forwarded host. The Simple Browser loads the page as a cross-site iframe of a webview. For the same reason no `X-Frame-Options` is sent.

### D6: Escaping in the error template

`html.escape` is applied to `type`, `message` and `stacktrace` in `HTML_ERROR_TEMPLATE`. With the token, only the client itself can reach the error page. The values still come from library names and exception messages, so they are text, not markup.

### D7: `Referrer-Policy: no-referrer` on every response

An `end_headers` override adds the header, so `send_error` responses and the files from `SimpleHTTPRequestHandler` get it too.

The current default of browsers, `strict-origin-when-cross-origin`, already sends only the origin to other sites. An older default sends the full URL, and the token with it, when `log.html` links to or loads external content, for example from HTML in log messages. The header removes that dependency on the browser.

### D8: Remove the Markdown page

The `md` branch of `do_GET`, `MARKDOWN_TEMPLATE` and `library_doc_to_markdown_content` go, together with their test. A request with `type=md` then gets the HTML page, like any other `type`.

- **Why:**
  - No client opens this page. `build_url` sets no `type`, and the clients add none.
  - It loads `https://cdn.jsdelivr.net/npm/marked/marked.min.js` without a version or SRI hash. Since marked 16.0 dropped `marked.min.js`, jsdelivr resolves that URL to 15.0.12, the last release with the file. A later release that ships the file again would run unchecked in the server's origin. There a script sees its own URL with the token and can call the `name` route.
  - It is the only route that imports a library in the language server process, not in a spawned process.
- **Rejected, pinning `marked@15.0.12` with an SRI hash:** that protects a page nobody opens and keeps code nobody uses.

## Risks / Trade-offs

- **[The token appears in the handler's request log]** → `log_message` logs the request line at info level, and logs end up in bug reports. A leaked token only works on the user's own machine and only while that language server runs. Keep the log as it is.
- **[The token is stored in the history of an external browser]** (`openOutputTarget: externalHttp`) → the history belongs to the same user, and the token expires with the language server.
- **[Another client builds documentation URLs itself]** → none is known. The VS Code extension and the PyCharm plugin only use URLs from the server. Such a client would get `403` and would have to take the URL from `convertUri` or the code action.
- **[Other local users can still connect to the port]** → they get `403` and nothing else. Keeping the port busy is not in scope.

## Migration Plan

None. URLs are built for each session, and old URLs stop working when the language server ends, as they did before when the port changed. To roll back, revert the change.
