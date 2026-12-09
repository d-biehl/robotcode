# Design

## Context

See proposal.md for the motivation. The code today:

- **Start:** `HttpServerProtocolPart._run_server` in `packages/language_server/src/robotcode/language_server/robotframework/parts/http_server.py` runs in the thread `http_server`.
  1. It sets `self._port = find_free_port(start_port, end_port)`.
  2. Then it creates `DualStackServer(("127.0.0.1", self._port), self._token)`, which binds the port and listens on it. `DualStackServer.__init__` takes the language server's token and sets the request handler itself.
  3. Only after that does it set `_documentation_server_started`.

  The server starts when the language server is initialized, or on the first request when `startOnDemand` is on.
- **`find_free_port`** (`packages/core/src/robotcode/core/utils/net.py`) binds a socket to `start`, closes it and returns the port. On any error it tries the next port up to `end`, then a port the system chooses.
- **`DualStackServer`** derives from `ThreadingHTTPServer`, whose `allow_reuse_address` is `True`: `server_bind` sets `SO_REUSEADDR` before it binds.
  - On Linux two sockets with this option can bind the same port as long as neither listens yet. The second one then fails at `listen`, and that is where the errors of the parallel tests came from: `server_activate` → `listen` → "Address already in use".
  - On Windows the option lets a socket bind a port that another socket already uses, unless that one asked for exclusive use. Two servers would then listen on the same port without an error. This is Windows' documented behaviour and was not tried here.
- **Port in use:** the property `port` returns `_port` and starts the server only while `_port` is `None`. The property `base_url`, `http://localhost:<port>/<token>`, is built from it, and `code_action_documentation.py` builds every documentation URL and the answer to `robot/documentationServer/convertUri` from `base_url`.
- **After a failed start:**
  - `_port` keeps the port of the other server, so the links point there. That server refuses them with `403 Forbidden`, because they carry the token of the failed language server.
  - `_documentation_server_started` is never set.
  - The exception ends the thread, and pytest reports it as `PytestUnhandledThreadExceptionWarning`.

**Checked locally on 2026-12-09** with a scratch script, Linux, ports 43100 to 43199. Eight threads each started a `DualStackServer` at the same moment, 20 times:

| way to start | servers that failed | servers that shared a port |
|---|---|---|
| today: `find_free_port`, then the server | 55 of 160 | 0 |
| create the server for each port in turn and keep the first that starts | 0 of 160 | 0 |

## Goals / Non-Goals

**Goals:**

- Language servers that start at the same time each get a documentation server on a port of their own, on Linux, macOS and Windows.
- A language server hands out only the port its documentation server listens on.
- The order of the ports, and with it the port that a single language server gets, stays as it is.

**Non-Goals:**

- The other callers of `find_free_port`: debugpy and the debugger launcher. They pass the port to another process that binds it later, so they cannot keep the socket.
- New settings, or a change to the meaning of `startPort`, `endPort` and `startOnDemand`.
- Anything else the documentation server does.

## Decisions

### D1 Create the server for each port in turn and keep the first that starts

`_run_server` creates `DualStackServer` for the ports from `start_port` to `end_port` in order, then for port 0. It keeps the first server whose creation succeeds, which means it has both bound and listened. It sets `_port` from the address the server got (`server.server_address[1]`), before it sets `_documentation_server_started`. No moment remains between finding a port and taking it.

Alternatives considered:
- **Keep `find_free_port` and retry after "Address already in use":** the gap between the two binds stays, so a third language server can still lose, and the retry needs the same loop anyway.
- **Always let the system choose (port 0):** this would end the collisions too, but `startPort` and `endPort` would lose their meaning. A single language server would no longer get its usual port 3100.

### D2 Any `OSError` moves on to the next port

As in `find_free_port`, an error at one port moves on to the next one:
- Windows does not report a used port with the number of `errno.EADDRINUSE` but with `WSAEADDRINUSE` (10048).
- A port in a range Windows has reserved, for example for Hyper-V, fails with `WSAEACCES` (10013).
- A port above 65535 in the settings raises `OverflowError`, which is not an `OSError`.

If not even port 0 works, the error is logged and the server does not start.

### D3 No `SO_REUSEADDR` on Windows

`DualStackServer` sets `allow_reuse_address` to `False` on Windows and keeps `True` elsewhere:
- On Windows the option would let a second server take a used port (see Context), and D1 would never see the conflict.
- On Linux and macOS it only lets a restarted language server take its old port again while connections of the old server are still in `TIME_WAIT`. A second listening server is refused there anyway.

Alternatives considered:
- **Off on every system:** a language server restarted within about a minute would then mostly get the next port, because the HTTP server closes its connections itself and leaves them in `TIME_WAIT`. Pages of the documentation viewer that are still open would point to the old port.
- **`SO_EXCLUSIVEADDRUSE` on Windows:** this would also guard the port against other programs that set `SO_REUSEADDR`. It needs more platform code than this change is about.

### D4 No port after a failed start

When no server starts, `_port` stays `None`. The language server then hands out no URL with a port it does not listen on.

### D5 The tests start real language servers

A new module `tests/robotcode/language_server/robotframework/test_documentation_server_port.py` starts language servers in `tmp_path` workspaces at the same time from several threads. It sets their port range with `monkeypatch` on the part's `config` property, so the shared `start_language_server` keeps its parameters. The test asks each language server through `robot/documentationServer/convertUri` for the URL of a file, fetches it, and expects `200`. This checks the URL a client gets, not the inner port field.

The documentation server serves files from the current folder of its process. In the editor that is the language server's own workspace, but the language servers of a test share one process and so one folder, and the content of a file cannot tell them apart. The token can: the URL carries the language server's token, so a URL with the port of another language server's documentation server would get `403 Forbidden` there. The test therefore checks that each URL leads to the language server's own documentation server. A port that another program uses is held by a plain listening socket of the test. The tests use a range outside 3100 to 3199, so that the language servers of other tests that run in parallel don't take its ports.

## Risks / Trade-offs

- [The behaviour of `SO_REUSEADDR` on Windows was not tried here] → The scenario "Start port used by another program" runs in the Windows CI jobs. With the option on, the server would take the port that the test's socket holds and the test would fail. Task 1.2 also checks the test against today's code.
- [Another program takes a port of the test's range while the test runs] → The assertions accept any free port of the range, or a port the system chose, and check the URL instead of a fixed number. Only "A single language server" expects `startPort` itself; the test chooses a port that is free just before.
- [Port 0 at the end of the range] → That is already the last step of `find_free_port` today.
