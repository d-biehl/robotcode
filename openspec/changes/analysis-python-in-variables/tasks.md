# Tasks: analysis-python-in-variables

## 1. Resolving without Python (D1, D4)

- [ ] 1.1 In `packages/robot/src/robotcode/robot/diagnostics/library_doc.py`, add `VariableNeedsPythonEvaluation` (a `DataError`) and the two stand-in finders of D1, and give `resolve_robot_variables()` and the functions that call it (`resolve_variable`, `replace_variables_scalar`, `find_file`, `find_library`, `find_variables` and their internals, `resolve_args`, `get_library_doc`, `get_variables_doc`, the three `complete_*_import`) the flag `evaluate_python`, off by default. `find_file` and its siblings re-raise `VariableNeedsPythonEvaluation` with their message prefix and keep its class. Verify with unit tests in `tests/robotcode/robot/` on every Robot Framework version of the matrix: with the flag off, inline Python and the extended syntax don't run (a marker file in `tmp_path` stays absent), a plain variable, a number, `${EMPTY}` and `%{…}` resolve, a typo in an extended name keeps "not found"; with the flag on, both run as before.
- [ ] 1.2 Add `VARIABLE_NEEDS_PYTHON_EVALUATION = "VariableNeedsPythonEvaluation"` to `Error` in `errors.py`, and let the import resolver report that exception as a warning with its class name as code. Verify with the scenarios of "A name that needs Python is reported" through `robotcode analyze code` on a project in `tmp_path`.

## 2. The setting (D2, D3)

- [ ] 2.1 Add `evaluate-python-in-variables` to `AnalyzeConfig` in `packages/analyze/src/robotcode/analyze/config.py` (description in the style of `load-library-timeout`) and `evaluate_python_in_variables: Optional[bool]` to `AnalysisRobotConfig`; `to_workspace_analysis_config` passes it on, and `document_cache_helper.py` gives `ImportsManager` the editor value when it is set, else the `robot.toml` value, else off. `ImportsManager` passes the flag to every call of 1.1, also into its loading processes. Check the caches of `ImportsManager` and the namespace cache for results that depend on resolved names or arguments, and add the flag to their keys where one does. Verify with tests for the scenarios of "The setting allows the evaluation" and "Python in variables is not evaluated by default", with the setting from `robot.toml` and from the editor configuration.
- [ ] 2.2 The hover (`parts/hover.py`), the Documentation code action (`parts/code_action_documentation.py`) and `robotcode doc` (`packages/repl/src/robotcode/repl/doc_cli.py`) resolve with the flag of the `ImportsManager` or of `robot.toml`. Verify the hover scenario with a language server test, and `robotcode doc` with an inline Python name in a test.
- [ ] 2.3 Add `robotcode.analysis.robot.evaluatePythonInVariables` (`boolean` or `null`, default `null`, scope `resource`) to `package.json`, with a description that says what it decides and that a value here overrides `robot.toml`. Generate `docs/src/content/docs/reference/config.md` with `hatch run create-config-docs` and `reference/vscode-settings.md` with `hatch run create-vscode-settings-docs`, and verify that both list the setting.
- [ ] 2.4 Verify "Running is not affected": a test that logs `${{ 1 + 1 }}` passes with `robotcode robot` while the setting is off.

## 3. IntelliJ

- [ ] 3.1 On the Analysis page (`RobotCodeAnalysisConfigurable.kt`), add the choice "From robot.toml", "On", "Off" next to the load library timeout, stored in `RobotCodeServerSettings`, with labels and the comment taken from the VS Code setting (`RobotCode.properties`); the settings tree gets `evaluatePythonInVariables` in `robotcode.analysis.robot` only for "On" or "Off". Verify the scenarios of the modified "Cache and library settings of the Analysis page" with tests in `intellij-client/src/test/kotlin/` and `(cd intellij-client && ./gradlew test)`.

## 4. Verification

- [ ] 4.1 `hatch run lint:all`, `npm run lint` and `hatch run test:test` pass; the prototype's marker projects show no marker file with the setting off, and the 31-file project of #632 keeps its diagnostics.

## Workflow follow-up

- Commit only on request; the OpenSpec files in `docs(openspec)` commits; push on request.
- Archive the change.
- Plan the performance part of #632 (resolving only the variables a name uses, a cache keyed by them) as a change of its own.
