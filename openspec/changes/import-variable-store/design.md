# Design: import-variable-store

## Context

See proposal.md, Why. Facts gathered on 2026-12-06 with Robot Framework 5.0 and 7.5 and the generated project of #632 (121 files; 60 suites and 60 resources with 50 variables each, 3 variable files with 300 variables, every file importing `Resources/Generated/${CONFIGURATION_NAME}/…`):

- Robot Framework (`running/namespace.py`, `suiterunner.py`): a suite's own variables are set delayed, then the imports run in order; each name is resolved with `self.variables.replace_string()` against the store as it is at that import; a resource adds its variables with `set_from_variable_section(…, overwrite=False)` before its own imports run, a variable file with `set_from_file(…, overwrite=False)`; `resolve_delayed()` runs once after all imports. Existing values never change during the imports, only names are added. When a delayed value fails, the store removes the variable (`VariableStore._resolve_delayed` pops it), so later imports don't find it.
- RobotCode: `ImportResolver` (`import_resolver.py`, shared by both analyzers and by the namespace cache's restore) collects the visible variables as a name-to-value dict (`VariableScope.as_robot_variables()`), again after every import that adds variables (7,623 times in the big project). Every function that resolves a name or arguments (`find_file`, `find_library`, `find_variables`, `resolve_args` in `library_doc.py`) builds a new store from that dict and resolves all of it (28,371 times, median 2,437 variables). The imports manager's caches `_library_files_cache`, `_resource_files_cache` and `_variables_files_cache` key on the whole dict; their lookups hashed 44 million values in the prototype.
- Compared with `robot --dryrun` on small projects: imports in order, variables of later imports, precedence of command line, own and imported variables, and of two variable files behave the same in RobotCode. Different: a delayed variable that fails at one import is resolved again at a later one.
- The store is guarded by `analysis-python-in-variables`: stand-ins for two finders, a store class that resolves each delayed value under the permission of its definition and denies reading a value whose definition needs Python, and per-resolution permissions. That change's fix of 2026-12-06 (the permission set by the store, `DefinedValue` made once per definition and hashed by identity) is the starting point.
- Prototype (a monkeypatch, not committed): one store per `ImportResolver`, the new variables added at each refresh, no `resolve_delayed()`, names resolved against it: big project 449 s → 15 s (written-out paths 6.5 s), small (31 files) 8.4 s → 2.7 s, identical diagnostics, 121 store builds instead of 28,371. Most of what remains is the cache keys and the dict collected per import.

## Goals / Non-Goals

**Goals:**
- One store per import resolution of a file, growing as in Robot Framework, resolved only as far as a name or argument needs.
- Caches of the import lookups that don't depend on all visible variables.

**Non-Goals:**
- No change to the hover, the completion, the Documentation code action and `robotcode doc`, which resolve with their own store per request; they are rare.
- No change to how the loading process resolves a library's arguments: Robot Framework resolves them there with the variables it gets, keeping their types (`${1}` as a number, `@{list}` as items).
- No report at a variable's definition when its value fails (Robot Framework reports "Setting variable '…' failed" there); the analyzers check the values of definitions on their own.

## Decisions

### D1: One growing store per import resolution

`ImportResolver` keeps one store for a file's imports: the default variables, `${EXECDIR}`, the command line variables and the file's own variables, delayed as in Robot Framework, with the guards of `analysis-python-in-variables`. When an import adds variables to the scope, the resolver adds them to the store with `overwrite=False`: definitions through `set_from_variable_section` (`set_from_variable_table` before 7.0), values of variable files only where the name is absent; a value of a variable file the analysis has none of (a list, an object) keeps a later variable of its name out, as that variable exists in Robot Framework. `resolve_delayed()` is not called. Before each name or argument is resolved, `${CURDIR}` is set to the import's directory, as `resolve_robot_variables()` sets it per call today. A store setup shared with `resolve_robot_variables()` (`library_doc.py`) keeps both alike.

The store is made when the first name or argument with a variable is resolved, and the variables added until then go into it in their order; a file whose imports have no variables makes none. Made at the start, a store of some 2,400 variables for each file slowed the analysis of the generated project with written-out paths from 6.6 s to 9.3 s.

The failure of a delayed value then removes the variable as Robot Framework does, which gives the requirement "A variable whose value fails"; a value denied for needing Python stays a placeholder (the guarded store), so its later uses are reported as needing Python.

- Rejected: a cache keyed by the values a resolution reads. Its key needs the variables a name uses, transitively through their values, items and the extended syntax; a miss still builds the whole store; and the divergence from Robot Framework stays.
- Rejected: one store per collected dict. The big project collects 7,623 dicts; that is about a quarter of today's builds.

### D2: Names resolved by the import resolver, lookups by resolved name

The import resolver resolves an import's name against its store and passes the resolved name to the imports manager, which looks it up as it looks up a name without variables today (`_find_library_simple`, `__find_resource_simple`, `__find_variables_simple`, keyed by name, base directory and file type). Arguments are resolved against the store per argument, with the per-line permissions of `analysis-python-in-variables`. A failure keeps today's messages and codes (`Replacing variables from setting '…' failed: …`, `VariableNeedsPythonEvaluation`). The variable-keyed paths of `find_library`, `find_resource` and `find_variables` remain for the callers outside the import resolution.

The lookup normalizes an absolute path as Robot Framework's `find_file` does (`robot_path.find_file_ex`), so `${CURDIR}/../lib.py` names the same file, entry and cache key as the path without `..`, and the file check matches its changes. Its cache of the `sys.path` directories follows changes of `sys.path`: names with variables went through Robot Framework's `find_file` before, which reads `sys.path` each time, and a cache made before the language server added the `python-path` of `robot.toml` missed the files there. The arguments are resolved only when the import's file or module is found: Robot Framework doesn't resolve the arguments of an import it can't find, so a failing delayed value in them must not remove the variable for later imports. The arguments of a variable file are replaced as Robot Framework replaces them before it imports the file (`replace_list`): a variable that doesn't exist or whose value failed makes the import fail with Robot Framework's message (`Replacing variables from setting 'Variables' failed: …`), and the file's variables aren't added. Python the analysis doesn't evaluate and a value it doesn't know keep their warnings, and the file is loaded with the arguments as written, as Robot Framework would load it at run time.

### D3: The dict of visible variables only where a loading process needs it

The loading process of a library or variable file gets the variables as a name-to-value dict, because Robot Framework resolves the import's arguments there; the import resolver collects the dict only when it creates such an entry. Once the store is made, the dict comes from it: resolved values as they are, delayed values with their definitions, a variable whose value failed left out, so the loading process resolves the arguments as the store does and loads under the key the entry has. Before that, it comes from the scope; `VariableScope.as_robot_variables()` lists the variables in precedence order, so that of names written otherwise (`${HOST}`, `${host}`) the one with precedence wins, also for the hover and the completion. The loading process gets the found module or file and doesn't look the name up again, so a resolved name isn't resolved twice. A failed import keeps its resolved name, or none when its name didn't resolve, instead of the dict: the language server's file check (`robot_workspace.py`) only looks for the file of a name that resolved.

### D5: Values the analysis doesn't know

A variable file's list, dictionary or other object has no value in the analysis (`VariableDefinition.resolvable_value` is `None`). Such a variable gets a placeholder in the store, which keeps a later variable of its name out, as the variable exists in Robot Framework; a name or argument that uses it is reported with the warning `VariableValueUnknown`, through the same record as a denied Python evaluation, since Robot Framework turns any failure of a stored value into "not found". `&{TEST_METADATA}` (Robot Framework 7.5) joins the default variables, so that all built-in variables have values.

### D4: Verifying the time

The requirement "Time with variables in import paths" is checked by hand with the generator of #632, kept in the git-ignored `playground/issue-632/`, on both variants; it is not part of the repository, as a timing can't run in CI. A test in the matrix guards the structure instead of the time: the analysis of a small project builds one store per file, and none for a project without variables in its import paths, counted by spying on the store setup.

## Risks / Trade-offs

- [A project whose delayed variable fails at one import now gets a report at each later import that uses it] → that is what `robot` reports; the message is unchanged.
- [Robot Framework's store API (`set_from_variable_section`/`set_from_variable_table` with `overwrite`, `VariableStore.add`) is used directly] → the namespace of Robot Framework 5.0 to 7.5 uses the same calls; the matrix covers each version.
- [The open change `library-keyword-set-declaration` adds a store builder next to `resolve_args` and assumes variable files get resolved arguments] → since `analysis-python-in-variables` they get them as written; whichever change lands second adapts its design and the shared store setup.
- [A timing requirement can't run in CI] → measured by hand with the generator, guarded in CI by the count of store builds (D4).

## Migration Plan

None; the namespace cache's format doesn't change. A project that relied on a failed delayed variable resolving at a later import now gets the reports that `robot` gives.
