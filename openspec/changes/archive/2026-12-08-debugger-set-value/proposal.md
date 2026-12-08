# Proposal

## Why

While a run is paused, every RobotCode debugger offers to change a variable's value, and none does what it promises (#671). In VS Code, `setVariable` always writes into the innermost scope at the stop, so a variable edited under Test, Suite or Global, or under an outer frame, keeps its old value where it is shown, and `setExpression` has no handler, so Set Value on a watch expression ends with an error. In `robotcode robot-debug`, `.set` writes only the selected frame, so a test or suite variable changed there is only shadowed in that frame; it stores every value as a string and can't set list or dictionary variables. The IntelliJ plugin offers Set Value only in the Local scope of the innermost frame, to stay clear of these errors.

## What Changes

- Set Value in a debug client changes the variable in the scope it is shown under. Under Local of a frame it changes that frame's own variables. Under Test, Suite and Global it sets the variable the way Robot Framework's `Set Test Variable`, `Set Suite Variable` and `Set Global Variable` do, so the scopes between the paused keyword and the target scope, which Robot Framework creates as copies, get the new value too.
- Set Value on a watch expression works for a whole variable (`${name}`, `@{name}`, `&{name}`) and changes it in the selected frame's own variables. Any other expression, including item access such as `${list}[0]`, is rejected with a message that says what can be set.
- Set Value reads the entered value as the Debug Console evaluates expressions since #684: a value that is exactly one variable gives that variable's value with its type, any other value is a Python expression in which Robot Framework variables are replaced first, so strings need quotes. Today Set Value always takes the second way, so a value `${name}` fails when `${name}` holds a string.
- `.set` of `robotcode robot-debug` gets the options `--test`, `--suite` and `--global`, which set the variable as the keywords of the same names do, without running a keyword: the log gets no entry and the test's status doesn't change. Without an option it changes the selected frame's own variables, as today.
- `.set` reads the value as Robot Framework reads an argument of `Set Variable`: a value that is exactly one variable keeps its type (`.set ${n} ${7}` sets a number, `.set ${x} ${list}` the list), any other value is a string, as today. List and dictionary variables can be set.
- The IntelliJ plugin offers Set Value for the Local variables of every frame and for the Test, Suite and Global groups.
- No debugger ever creates a variable: a name that does not exist in the target scope is rejected with a message that names the scope. Items of lists and dictionaries stay unsupported everywhere; VS Code gets a message that says so.

## Capabilities

### New Capabilities

- `debugger-set-value`: how RobotCode's debuggers change a variable's value at a stop, on a client's `setVariable` or `setExpression` request and with `.set` in `robotcode robot-debug`: which scope is written, that no variable is created, how the value is read and what is rejected.

### Modified Capabilities

- `intellij-debugging`: Set Value is offered for the variables of every frame and scope instead of only the Local scope of the innermost frame, and the value of one variable gives that variable's value.

## Impact

- `packages/robot/src/robotcode/robot/utils/variables.py`: a helper used by both debuggers that tells whether a text is a whole variable and writes a value into a frame's own variables or into Test, Suite or Global.
- `packages/debugger/src/robotcode/debugger/debugger.py`: `set_variable` writes the scope of the matched variables reference and reads the value as the Debug Console does; a new `set_expression`. `server.py`: a `setExpression` handler; `dap_types.py`: its types. The launcher forwards the request like every request it does not handle itself.
- `packages/repl/src/robotcode/repl/console_interpreter.py` (`.set`) and `packages/repl/src/robotcode/repl/_debug/controller.py` (`set_variable`).
- `intellij-client`: `RobotCodeStackFrame.kt`, `RobotCodeValueGroup.kt`, `RobotCodeNamedValue.kt` and `RobotCodeSetValueTest.kt`.
- Tests under `tests/robotcode/debugger/` and `tests/robotcode/repl/`.
- Docs: `guides/vscode/running-and-debugging.mdx`, `guides/pycharm/debugging.mdx`, `guides/cli/robot-debug.md`; the skill reference `plugins/robotcode/skills/robotcode/references/debugging.md` in `robotframework-agent-plugins`, synced into `chat-plugins`.
