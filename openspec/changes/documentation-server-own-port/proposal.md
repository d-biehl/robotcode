# Proposal

## Why

Language servers that start at the same time can get the same port for their documentation server. The language server first asks `find_free_port` for a free port in `robotcode.documentationServer.startPort` to `endPort` (3100 to 3199). That function binds the port, closes it again and returns the number, and only then does the documentation server bind the port a second time. Every language server starts its search at 3100, so two that start together get the same number, and the second one fails with "Address already in use". This happens when an editor restores several windows at once, and in the parallel Python tests, where it showed up as a warning three times in about 16 runs.

The failed language server keeps the port number anyway. The documentation links it hands out from then on point to the documentation server of the other language server, which refuses them with `403 Forbidden`, because they carry the token of the failed one. Its documentation links don't work at all.

A scratch test on 2026-12-09 started 8 documentation servers at the same moment, 20 times. With today's code, 55 of the 160 servers could not start. When each server instead tried the ports itself and kept the first one it could listen on, all 160 started.

## What Changes

- The documentation server takes its port by listening on it. It tries the ports from `startPort` to `endPort` in order and keeps the first one it can listen on. If none is free, it takes a port the system chooses. That is the same order of ports as today.
- The documentation server no longer allows the address to be reused. On Windows that option lets a second server listen on a port that another one already uses, so two servers would share a port without any error.
- The language server hands out the port its documentation server listens on, and no other.
- `find_free_port` stays as it is for its other callers, the debugger and debugpy.

## Capabilities

### New Capabilities

<!-- none -->

### Modified Capabilities

- `documentation-server`: adds the requirement that each documentation server listens on a port of its own and hands out only that port.

## Impact

- `packages/language_server/src/robotcode/language_server/robotframework/parts/http_server.py`: how the server starts and which port it reports.
- A new test module under `tests/robotcode/language_server/robotframework/` that starts several language servers at once and fetches the URLs they hand out.
- No new setting. `startPort` and `endPort` keep their meaning, and their descriptions in `package.json` and in the PyCharm settings still hold.
- No change for a single language server: it still gets port 3100 when that port is free.
