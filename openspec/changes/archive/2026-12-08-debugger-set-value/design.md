# Design

## Context

See proposal.md for the motivation. The facts that shape the approach, read in the code on 2026-10-15 and checked again on 2026-12-08:

- **VS Code debugger.** `Debugger.set_variable` (`packages/debugger/src/robotcode/debugger/debugger.py:2207`) finds the stack frame entry whose `global_id`, `local_id`, `suite_id` or `test_id` equals the variables reference, but then ignores which of the four matched: it checks the name against `context.variables.current` and writes `variables[name] = value` there, the innermost scope at the stop. The Variables view fills its groups differently: Global from `context.variables._global`, Suite from `_suite`, Test from `_test`, Local from the frame's own scope object, which `StackFrameEntry.variables` holds as a weak reference (`debugger.py:245`, `_get_variables_no_filter`, `debugger.py:1731`).
- **`setExpression`.** `supportsSetExpression` is advertised (`default_capabilities.py:11`), but `server.py` has no handler and `dap_types.py` has no types for it. The launcher forwards every request it does not handle itself to the debuggee (`handle_unknown_command`, `launcher/server.py:393`), so a new handler in the debuggee is enough.
- **What VS Code sends.** VS Code (checked in 1.142) sends `setVariable` for an entry of the Variables view when the debugger advertises both `supportsSetVariable` and `supportsSetExpression`, and `setExpression` for a watch expression; it uses `setExpression` for a variable only when `setVariable` is not supported.
- **Value in VS Code.** The entered value is evaluated with `internal_evaluate_expression(variables.replace_string(value), variables)`. Since #684 (704bb7633) the Debug Console and watches evaluate differently (`_evaluate_expression_mode`, `debugger.py:1981`): an expression that is exactly one variable as Robot Framework defines it (`is_variable`) gives that variable's value with its type (`replace_scalar`), anything else goes the old way. So with `${name}` the string `alice`, the value `${name}` gives `alice` in the Debug Console but fails with a `NameError` in Set Value.
- **`robotcode robot-debug`.** `.set` (`packages/repl/src/robotcode/repl/console_interpreter.py:1834`) accepts only `${…}` names without `[`, and calls `DebugController.set_variable(frame, name, value, evaluate=False)` (`_debug/controller.py:367`), which writes the selected frame's store (`_frame_store`) after `replace_string`, so every value becomes a string. `evaluate=True` has no caller. `get_scopes` already reads Test, Suite and Global from the paused context's `context.variables`. Both debuggers import `is_variable` from `robotcode.robot.utils.variables`; `robotcode-robot` is the lowest package both depend on.
- **IntelliJ plugin.** `RobotCodeStackFrame` passes the Local scope's reference to its variables only for the innermost frame (`takeIf { innermost }`), `RobotCodeValueGroup` passes none to the variables of Test, Suite and Global, and `RobotCodeNamedValue.getModifier` offers Set Value only with a reference; it sends `setVariable` with that reference. `RobotCodeSetValueTest` covers this with fakes.
- **Robot Framework's scopes are copies.** `VariableScopes.start_keyword` copies the suite scope, or the test scope while a test runs, so a keyword never sees the caller's locals. `set_global`, `set_suite(name, value, top=False, children=False)` and `set_test` write the current scope and every scope up to the target one and record the assignment, so keyword scopes started later get the value too. The signatures are the same in Robot Framework 5.0.1 and 7.5.1; outside a test, `set_test` raises an error in 5.0 and sets a suite-level variable in 7.5. `VariableStore.__contains__` takes the bare name; `Variables.__setitem__` takes the decorated one, and the store rejects a value that is not a list for `@{}` or not a dictionary for `&{}`.
- **Whole variables.** `IS_VARIABLE_RE` (`^[$@&]\{.*\}(\[[^\]]*\])?$`) also matches `${a}${b}`, `${${x}}` and `${x}[0]`. Robot Framework's `search_variable` tells them apart: for `${x}[0]` it reports the item, for `${${x}}` a base that contains a variable, and `${a}${b}` is not one variable. It treats `${obj.attr}` as one variable with the base `obj.attr`. Checked in Robot Framework 5.0.1 and 7.5.1.
- **Tests.** `_evaluate_at_stop` in `tests/robotcode/debugger/test_evaluate.py` (from #684) runs a suite in-process with `robot.run`, the debugger's listeners and `Debugger.instance`, stops at a breakpoint and calls the debugger from a second thread, as a client's request does. `tests/robotcode/repl/test_debug_console.py` drives `.set` at stops of a real run, and `test_debug_controller.py` calls `DebugController.set_variable` directly.

## Goals / Non-Goals

**Goals:**

- One rule for the target of a set in every debugger: the scope the client shows the variable under, the own variables of the frame a watch expression is evaluated in, or the selected frame or named scope of `.set`.
- Reuse Robot Framework's own scope semantics for Test, Suite and Global instead of imitating them, in one implementation for both debuggers.
- Error messages that say what went wrong in the words the user sees (scope names, "whole variables").

**Non-Goals:**

- One value syntax for all debuggers: each follows its console, see "How each debugger reads the value".
- Setting items of lists and dictionaries, or anything but whole variables.
- Set Value on watches in the IntelliJ plugin, which doesn't offer it today.

## Decisions

### One helper for both debuggers

`robotcode.robot.utils.variables` gets the two pieces both debuggers need: whether a text is a whole variable (next decision but one), and writing a value into a target scope, the own variables of a frame or Test, Suite or Global, including the existence check and its messages. `Debugger.set_variable`, `Debugger.set_expression` and `DebugController.set_variable` call it after they have read the value their own way.

Alternative, two implementations: rejected, because #671 is what two implementations drifting apart look like. Alternative, `robotcode-runner`: both depend on it too, but the module that already wraps Robot Framework's variable functions for both is in `robotcode-robot`.

### The target scope

- **VS Code and the IntelliJ plugin:** the matched variables reference decides. Local writes the frame's own scope object from `StackFrameEntry.variables()` (via `get_first_or_self()`, as the Variables view does); Test, Suite and Global call `context.variables.set_test`, `set_suite` (defaults) and `set_global`.
- **`.set`:** without an option the selected frame's own variables; `--test`, `--suite` and `--global` call the same three methods on the paused context's `context.variables`, whichever frame is selected.

For a frame's own variables the value is written into that frame's scope object only. For the innermost frame that is `context.variables.current`, today's behaviour. For an outer frame it is the scope the keyword resumes with after the inner keyword returns; the inner keyword's scope is a copy of the test or suite scope, not of the caller's, so nothing has to be propagated and a same-named local of the inner keyword stays untouched.

`set_suite` is called with its defaults (`children=False`), as `Set Suite Variable` without `children=True` does: the value holds for the rest of this suite, not for child suites.

Alternative, writing only the target dictionary (`_suite[name] = value`): rejected, because the copies in the test and keyword scopes between the paused keyword and the suite would keep the old value, the mirror image of today's bug. Alternative for `.set`, running `Set Suite Variable` and its siblings at the prompt: rejected, because the keyword call is logged and can change the test's status, which changing a value at a stop must not do. Alternative, routing Local through `set_keyword`/`set_local_variable`: rejected, because both write `current`, not an outer frame, and `set_local_variable` no longer exists in Robot Framework 7.5.

### Existence is checked in the target scope

Before writing, the bare name must be in the target: the frame scope for Local, the watch case and `.set` without an option, `_test`, `_suite` or `_global` otherwise. Otherwise `NameError("Variable '${x}' not found in the Suite scope.")`, which the DAP layer turns into the error response the client shows and `.set` prints. Without a running test, a Test target fails with `No test is running.` before anything is written, which also evens out the difference between Robot Framework 5.0 and 7.5. A stale frame scope fails with `Frame is no longer available.` instead of writing `current`.

### Whole variables

A text is a whole variable when `search_variable` finds one variable that spans the whole text, has no items, and whose base contains no variable and is not inline Python (`${{…}}`). `setExpression` and `.set` accept only such names; anything else fails with "Only whole variables (`${name}`, `@{name}`, `&{name}`) can be set, not '<text>'." `${obj.attr}` passes this check and then fails the existence check, unless a variable of that name exists, for example from `--variable obj.attr:1`, which is then rightly set.

Alternative, `IS_VARIABLE_RE` with the item part cut off: rejected, because it accepts joined and nested variables.

### `setExpression` sets whole variables in the frame's own scope

The target is the own scope of the frame `frameId` names, or the innermost frame without one; evaluation, existence check and response are the Local path of `set_variable`.

Alternative, resolving the scope a watched variable "comes from" (global, suite, test or local): rejected. With shadowing the origin is ambiguous, and the Variables view groups already give the user explicit control over the scope. A watch is evaluated in the selected frame, so setting it there is what the view suggests.

### How each debugger reads the value

- **VS Code and the IntelliJ plugin:** as the Debug Console. A value for which `is_variable` holds gives `replace_scalar(value)`, the variable's value with its type; any other value is substituted with `replace_string` and evaluated with `internal_evaluate_expression`, as today. The Debug Console's `! ` keyword form is not taken over, so Set Value never runs a keyword; such a value fails as a Python expression. The response is built with `_create_set_variable_result`, so lists and dictionaries get a variables reference and can be expanded.
- **`.set`:** as Robot Framework reads an argument of `Set Variable`, `replace_scalar(value)` in the selected frame's variables: one variable keeps its type, any other value becomes a string with the variables replaced. The store checks `@{}` and `&{}` values, and its error is shown as it is.

Each follows the language of its console: the Debug Console takes Python expressions, the `(rdb)` prompt Robot Framework syntax. Alternatives for the clients: keeping today's path, rejected because since #684 the same text gives a value in the Debug Console and an error in Set Value; a literal mode, rejected because it would change the Debug Console's contract. Alternatives for `.set`: Python expressions as in the clients, rejected because `.set ${name} hello` would need quotes and the prompt otherwise takes Robot Framework syntax; strings only, as today, rejected by #671.

### `.set` syntax

`.set [--test | --suite | --global] ${name} <value>`: at most one option, before the name; the rest of the line after the name is the value. An unknown option or a missing value prints the usage. The dot commands already take options this way, for example `.vars --user`.

### Items get a clear refusal

A variables reference that belongs to an expanded list or dictionary (the variables cache, not a frame) fails with "Items of lists and dictionaries cannot be set." instead of today's "Invalid variable reference.", which also covers a stale reference.

### The IntelliJ plugin passes the reference of the scope

`RobotCodeStackFrame` passes the Local scope's reference to its variables in every frame, and `RobotCodeValueGroup` passes its own reference to the variables of Test, Suite and Global. Items of lists and dictionaries still get none, so Set Value stays unavailable for them. The plugin sends `setVariable` with that reference as today; the debugger does the rest.

### DAP plumbing

`dap_types.py` gets `SetExpressionArguments(expression, value, frame_id, format)`, `SetExpressionRequest`, `SetExpressionResponseBody(value, type, presentation_hint, variables_reference, named_variables, indexed_variables)` and `SetExpressionResponse`, modelled on the `setVariable` types. `server.py` gets `@rpc_method(name="setExpression", param_type=SetExpressionArguments)` that calls `Debugger.instance.set_expression`. Nothing changes in the launcher or in the VS Code extension.

### Commits

The last commit of the change closes #671 with `Fixes #671`. The skill reference lives in `robotframework-agent-plugins`, so its change is a commit there, followed by `hatch run build:sync-chat-plugin` here.

## Risks / Trade-offs

- [The frame's scope object is held weakly and may be gone for a hidden or finished frame] → the Local, watch and `.set` paths fail with "Frame is no longer available." instead of writing `current`.
- [`_test`, `_suite`, `_global` and the `set_*` methods are Robot Framework internals] → the debuggers already read the first three to fill the Variables view and `.vars`, and the methods' signatures were checked in 5.0 and 7.5; the tests run across the Robot Framework matrix.
- [Setting under Test or Suite, or with `--test` or `--suite`, also overwrites a same-named local of the paused keyword] → that is Robot Framework's own behaviour for `Set Test Variable` and `Set Suite Variable`, and the spec says the chain gets the value.
- [`.set ${x} ${list}` stored the text of the list until now and stores the list from now on] → it is what `Set Variable` does, and the guide and the skill reference say so.
- [VS Code sends `setExpression` for Set Value on a watch, but `setVariable` for variables listed under a watch's expansion] → both paths end in the same implementation; items are refused on both.
