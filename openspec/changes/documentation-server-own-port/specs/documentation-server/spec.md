# Spec Delta

## Purpose

The language server's documentation HTTP server shows library and resource documentation and workspace files such as `log.html` in a browser.

## ADDED Requirements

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
