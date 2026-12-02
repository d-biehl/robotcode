# Design: analysis-python-in-variables

## Context

See proposal.md, Why. Facts gathered on 2026-11-18 and 2026-11-30 with Robot Framework 5.0, 6.1 and 7.5:

- Robot Framework resolves a variable through a chain of finders (`robot/variables/finders.py`, `VariableFinder._finders`): stored variables, numbers, `${EMPTY}`, inline Python, environment variables, and the extended variable syntax. Two of them run Python code: `InlinePythonFinder` evaluates `${{ … }}` with `evaluate_expression`, and `ExtendedFinder` evaluates `${base.rest}` as `eval("_BASE_VAR_" + rest, {"_BASE_VAR_": base})`, which has the built-ins, `__import__` among them. The chain has the same attribute names and classes in 5.0, 6.1 and 7.5; `Variables._replacer._finder._finders` reaches it.
- A value from `*** Variables ***` waits in the store as a `Resolvable` (`robot/variables/resolvable.py`, `resolve(variables)` and `report_error(error)`, the same in 5.0, 6.1 and 7.5) until it is first needed; `VariableStore._resolve_delayed` calls its `resolve()` with the variables it belongs to, so a value that uses another variable resolves that one inside.
- When Robot Framework runs a suite, it sets the suite's variables delayed, resolves each import name with `replace_string()`, which resolves only the variables in the name, and calls `resolve_delayed()` once after all imports (`running/suiterunner.py`).
- RobotCode resolves variables with `resolve_robot_variables()` in `library_doc.py`: a new `Variables` with all visible variables (`VariableScope.as_robot_variables()`, name to value) and `resolve_delayed()` on all of them. It is used for import names (`find_file`, `find_library`, `find_variables`), import arguments (`resolve_args`), the hover (`resolve_variable`, `replace_variables_scalar`), the Documentation code action, `robotcode doc` (only its target and arguments, from the command line), import completion, and the variables a library gets while it is loaded (`get_library_doc`). The hover, the code action and the names and arguments of imports run in the analyzing process, that is in the language server; loading and import completion run in the processes of `ImportsManager`. The analyzer's own resolution of variables in variable names (`_resolve_variable_to_string` in `namespace_analyzer.py`) already treats `${{ … }}` as not resolvable and evaluates nothing.
- Variable definitions from `*** Variables ***` are made in two places: `NamespaceAnalyzer` for the file it analyzes, and the model visitor in `library_doc.py` for resource files. Both know the source and line of each definition.
- Measured: an unused `${UNUSED}    ${{ … }}` and an unused `${UNUSED2}    ${EMPTY.join(…)}`, each writing a file, run on every `robotcode analyze code`, in the loading process also with a literal import path, and with `${CONFIGURATION_NAME}` in an import path also in the analyzing process.
- A prototype that drops both finders from the chain in every process (a `sitecustomize.py`) stopped both, and the diagnostics of a 31-file project with variables in its import paths stayed the same. An import that needs inline Python then failed with `Variable '${{ "sub" }}' not found.`, which is misleading.
- A failed import is reported with the severity error and the class name of the exception as its code (`import_resolver.py`); the code `DataError` comes from the `DataError` that `find_file` and its siblings raise around Robot Framework's error.
- The `# robotcode:` comments are parsed by `ModifiersVisitor` in `diagnostics_modifier.py`: actions with a list of codes, normalized by dropping `_`, `-` and spaces and lowercasing; a rule per line with a rank (file, block, inline level; line; position), the nearest winning; at the end of a statement for that line, indented in a block to the block's end, in the first column to the end of the file. A `reset` without a list is documented as resetting all diagnostics (`reference/diagnostics-modifiers.md`).

## Goals / Non-Goals

**Goals:**
- No inline Python and no extended variable syntax evaluated by the analysis unless the project, the user or a comment at the place allows it.
- One vocabulary for that permission in `robot.toml`, the editors and the comments, open for further capabilities.
- A clear warning where a name or argument can't be resolved for that reason, naming where to allow it.

