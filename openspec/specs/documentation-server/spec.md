# documentation-server Specification

## Purpose

The language server's documentation HTTP server shows library and resource documentation and workspace files such as `log.html` in a browser, and answers only the requests whose URL came from that language server.

## Requirements

### Requirement: Requests carry the session token

The documentation server SHALL answer a `GET` or `HEAD` request only when the first segment of its path is the token of the language server that started it. Every other request SHALL get `403 Forbidden`. For such a request the server SHALL NOT import a library, evaluate an expression or read a file.

#### Scenario: Library request without the token

- **WHEN** a program sends `GET /?name=<library file>` to the documentation server
- **THEN** it gets `403 Forbidden`, and the library file is not imported

#### Scenario: Library request with a wrong token

- **WHEN** a program sends `GET /<other token>/?name=<library file>`
- **THEN** it gets `403 Forbidden`, and the library file is not imported

#### Scenario: File request without the token

- **WHEN** a program sends `GET /results/log.html` and that file exists below the workspace folder
- **THEN** it gets `403 Forbidden` without the content of the file

#### Scenario: HEAD request without the token

- **WHEN** a program sends `HEAD /results/log.html`
- **THEN** it gets `403 Forbidden`

#### Scenario: Library request with the token

- **WHEN** a program sends `GET /<token>/?name=BuiltIn`
- **THEN** it gets the documentation page of `BuiltIn`

#### Scenario: File request with the token

- **WHEN** a program sends `GET /<token>/results/log.html` and that file exists below the workspace folder
- **THEN** it gets the content of the file

### Requirement: Each language server has its own token

Each language server SHALL create a new random token of at least 128 bits when it starts. The token SHALL NOT be derived from the port, the workspace, the user or the time.

#### Scenario: Two language servers

- **WHEN** two language servers run at the same time, for two workspaces
- **THEN** their documentation servers use different tokens

#### Scenario: Restarted language server

- **WHEN** the language server is restarted
- **THEN** URLs from before the restart get `403 Forbidden`, and the new URLs work

### Requirement: Handed-out URLs carry the token

Every URL the language server hands out for its documentation server SHALL start with `http://localhost:<port>/<token>/`. This holds for documentation pages of libraries and resources, and for workspace files such as `log.html` and `report.html`.

#### Scenario: Open Documentation (deprecated)

- **WHEN** the user runs "Open Documentation (deprecated)" on a `Library    Collections` import in VS Code
- **THEN** the documentation of `Collections` opens from a URL that starts with `http://localhost:<port>/<token>/`

#### Scenario: Log of a run

- **WHEN** a run ends with `robotcode.run.openOutputAfterRun` set to `log` and `robotcode.run.openOutputTarget` set to `simpleBrowser`
- **THEN** `log.html` opens from a URL that starts with `http://localhost:<port>/<token>/`

#### Scenario: Link from the log to the report

- **WHEN** the user follows the link to the report inside that `log.html`
- **THEN** `report.html` opens

### Requirement: The error page shows values as text

The error page SHALL show the exception type, message and traceback as text. Markup in these values SHALL NOT be interpreted.

#### Scenario: Markup in the library name

- **WHEN** a request with the token asks for a library named `</title><b>x</b>` that does not exist
- **THEN** the error page shows the name as text, and holds no `b` element from it

#### Scenario: Markup in an error message

- **WHEN** a request with the token fails with an error whose message contains `<b>x</b>`
- **THEN** the error page shows `<b>x</b>` as text

### Requirement: Responses send no referrer

Every response of the documentation server SHALL send the header `Referrer-Policy: no-referrer`. This includes error responses and files.

#### Scenario: Documentation page

- **WHEN** a request with the token gets a documentation page
- **THEN** the response has `Referrer-Policy: no-referrer`

#### Scenario: Refused request

- **WHEN** a request without the token gets `403 Forbidden`
- **THEN** the response has `Referrer-Policy: no-referrer`

### Requirement: Forwarded and embedded pages keep working

The documentation server SHALL answer a request that carries the token whatever its `Host`, `Origin` or `Sec-Fetch-Site` header says. Pages forwarded in remote setups and pages shown in VS Code's Simple Browser SHALL keep working.

#### Scenario: Forwarded host

- **WHEN** a request with the token arrives with the `Host` of a forwarded address, for example the one VS Code hands out in a remote setup
- **THEN** the server answers it like a request to `localhost`

#### Scenario: Simple Browser

- **WHEN** a documentation URL with the token is opened in VS Code's Simple Browser, as in VS Code for the Web
- **THEN** the documentation page is shown

### Requirement: Each documentation server listens on a port of its own

The documentation server SHALL try the ports from `robotcode.documentationServer.startPort` to `robotcode.documentationServer.endPort` in order and SHALL use the first port it can listen on. If it can listen on none of them, it SHALL use a port the system chooses. It SHALL NOT listen on a port that another server already listens on. Every URL the language server hands out for its documentation server SHALL use the port that server listens on.

#### Scenario: Language servers that start at the same time

- **WHEN** four language servers with the same port range start at the same time
- **THEN** each documentation server listens on a port of its own
- **AND** each URL a language server hands out for one of its workspace files returns that file from its own workspace

#### Scenario: Start port used by another program

- **WHEN** another program listens on `startPort`, and the next port of the range is free
- **THEN** the documentation server listens on the next port
- **AND** the URLs the language server hands out use that port

#### Scenario: Every port of the range in use

- **WHEN** other programs listen on every port from `startPort` to `endPort`
- **THEN** the documentation server listens on a port the system chooses
- **AND** the URLs the language server hands out use that port

#### Scenario: A single language server

- **WHEN** one language server starts and `startPort` is free
- **THEN** its documentation server listens on `startPort`
