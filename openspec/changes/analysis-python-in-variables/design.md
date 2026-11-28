# Design: analysis-python-in-variables

## Context

See proposal.md, Why. Facts gathered on 2026-11-18 with Robot Framework 5.0, 6.1 and 7.5:

- Robot Framework resolves a variable through a chain of finders (`robot/variables/finders.py`, `VariableFinder._finders`): stored variables, numbers, `${EMPTY}`, inline Python, environment variables, and the extended variable syntax. Two of them run Python code: `InlinePythonFinder` evaluates `${{ … }}` with `evaluate_expression`, and `ExtendedFinder` evaluates `${base.rest}` as `eval("_BASE_VAR_" + rest, {"_BASE_VAR_": base})`, which has the built-ins, `__import__` among them. The chain has the same attribute names and classes in 5.0, 6.1 and 7.5; `Variables._replacer._finder._finders` reaches it.
- When Robot Framework runs a suite, it sets the suite's variables delayed, resolves each import name with `replace_string()`, which resolves only the variables in the name, and calls `resolve_delayed()` once after all imports (`running/suiterunner.py`).
- RobotCode resolves variables with `resolve_robot_variables()` in `library_doc.py`: a new `Variables` with all visible variables and `resolve_delayed()` on all of them. It is used for import names (`find_file`, `find_library`, `find_variables`), import arguments (`resolve_args`), the hover (`resolve_variable`, `replace_variables_scalar`), the Documentation code action, `robotcode doc`, import completion, and the variables a library gets while it is loaded (`get_library_doc`). The hover, the code action and the names and arguments of imports run in the analyzing process, that is in the language server; loading and import completion run in the processes of `ImportsManager`.
- Measured: an unused `${UNUSED}    ${{ … }}` and an unused `${UNUSED2}    ${EMPTY.join(…)}`, each writing a file, run on every `robotcode analyze code`, in the loading process also with a literal import path, and with `${CONFIGURATION_NAME}` in an import path also in the analyzing process.
- A prototype that drops both finders from the chain in every process (a `sitecustomize.py`) stopped both, and the diagnostics of a 31-file project with variables in its import paths stayed the same. An import that needs inline Python then failed with `Variable '${{ "sub" }}' not found.`, which is misleading.
- A failed import is reported with the severity error and the class name of the exception as its code (`import_resolver.py`); the code `DataError` comes from the `DataError` that `find_file` and its siblings raise around Robot Framework's error.

## Goals / Non-Goals

**Goals:**
- No inline Python and no extended variable syntax evaluated by the analysis unless the project or the user allows it.
- A clear warning where a name can't be resolved for that reason.

**Non-Goals:**
- Not a security boundary: libraries and variable files still run when they are loaded for the analysis, as they must for their keywords and variables. Untrusted workspaces are handled by VS Code's Restricted Mode, where RobotCode doesn't run.
- No change to the performance of resolving variables (#632, resolving only the variables a name uses and a cache keyed by them); that is a change of its own.
- No change to running tests, the REPL or the debugger.

## Decisions

### D1: Stand-ins for the two finders

`resolve_robot_variables()` gets the flag `evaluate_python`. Without it, the two finders in the chain of the new `Variables` are replaced by stand-ins that raise the new `VariableNeedsPythonEvaluation`, a `DataError`, where the original finder would take the variable: for inline Python when the variable's base is `{…}`, as `InlinePythonFinder` checks; for the extended syntax when the name matches `ExtendedFinder`'s pattern and the base variable exists. When the base variable doesn't exist, the stand-in returns "not found" as the original does, so a plain typo keeps Robot Framework's message. `resolve_variable()`, which builds its own `VariableFinder`, uses the same chain. `resolve_delayed()` swallows the error for variables nobody uses, as it does for other errors.

- Rejected: dropping the two finders, as the prototype did: a name that needs them is then "not found".
- Rejected: leaving out variables whose value contains `${{` or a `.`: a value can reach the evaluation through another variable, and text matching would miss or hit wrongly.

### D2: The setting and where it is read

`evaluate-python-in-variables` in `[tool.robotcode-analyze]` of `robot.toml`, a boolean, off when unset; `robotcode.analysis.robot.evaluatePythonInVariables` in VS Code, `boolean` or `null` with `null` as default; in IntelliJ a choice "From robot.toml", "On", "Off" on the Analysis page next to the load library timeout, with labels as in VS Code. A value set in the editor overrides `robot.toml`, as for `load-library-timeout` (`document_cache_helper.py` takes the editor value when it is set; the description of `robotcode.analysis.robot.loadLibraryTimeout` says so). `robotcode analyze` and `robotcode doc` read only `robot.toml`. The maintainer chose on 2026-11-18 that the analysis doesn't evaluate by default and a setting allows it, and that the setting lives in `robot.toml` with the editor settings next to it.

- Rejected: only a setting of the user or the machine, which a project can't set: every developer and every CI job would have to set it, there would be no profiles, and the command line and the editor could disagree. A project that sets it opens nothing new, as its libraries and variable files run anyway.

### D3: Passing the setting on

`ImportsManager` keeps the flag and passes it to every function that resolves variables, also to those it runs in its loading processes (`get_library_doc`, `get_variables_doc`, the import completion), as an argument. The hover and the Documentation code action take it from the namespace's `ImportsManager`. The flag is part of what changes the analysis like the other analysis settings: when it changes, the language server analyzes again as for `load-library-timeout`. Where a cache keeps a result that depends on resolved names or arguments, its key includes the flag; task 2.1 checks the caches of `ImportsManager` and the namespace cache for that.

### D4: The diagnostic

`VariableNeedsPythonEvaluation` joins `Error` in `errors.py`. `find_file`, `find_library` and `find_variables` re-raise it with their message prefix, keeping its class, so that the import resolver reports it with that code. The import resolver reports it as a warning; other import errors stay errors. The message names the variable and the setting, for example: "Variable '${{ "sub" }}' needs Python to be evaluated, which the analysis doesn't do; `evaluate-python-in-variables` allows it." An import of an import that fails this way is reported as "Import definition contains errors." as other failures are. The arguments of imports are resolved with `ignore_errors=True` today, so an argument that needs Python stays as written. The hover shows no value, as for any variable it can't resolve.

## Risks / Trade-offs

- [A project that uses inline Python or the extended syntax in import names now gets a warning, and the keywords of that import are unknown, until it sets `evaluate-python-in-variables`] → the warning names the setting.
- [Robot Framework's finder chain is not public API] → the attribute names and classes are the same from 5.0 to 7.5; tests in the Robot Framework matrix cover each version, and a missing attribute makes `resolve_robot_variables()` fail loudly in the tests rather than evaluate silently.
- [A library whose import arguments need inline Python is loaded with the arguments as written] → as today for arguments that can't be resolved; the warning at a name doesn't cover arguments.

## Migration Plan

None. The default changes what the analysis evaluates; a project that needs the old behavior sets `evaluate-python-in-variables = true`.

Next to it, not part of this change: the HTTP server of the Documentation viewer calls `get_library_doc()` in the language server process (`http_server.py`), so a library shown there runs in that process and not in a loading process.