**Non-Goals:**
- Not a security boundary: libraries and variable files still run when they are loaded for the analysis, as they must for their keywords and variables. Untrusted workspaces are handled by VS Code's Restricted Mode, where RobotCode doesn't run.
- No change to the performance of resolving variables (#632, resolving only the variables a name uses and a cache keyed by them); that is a change of its own.
- No change to running tests, the REPL, the debugger or `robotcode doc`.
- No further capability now; the table and the comments take only `python-evaluation`.

## Decisions

### D1: Stand-ins for the two finders, a permission per resolution

In the chain of every `Variables` that `resolve_robot_variables()` builds, and of the `VariableFinder` that `resolve_variable()` builds, the two finders are replaced by stand-ins that ask the current permission. Allowed, they do what the original finder does. Denied, they raise the new `VariableNeedsPythonEvaluation`, a `DataError`, where the original finder would take the variable: for inline Python when the variable's base is `{…}`, as `InlinePythonFinder` checks; for the extended syntax when the name matches `ExtendedFinder`'s pattern and the base variable exists. When the base variable doesn't exist, the stand-in returns "not found" as the original does, so a plain typo keeps Robot Framework's message.

The permission follows the line where the Python code is written, as diagnostics modifiers follow a diagnostic's line (maintainer, 2026-12-01):

- `resolve_robot_variables()` and the functions that call it get the permission at the place of what they resolve: the line of the hover or of the import being completed. For an import it is the setting with the expressions of its name and of each argument that a comment on their line allows or denies (`PythonEvaluation.allowed_names`, `denied_names`, the variables of a text as Robot Framework's finders get them), since a library's arguments resolve together in the loading process; the stand-ins ask for the expression they are given. A denial wins over an allowance of the same text.
- Each value from `*** Variables ***` carries per part the decision of a comment on its line and the line (D3). `resolve_robot_variables()` wraps each `Resolvable` in the store: while it resolves, the permission is the setting with the expressions of the parts their comments decide for, and afterwards the previous one again. A value that uses another variable resolves that one under its own definition's permission.
- Values of variable files, of command line variables and of `robot.toml` `variables` are not resolved by Robot Framework and are not affected.

A value denied at its definition stays in the store as a placeholder, and the store, whose class is swapped for one that guards it, denies every read of it, by a finder as by `$name` in inline Python, which reads the store directly; Robot Framework turns such an error into "not found", so the denial with the definition's place, the line of the part with the expression, is recorded and the caller raises it. `resolve_delayed()` swallows the error for variables nobody uses, as it does for other errors.

- Rejected: dropping the two finders, as the prototype did: a name that needs them is then "not found".
- Rejected: leaving out variables whose value contains `${{` or a `.`: a value can reach the evaluation through another variable, and text matching would miss or hit wrongly.
- Rejected: the permission of the import for everything its name needs, values of definitions included: the maintainer chose on 2026-11-30 that the permission counts where the Python code is written.

### D2: The capabilities table

`[tool.robotcode-analyze.capabilities]` in `robot.toml`, like Cargo's `[lints]`: a name per capability, `"allow"` or `"deny"`; for now only `python-evaluation`, denied when unset. In the code a `CapabilitiesConfig` with `python_evaluation: Optional[CapabilityLevel]` (an enum `allow`, `deny`) and the alias `python-evaluation`, in `AnalyzeConfig` as `capabilities`, passed on by `to_workspace_analysis_config`. The editors have the same table: in VS Code the object `robotcode.analysis.capabilities` with the property `python-evaluation`, `"allow"` or `"deny"`, read by `AnalysisConfig` of the language server as `AnalysisCapabilitiesConfig` with the same alias; in IntelliJ a choice per capability, "From robot.toml", "Allow" or "Deny", on the Analysis page next to the load library timeout. An editor entry overrides the `robot.toml` entry of the same name, as for `load-library-timeout` (`document_cache_helper.py` takes the editor value when it is set). `robotcode analyze` reads only `robot.toml`.

The maintainer chose on 2026-11-18 that the analysis doesn't evaluate by default and a setting in `robot.toml` with editor settings next to it allows it, and on 2026-11-30 that this setting is the table, named like the comments.

- Rejected: the boolean `evaluate-python-in-variables` of the plan of 2026-11-18: a second capability would need a second key with its own name, and the settings and the comments would speak of the same thing in two ways.
- Rejected: only a setting of the user or the machine, which a project can't set: every developer and every CI job would have to set it, and the command line and the editor could disagree. A project that allows it opens nothing new, as its libraries and variable files run anyway.

### D3: Where the permission comes from, and passing it on

The permission at a place is the decision of a comment there (D5), else the setting of D2. The capability rules of a file are made in `get_model_doc` and kept in its `ResourceDoc`, which both analyzers share; its import entities carry the decision of a comment on the line of their name and of each argument, its variable definitions on the line of each part of the value, `None` without one. The analyzers stay unchanged (maintainer, 2026-12-01: in the shared code, as new analysis behavior goes only into the `SemanticAnalyzer`): the namespace gives the definitions the analyzer made for the file its own decision when the hover resolves, and adds the hints of D5 to the file's diagnostics. The setting is not stored in the entities; it is part of the namespace cache's configuration fingerprint, so a change of it builds the namespaces again. The cache format changes with the new fields, and the new version drops older caches.

`ImportsManager` keeps the setting. The import resolution passes the permission of each import, and the setting for the values, to every function that resolves its name or arguments, also into the loading processes, as arguments that can be pickled. The hover and the Documentation code action take the permission at the line in their document; import completion, signature help and inlay hints at their line. The Documentation Viewer gets a name the analysis can't resolve as text, since `robotcode doc` would evaluate it. The REPL's completion and the arguments of variable files from `robot.toml` or the command line, which are configuration, evaluate as before. `robotcode doc` allows it: what it resolves comes from the command line, typed by the user, not from a file (maintainer, 2026-12-01). Where a cache of `ImportsManager` keys on a name or arguments before they are resolved, its key includes the permission and the setting. A change of the setting makes the language server analyze again, as for `load-library-timeout`.

### D4: The diagnostic

`VariableNeedsPythonEvaluation` joins `Error` in `errors.py`. `find_file`, `find_library` and `find_variables` re-raise it with their message prefix, keeping its class, so that the import resolver reports it with that code. An argument that needs Python is found where the arguments are resolved for the load, in the loading process: `get_library_doc` reports it as an error of the library's documentation with that code, and the library is loaded without arguments, as when its arguments fail; `get_variables_doc` reports it the same way and passes the argument as written, as for other arguments that can't be resolved. For that, a variable file gets the import's arguments as written and resolves them in the loading process, as a library already does; the cache key stays the resolved arguments. The import resolver reports it as a warning; other import errors stay errors. The message names the variable or expression, `allow[python-evaluation]` and `[tool.robotcode-analyze.capabilities]`, and, when the Python is in the value of a definition, that definition's file and line, since its comment belongs there; the wrapper of D1 adds them. For example: "Variable '${DIR}' needs Python to be evaluated (k.resource:3), which the analysis doesn't do; allow it with `# robotcode: allow[python-evaluation]` there or in `[tool.robotcode-analyze.capabilities]`." An import of an import that fails this way is reported as "Import definition contains errors." as other failures are, but as a warning. The hover shows no value, as for any variable it can't resolve.

### D5: The comments

`allow` and `deny` join the actions of `ModifiersVisitor` and use its scope and rank. Their rules are kept apart from the rules for diagnostics: `allow` and `deny` never change a diagnostic, and `ignore`, `error`, `warning`, `information` and `hint` never change a capability. `reset[python-evaluation]` goes back to the setting; a `reset` without a list stays as documented, for diagnostics only. `allow` and `deny` take capability names only, normalized as codes are, and have no form without a list; they are recognized only as words, and an action on a capability and one on diagnostics don't replace each other in a comment. Within a line the nearest comment decides; a comment decides for its line only, also in a statement over several lines, as for diagnostics. A name that is no capability, or an `allow` or `deny` without a list, gets a hint with the new code `UnknownCapability` at the comment, reported with the diagnostics of the file. The capability rules of a file are made once per version of the file, with its `ResourceDoc`, which is cached; `get_model_doc` has no text to look for the marker first.

- Rejected: a marker such as `# robotcode: evaluate[python]`: the maintainer chose on 2026-11-30 `allow` and `deny` as in Rust, so that the mechanism can take further capabilities later.

## Risks / Trade-offs

- [A project that uses inline Python or the extended syntax in import names or arguments, or in values those use, now gets a warning, and the keywords of that import are unknown, until it allows `python-evaluation`] → the warning names the comment, the setting and the definition where the Python is written.
- [Robot Framework's finder chain and `Resolvable` are not public API] → the attribute names and classes are the same from 5.0 to 7.5; tests in the Robot Framework matrix cover each version, and a missing attribute makes `resolve_robot_variables()` fail loudly in the tests rather than evaluate silently.
- [A library whose import arguments need inline Python is loaded without them, a variable file with them as written] → as today when arguments fail or can't be resolved; the warning says why.
- [The namespace cache of an older version is dropped once] → the next analysis builds it again.

## Migration Plan

None. The default changes what the analysis evaluates; a project that needs the old behavior sets `python-evaluation = "allow"` in `[tool.robotcode-analyze.capabilities]`.

Next to it, not part of this change: the HTTP server of the Documentation viewer calls `get_library_doc()` in the language server process (`http_server.py`), so a library shown there runs in that process and not in a loading process.
