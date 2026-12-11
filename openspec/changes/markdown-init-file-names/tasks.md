# Tasks

## 1. Init file check

- [x] 1.1 Add `is_init_file(path, profile)` to `packages/robot/src/robotcode/robot/document_formats.py` (name equals `__init__.` plus an extension of `_robot_framework_extensions(profile)`, case ignored) and use it in `parse_include_condition`; in `tests/robotcode/robot/test_document_formats.py` expect `other/__init__.robot.md` to be served with `docs/*.md` (the scenario "Init file outside the patterns"); verify with `hatch run test.rf75:test tests/robotcode/robot/test_document_formats.py`
- [x] 1.2 Use `is_init_file` with `robot_profile` for Markdown documents in `DocumentsCacheHelper.__get_document_type` and drop the comment "like Robot Framework"; in `tests/robotcode/robot/diagnostics/test_document_cache_helper.py` expect `__init__.robot.md` to be `DocumentType.INIT` (scenarios "Init file with the extension md", "Init file with the extension robot.md", "Suite file"); verify with `hatch run test.rf75:test tests/robotcode/robot/diagnostics/test_document_cache_helper.py`

## 2. `doc lib`

- [x] 2.1 In `packages/repl/src/robotcode/repl/doc_cli.py`, `_load_file`: decide with `is_init_file(path, profile)`, with the profile `handle_robot_options` returns, and compare the suite name with `TestSuite.name_from_source` given the matched extension (Robot Framework 6.1 and later); in `tests/robotcode/repl/test_doc_cli.py` add `my_suite/__init__.robot.md` (scenario "Initialization file in Markdown": name `My Suite`, type `SUITE`, `Init Kw`, no error) and `my_suite/__init__.md` without `md` in `extensions` (scenario "Extension the configuration does not register"), both with `needs_rf75`; verify with `hatch run test.rf75:test tests/robotcode/repl/test_doc_cli.py`

## 3. Documentation

- [x] 3.1 In `docs/src/content/docs/guides/robot-toml/markdown-suites.md`, section "Limits", say that RobotCode analyses `__init__.robot.md` as the initialization file of its folder, that Robot Framework ignores it until robotframework#5853 is fixed so its settings do not apply when the tests run, and that `__init__.md` with `md` in `extensions` works in both (the line already names the bug); verify the page in the docs dev server (`npm run docs:dev`)

## 4. Checks

- [x] 4.1 Run `hatch run lint:all` and `hatch run test:test` and verify both pass
