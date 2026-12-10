# Proposal

## Why

The Robot Framework User Guide says that a suite initialization file is named `__init__` followed by one of the supported extensions, so `__init__.robot.md` is the initialization file of its folder. Robot Framework 7.5.1 compares only the last suffix (`Path.stem`), finds `__init__.robot`, and then skips the file because its name starts with `_` ([robotframework#5853](https://github.com/robotframework/robotframework/issues/5853), accepted as a bug). RobotCode copied that comparison and analyses `__init__.robot.md` as a suite file, which matches neither the User Guide nor Robot Framework's behavior, and its spec and code comment call that "like Robot Framework". `robotcode doc lib` compares the stem as well and documents `__init__.robot.md` as a resource file named `__init__.robot`, with an error about its `Suite Setup`.

## What Changes

- RobotCode analyses a served Markdown file whose name is `__init__.` followed by an active extension as the initialization file of its folder: `__init__.robot.md` as well as `__init__.md` and `__init__.markdown`.
- With `parse-include` patterns, `__init__.robot.md` is served without matching a pattern, like the other initialization files.
- The Markdown suites page says that RobotCode follows the User Guide here and that Robot Framework itself ignores `__init__.robot.md` until robotframework#5853 is fixed, so its settings do not apply when the tests run; `__init__.md` with `md` in `extensions` works in both.
- `robotcode doc lib` uses the same rule: it documents `__init__.robot.md`, and `__init__.robot.rst` likewise, as the suite of its folder, like `__init__.robot`. A TARGET such as `__init__.md` whose extension the configuration does not register is no longer documented as an initialization file.
- Discovery and runs are not changed: files whose name starts with `__init__` hold no tests, since Robot Framework either ignores them or reads them as initialization files, which may not contain tests.

## Capabilities

### New Capabilities

None.

### Modified Capabilities

- `markdown-robot-data`: the requirement on Markdown file names makes `__init__.robot.md` an initialization file instead of a suite file.
- `document-formats`: the `parse-include` requirement states the name rule of initialization files and gets a scenario for `__init__.robot.md`.
- `documentation-cli`: the requirement on initialization files as TARGET states the name rule and gets a scenario for `__init__.robot.md`.

## Impact

- `packages/robot/src/robotcode/robot/diagnostics/document_cache_helper.py`: document type of Markdown files.
- `packages/robot/src/robotcode/robot/document_formats.py`: `parse_include_condition`.
- `packages/repl/src/robotcode/repl/doc_cli.py`: initialization files as TARGET.
- Tests in `tests/robotcode/robot/diagnostics/test_document_cache_helper.py`, `tests/robotcode/robot/test_document_formats.py` and `tests/robotcode/repl/test_doc_cli.py`.
- `docs/src/content/docs/guides/robot-toml/markdown-suites.md`, section "Limits".
