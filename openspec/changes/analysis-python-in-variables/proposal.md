# Proposal: analysis-python-in-variables

## Why

During the analysis, RobotCode resolves Robot Framework variables: in the names and arguments of imports, for the hover over a variable, for the Documentation code action, for `robotcode doc`, and for the variables that a library or variable file gets while it is loaded. Each time, it builds all variables visible at that place and resolves every one of them. Inline Python (`${{ expression }}`) and the extended variable syntax (`${var.attr}`, `${var.method()}`) run Python code when they are resolved, so the analysis runs that code for every such variable in every file, also for variables that nothing uses, and partly in the language server process itself, where an exception, an exit or an endless loop can end or block the server. Measured on 2026-11-18: an unused `${UNUSED}    ${{ … }}` and an unused `${UNUSED2}    ${EMPTY.join(…)}` in `*** Variables ***` run on every `robotcode analyze code`, in the process that loads libraries, and with a variable in an import path also in the analyzing process.

## What Changes

- The analysis no longer evaluates inline Python or the extended variable syntax in variables, unless a new setting allows it. Plain variables, numbers, `${EMPTY}` and the other built-in variables, environment variables and the values of variable files resolve as before.
- New setting `evaluate-python-in-variables` in `[tool.robotcode-analyze]` of `robot.toml`, off by default, with the editor setting `robotcode.analysis.robot.evaluatePythonInVariables` in VS Code and a choice on the Analysis page in IntelliJ. As with `load-library-timeout`, a value set in the editor overrides the one in `robot.toml`.
- An import whose name needs such an evaluation is reported with the new diagnostic `VariableNeedsPythonEvaluation`, a warning that names the setting, instead of the misleading "Variable … not found".
- The hover over a variable whose value needs such an evaluation shows no value.
- Running tests, the REPL and the debugger keep evaluating as Robot Framework does.

## Capabilities

### New Capabilities

- `analysis-variable-evaluation`: what the analysis evaluates when it resolves variables, the setting that allows inline Python and the extended variable syntax, and how a name that needs them is reported.

### Modified Capabilities

- `intellij-settings`: the Analysis page gets the choice for evaluating Python in variables, next to the load library timeout.

## Impact

- `packages/robot/src/robotcode/robot/diagnostics/library_doc.py`: resolution of variables for names, arguments and the loading of libraries and variable files, in the analyzing process and in the processes that load libraries.
- `packages/robot/src/robotcode/robot/diagnostics/imports_manager.py`, `document_cache_helper.py`, `workspace_config.py`, `errors.py`, the import resolution: passing the setting on, the new diagnostic.
- `packages/analyze/src/robotcode/analyze/config.py`: the `robot.toml` setting.
- `packages/language_server/.../parts/hover.py` and `code_action_documentation.py`, `packages/repl/src/robotcode/repl/doc_cli.py`: the resolution they use.
- `package.json` (VS Code setting), `intellij-client/` (Analysis page, settings tree).
- Generated docs: `docs/src/content/docs/reference/config.md` and `reference/vscode-settings.md`.
- Tests under `tests/robotcode/` and `intellij-client/src/test/`.
- Not affected: `robotcode robot`, the REPL and the debugger, which run Robot Framework itself. Libraries and variable files still run when they are loaded for the analysis; that is how their keywords and variables are found.
