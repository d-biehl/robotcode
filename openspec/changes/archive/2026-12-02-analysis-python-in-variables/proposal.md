# Proposal: analysis-python-in-variables

## Why

During the analysis, RobotCode resolves Robot Framework variables: in the names and arguments of imports, for the hover over a variable, for the Documentation code action, and for the variables that a library or variable file gets while it is loaded. Each time, it builds all variables visible at that place and resolves every one of them. Inline Python (`${{ expression }}`) and the extended variable syntax (`${var.attr}`, `${var.method()}`) run Python code when they are resolved, so the analysis runs that code for every such variable in every file, also for variables that nothing uses, and partly in the language server process itself, where an exception, an exit or an endless loop can end or block the server. Measured on 2026-11-18 while looking into #632: an unused `${UNUSED}    ${{ … }}` and an unused `${UNUSED2}    ${EMPTY.join(…)}` in `*** Variables ***` run on every `robotcode analyze code`, in the process that loads libraries, and with a variable in an import path also in the analyzing process.

## What Changes

- The analysis evaluates inline Python and the extended variable syntax only where the capability `python-evaluation` is allowed, and by default nowhere. Plain variables, numbers, `${EMPTY}` and the other built-in variables, environment variables and the values of variable files resolve as before.
- New setting, a table like Cargo's `[lints]`: `[tool.robotcode-analyze.capabilities]` with `python-evaluation = "allow"` or `"deny"`, `"deny"` by default; in VS Code the object `robotcode.analysis.capabilities`, in IntelliJ a choice per capability on the Analysis page. An editor entry overrides the `robot.toml` entry of the same name, as editor values do for `load-library-timeout`.
- New comments `# robotcode: allow[python-evaluation]` and `# robotcode: deny[python-evaluation]` allow or deny it in place, over the setting, with the scope rules of the other `# robotcode:` comments. They count for the Python on their line, as for diagnostics, also in a statement over several lines: the line of an import's name or argument, of a part of a variable's value, or of the use of the extended syntax. A name in them that is no capability gets a hint.
- An import whose name or arguments need Python where it isn't allowed is reported with the new warning `VariableNeedsPythonEvaluation`, which names `allow[python-evaluation]` and the setting, instead of "Variable … not found" or an unexplained failure to load a library.
- The hover over a variable whose value needs such an evaluation shows no value.
- Running tests, the REPL, the debugger and `robotcode doc`, whose target and arguments come from the command line, keep evaluating as Robot Framework does.

## Capabilities

### New Capabilities

- `analysis-variable-evaluation`: what the analysis evaluates when it resolves variables, the capability `python-evaluation` in the settings and in `# robotcode:` comments, and how a name or argument that needs it is reported.

### Modified Capabilities

- `intellij-settings`: the Analysis page gets a choice for the capability Python evaluation, next to the load library timeout.

## Impact

- `packages/robot/src/robotcode/robot/diagnostics/library_doc.py`: resolution of variables for names, arguments and the loading of libraries and variable files, in the analyzing process and in the processes that load libraries.
- `packages/robot/src/robotcode/robot/diagnostics/diagnostics_modifier.py`: parsing `allow` and `deny` with the scope rules of the other comments.
- `packages/robot/src/robotcode/robot/diagnostics/`: the variable definitions and the namespace that collects them (and its cache), `imports_manager.py`, the import resolution, `document_cache_helper.py`, `workspace_config.py`, `errors.py`: passing the permission on, the new diagnostics.
- `packages/analyze/src/robotcode/analyze/config.py`: the `robot.toml` table.
- `packages/language_server/.../parts/hover.py` and `code_action_documentation.py`: the resolution they use; `packages/repl/src/robotcode/repl/doc_cli.py`: keeps evaluating.
- `package.json` (VS Code setting), `intellij-client/` (Analysis page, settings tree).
- Docs: `docs/src/content/docs/reference/diagnostics-modifiers.md` (the `# robotcode:` comments), generated `reference/config.md` and `reference/vscode-settings.md`.
- Tests under `tests/robotcode/` and `intellij-client/src/test/`.
- Not affected: `robotcode robot`, the REPL and the debugger, which run Robot Framework itself, and `robotcode doc`, which resolves only what the command line gives it. Libraries and variable files still run when they are loaded for the analysis; that is how their keywords and variables are found. The performance of resolving variables in import paths (#632) is a change of its own.
