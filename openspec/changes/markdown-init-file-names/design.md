# Design

## Context

See proposal.md for the motivation. Two places decide today whether a Markdown file is an init file, both with `path.stem.lower() == "__init__"`, the comparison Robot Framework 7.5.1 uses in `SuiteStructureBuilder._is_init_file`:

- `DocumentsCacheHelper.__get_document_type` gives a Markdown document the type `INIT` or `GENERAL`. It holds the profile of its project as `robot_profile`.
- `parse_include_condition(profile, root)` serves a Markdown file outside the `parse-include` patterns when it is an init file, as Robot Framework checks for init files before it applies `parse-include`.

`stem` removes only the last suffix, so both see `__init__.robot` in `__init__.robot.md`. For `.robot` files the helper compares the whole name with `__init__.robot`; that is not affected.

`robotcode doc lib` decides on its own in `doc_cli._load_file`: a TARGET whose stem is `__init__` and whose last suffix is not `.resource` or `.rsrc` is an initialization file. It is documented under Robot Framework's suite name, or under the name of its directory when that suite name equals `_suite_name_from_source(path)`, that is, when no `Name` setting gives one. Checked on 2026-12-10 with Robot Framework 7.5.1: `doc lib my_suite/__init__.robot.md` documents a resource file named `__init__.robot` and reports that `Suite Setup` is not allowed in a resource file. Robot Framework's builder names that suite `Init`, while `TestSuite.name_from_source(path)` without an extension gives `Init  .Robot`, so a fixed detection alone would document it as `Init`, not as `My Suite`.

## Goals / Non-Goals

**Goals:**
- One check for both places of the language server, with the rule of the User Guide.
- The same check for `robotcode doc lib`.

**Non-Goals:**
- Discovery, the Test Explorer and runs: files whose name starts with `__init__` hold no tests, since Robot Framework either ignores them or reads them as initialization files, which may not contain tests.
- The extensions of custom parsers (`parsers` in the robot.toml). Robot Framework adds them to its extension list, and a custom parser can read initialization files with `parse_init`, but `_robot_framework_extensions(profile)` leaves them out (the `TODO` in `document_formats.py`): taking them in means importing the parsers. Here this changes no result, since the language server checks only the Markdown files it serves and `doc lib` loads no custom parsers. Once the extension list includes them, `is_init_file` follows.

## Decisions

**A function in `document_formats.py` that every place calls.** `is_init_file(path, profile)` is true when the lower-case name equals `__init__.` plus one of the extensions of `_robot_framework_extensions(profile)`, the extension list the served Markdown extensions come from. The helper calls it with its `robot_profile`, `parse_include_condition` with its `profile`, and `doc lib` with the profile it loads. This is the fix proposed in robotframework#5853 (compare the name with `__init__.` plus the matched extension), applied to RobotCode's own checks.

Alternative: check only that the name starts with `__init__.`. A served file ends with an active extension anyway, so this differs only for names like `__init__.foo.md` with `md` active, which Robot Framework never reads because their names start with `_`. Rejected because the comparison with the extensions is just as short and needs no such argument.

**`doc lib` uses the same check.** `_load_file` decides with `is_init_file(path, profile)`, with the profile that `handle_robot_options` already returns. A TARGET such as `__init__.md` or `__init__.txt` whose extension the configuration does not register is then loaded like any other file, as Robot Framework would not read it as an initialization file either; today `doc lib` documents it as one. Rejected: a rule of its own for `doc lib` (name starts with `__init__.`, last suffix not `.resource` or `.rsrc`), which ignores whether the extension is registered.

**`doc lib` compares the suite name without the whole extension.** From Robot Framework 6.1 on, `_suite_name_from_source` passes the matched extension, the part of the name after `__init__.`, as `extension` to `TestSuite.name_from_source`, so `__init__.robot.md` gives `Init`, as Robot Framework's builder names it. Before 6.1, `format_name` stays: there the builder and the comparison both remove only the last suffix.

**No version condition.** The rule does not depend on the Robot Framework version: Robot Framework parses Markdown only from 7.5.1 on, and the fix of robotframework#5853 changes only its own behavior, not RobotCode's rule.

## Risks / Trade-offs

- [Until robotframework#5853 is fixed, RobotCode analyses `__init__.robot.md` as an init file while Robot Framework skips it when it runs] → The Markdown suites page says so and names `__init__.md` with `md` in `extensions` as the form that works in both.
