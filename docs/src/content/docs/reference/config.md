---
title: robot.toml configuration settings
description: 'Every robot.toml setting with its type and examples: profiles, robot, rebot, libdoc and testdoc options, and the tool.robotcode-analyze settings.'
sidebar:
  label: robot.toml
  order: 2
---

## [profile].description {#profile-description}

Type: `str | None`

Description of the profile.

## [profile].detached {#profile-detached}

Type: `bool | None`

Starts the profile from scratch: the settings outside of profiles,
from all configuration files, and the profiles applied before it
are not used.

Examples:
```toml
[profiles.clean]
detached = true
paths = ["tests"]
```

## [profile].enabled {#profile-enabled}

Type: `bool | Condition | None`

Whether the profile is used when it is selected; a disabled profile
is skipped. An `if` condition computes the value.

Examples:
```toml
# always disabled
enabled = false
```

```toml
# enabled if the environment variable CI is "true"
enabled = { if = 'environ.get("CI") == "true"' }
```

## [profile].hidden {#profile-hidden}

Type: `bool | Condition | None`

Hides the profile from `robotcode profiles list` and from the
profile lists of the editors; it can still be selected by name.
Profiles whose names start with `_` are hidden too.

Examples:
```toml
hidden = true
```

```toml
hidden = { if = 'environ.get("CI") == "true"' }
```

## [profile].inherits {#profile-inherits}

Type: `str | StringExpression | list[str | StringExpression] | None`

Profiles to inherit from. Selecting this profile selects them too;
they are applied before it unless they have a higher `precedence`.

Examples:
```toml
inherits = ["default", "Firefox"]
```

## [profile].precedence {#profile-precedence}

Type: `int | None`

Precedence of the profile. Lower values are executed first. A profile without a precedence counts as 0;
profiles with the same precedence are applied in the order they are selected, for example on the command line.

## args {#args}

Type: `list[str] | None`

Arguments to be passed to _robot_.

Examples:
```toml
args = ["-t", "abc"]
```

## console {#console}

Type: `str | Literal['verbose', 'dotted', 'quiet', 'none'] | None`

How to report execution on the console.
Built-in consoles:

**verbose:** report every suite and test (default)

**dotted:** only show `.` for passed test, `s`
for skipped and `F` for failed tests

**quiet:** no output except for errors/warnings

**none:** no output whatsoever
Other values are interpreted as a custom
console class or module. Argument format is
the same as with --listener.

Examples:

```toml
console = "dotted"
```

```toml
# custom console logger class or module (Robot Framework 7.5 or newer)
console = "path/to/MyConsole.py:arg"
```

corresponds to the `--console console` option of _robot_

## console-colors {#console-colors}

Type: `Literal['auto', 'on', 'ansi', 'off'] | None`

Use colors on console output or not.

**auto:** use colors when output not redirected (default)

**on:** always use colors

**ansi:** like `on` but use ANSI colors also on Windows

**off:** disable colors altogether

Examples:

```toml
console-colors = "on"
```

corresponds to the `-C --consolecolors auto|on|ansi|off` option of _robot_

## console-links {#console-links}

Type: `Literal['auto', 'off'] | None`

Control making paths to results files hyperlinks.

**auto:** use links when colors are enabled (default)

**off:** disable links unconditionally

Examples:

```toml
console-links = "off"
```

corresponds to the `--consolelinks auto|off` option of _robot_

## console-markers {#console-markers}

Type: `Literal['auto', 'on', 'off'] | None`

Show markers on the console when top level
keywords in a test case end. Values have same
semantics as with --consolecolors.

Examples:

```toml
console-markers = "off"
```

corresponds to the `-K --consolemarkers auto|on|off` option of _robot_

## console-width {#console-width}

Type: `int | None`

Width of the console output. Default is 78.

Examples:

```toml
console-width = 100
```

corresponds to the `-W --consolewidth chars` option of _robot_

## debug-file {#debug-file}

Type: `str | StringExpression | None`

Debug file written during execution. Not created
unless this option is specified.

Examples:

```toml
debug-file = "debug.log"
```

corresponds to the `-b --debugfile file` option of _robot_

## default-profiles {#default-profiles}

Type: `str | list[str] | None`

The profiles to use when no profile is selected, for example with
`-p` on the command line or in the editor.

Examples:
```toml
default-profiles = "default"
```

```toml
default-profiles = ["default", "Firefox"]
```

## doc {#doc}

Type: `str | StringExpression | None`

Set the documentation of the top level suite.
Simple formatting is supported (e.g. *bold*). If the
documentation contains spaces, it must be quoted.
If the value is path to an existing file, actual
documentation is read from that file.

Examples:

```toml
doc = "Very *good* example"
```

```toml
# read documentation from a file
doc = "doc_from_file.txt"
```

corresponds to the `-D --doc documentation` option of _robot_

## dotted {#dotted}

Type: `bool | Flag | None`

Shortcut for `--console dotted`.

Examples:

```toml
dotted = true
```

corresponds to the `-. --dotted` option of _robot_

## dry-run {#dry-run}

Type: `bool | Flag | None`

Verifies test data and runs tests so that library
keywords are not executed.

Examples:

```toml
dry-run = true
```

corresponds to the `--dryrun` option of _robot_

## env {#env}

Type: `dict[str, str | StringExpression] | None`

Define environment variables to be set before running tests.

Examples:
```toml
[env]
TEST_VAR = "test"
SECRET = "password"
```

## excludes {#excludes}

Type: `list[str | StringExpression] | None`

Select test cases not to run by tag. These tests are
not run even if included with --include. Tags are
matched using same rules as with --include.

Examples:

```toml
excludes = ["smoke", "wip*"]
```

corresponds to the `-e --exclude tag *` option of _robot_

## exit-on-error {#exit-on-error}

Type: `bool | Flag | None`

Stops test execution if any error occurs when parsing
test data, importing libraries, and so on.

Examples:

```toml
exit-on-error = true
```

corresponds to the `--exitonerror` option of _robot_

## exit-on-failure {#exit-on-failure}

Type: `bool | Flag | None`

Stops test execution if any test fails.

Examples:

```toml
exit-on-failure = true
```

corresponds to the `-X --exitonfailure` option of _robot_

## expand-keywords {#expand-keywords}

Type: `list[str | NamePattern | TagPattern] | None`

Matching keywords will be automatically expanded in
the log file. Matching against keyword name or tags
work using same rules as with --removekeywords.

Examples:

```toml
expand-keywords = ["name:BuiltIn.Log", "tag:expand"]
```

corresponds to the `--expandkeywords name:<pattern>|tag:<pattern> *` option of _robot_

## extend-args {#extend-args}

Type: `list[str] | None`

Append extra arguments to be passed to _robot_.

Examples:
```toml
extend-args = ["-t", "abc"]
```

## extend-env {#extend-env}

Type: `dict[str, str | StringExpression] | None`

Append extra environment variables to be set before run.

Examples:
```toml
[extend-env]
EXTRA_VAR = "value"

```

## extend-excludes {#extend-excludes}

Type: `list[str | StringExpression] | None`

Appends entries to the --exclude option.

Select test cases not to run by tag. These tests are
not run even if included with --include. Tags are
matched using same rules as with --include.

Examples:

```toml
extend-excludes = ["smoke", "wip*"]
```

corresponds to the `-e --exclude tag *` option of _robot_

## extend-expand-keywords {#extend-expand-keywords}

Type: `list[str | NamePattern | TagPattern] | None`

Appends entries to the --expandkeywords option.

Matching keywords will be automatically expanded in
the log file. Matching against keyword name or tags
work using same rules as with --removekeywords.

Examples:

```toml
extend-expand-keywords = ["name:BuiltIn.Log", "tag:expand"]
```

corresponds to the `--expandkeywords name:<pattern>|tag:<pattern> *` option of _robot_

## extend-flatten-keywords {#extend-flatten-keywords}

Type: `list[str | Literal['for', 'while', 'iteration'] | NamePattern | TagPattern] | None`

Appends entries to the --flattenkeywords option.

Flattens matching keywords in the generated log file.
Matching keywords get all log messages from their
child keywords and children are discarded otherwise.

**for:** flatten FOR loops fully

**while:** flatten WHILE loops fully

**iteration:** flatten FOR/WHILE loop iterations

**foritem:** deprecated alias for `iteration`

**name:\<pattern>:** flatten matched keywords using same
matching rules as with
`--removekeywords name:<pattern>`

**tag:\<pattern>:** flatten matched keywords using same
matching rules as with
`--removekeywords tag:<pattern>`

Examples:

```toml
extend-flatten-keywords = ["for", "name:Lib.HugeKw", "tag:flatten"]
```

corresponds to the `--flattenkeywords for|while|iteration|name:<pattern>|tag:<pattern> *` option of _robot_

## extend-includes {#extend-includes}

Type: `list[str | StringExpression] | None`

Appends entries to the --include option.

Select tests by tag. Similarly as name with --test,
tag is case and space insensitive and it is possible
to use patterns with `*`, `?` and `[]` as wildcards.
Tags and patterns can also be combined together with
`AND`, `OR`, and `NOT` operators.

Examples:

```toml
# match tests tagged "foo" or "bar*"
extend-includes = ["foo", "bar*"]
```

```toml
# tests with both "foo" and "bar*" tags
extend-includes = ["foo AND bar*"]
```

corresponds to the `-i --include tag *` option of _robot_

## extend-languages {#extend-languages}

Type: `list[str | StringExpression] | None`

Appends entries to the --language option.

Activate localization. `lang` can be a name or a code
of a built-in language, or a path or a module name of
a custom language file.

Examples:

```toml
extend-languages = ["German", "Finnish"]
```

corresponds to the `--language lang *` option of _robot_

## extend-libdoc {#extend-libdoc}

Type: `LibDocProfile | None`

Changes the `[libdoc]` options that come before it, from an earlier
configuration file or before a profile: a setting given here
replaces the one of `[libdoc]`, and an `extend-` setting adds to it.

Examples:
```toml
[extend-libdoc]
theme = "DARK"
```

## extend-libdoc.doc-format {#extend-libdoc-doc-format}

Type: `Literal['ROBOT', 'MARKDOWN', 'HTML', 'TEXT', 'REST'] | None`

Specifies the source documentation format. Possible
values are Robot Framework's documentation format,
Markdown, HTML, plain text and reStructuredText.
The default value can be specified in library source
code and the initial default value is ROBOT. Markdown
support is new in RF 7.5.

Examples:

```toml
doc-format = "REST"
```

corresponds to the `-F --docformat ROBOT|MARKDOWN|HTML|TEXT|REST` option of _libdoc_

## extend-libdoc.extend-python-path {#extend-libdoc-extend-python-path}

Type: `list[str | StringExpression] | None`

Appends entries to the --pythonpath option.

Additional locations where to search for libraries
and resources.

Examples:

```toml
extend-python-path = ["libs/", "/opt/libs", "libraries.zip"]
```

corresponds to the `-P --pythonpath path *` option of _libdoc_

## extend-libdoc.format {#extend-libdoc-format}

Type: `Literal['HTML', 'XML', 'JSON', 'LIBSPEC', 'MARKDOWN'] | None`

Specifies whether to generate an HTML output for
humans, a machine readable spec file in XML or JSON
format, or a Markdown file. The LIBSPEC format means
XML spec with documentations converted to HTML. The
default format is got from the output file
extension. MARKDOWN is new in RF 7.5.

Examples:

```toml
format = "HTML"
```

corresponds to the `-f --format HTML|XML|JSON|LIBSPEC|MARKDOWN` option of _libdoc_

## extend-libdoc.name {#extend-libdoc-name}

Type: `str | StringExpression | None`

Sets the name of the documented library or resource.

Examples:

```toml
name = "My Project"
```

corresponds to the `-n --name name` option of _libdoc_

## extend-libdoc.python-path {#extend-libdoc-python-path}

Type: `list[str | StringExpression] | None`

Additional locations where to search for libraries
and resources.

Examples:

```toml
python-path = ["libs/", "/opt/libs", "libraries.zip"]
```

corresponds to the `-P --pythonpath path *` option of _libdoc_

## extend-libdoc.quiet {#extend-libdoc-quiet}

Type: `bool | Flag | None`

Do not print the path of the generated output file
to the console.

Examples:

```toml
quiet = true
```

corresponds to the `--quiet` option of _libdoc_

## extend-libdoc.spec-doc-format {#extend-libdoc-spec-doc-format}

Type: `Literal['RAW', 'HTML'] | None`

Specifies the documentation format used with XML and
JSON spec files. RAW means preserving the original
documentation format and HTML means converting
documentation to HTML. The default is RAW with XML
spec files and HTML with JSON specs and when using
the special LIBSPEC format. Not applicable with HTML
or MARKDOWN outputs.

Examples:

```toml
spec-doc-format = "HTML"
```

corresponds to the `-s --specdocformat RAW|HTML` option of _libdoc_

## extend-libdoc.theme {#extend-libdoc-theme}

Type: `Literal['DARK', 'LIGHT', 'NONE'] | None`

Use dark or light HTML theme. If this option is not
used, or the value is NONE, the theme is selected
based on the browser color scheme. New in RF 6.0.

Examples:

```toml
theme = "DARK"
```

corresponds to the `--theme DARK|LIGHT|NONE` option of _libdoc_

## extend-listeners {#extend-listeners}

Type: `dict[str, list[str | StringExpression]] | None`

Appends entries to the --listener option.

Class or module for monitoring test execution.
Gets notifications e.g. when tests start and end.
Arguments to the listener class can be given after
the name using a colon or a semicolon as a separator.

Examples:

```toml
[extend-listeners]
MyListener = []
"path/to/Listener.py" = ["arg1", "arg2"]
```

corresponds to the `--listener listener *` option of _robot_

## extend-metadata {#extend-metadata}

Type: `dict[str, str | StringExpression] | None`

Appends entries to the --metadata option.

Set metadata of the top level suite. Value can
contain formatting and be read from a file similarly
as --doc. Example: --metadata Version:1.2

Examples:

```toml
[extend-metadata]
Version = "1.2"
# value can be read from a file (same rules as --doc)
ReleaseNotes = "release_notes.txt"
```

corresponds to the `-M --metadata name:value *` option of _robot_

## extend-parse-include {#extend-parse-include}

Type: `list[str | StringExpression] | None`

Appends entries to the --parseinclude option.

Parse only files matching `pattern`. It can be:
- a file name or pattern like `example.robot` or
`*.robot` to parse all files matching that name,
- a file path like `path/to/example.robot`, or
- a directory path like `path/to/example` to parse
all files in that directory, recursively.

Examples:

```toml
extend-parse-include = ["*.robot", "tests/**/*.robot"]
```

corresponds to the `-I --parseinclude pattern *` option of _robot_

## extend-parsers {#extend-parsers}

Type: `dict[str, list[str | StringExpression]] | None`

Appends entries to the --parser option.

Custom parser class or module. Parser classes accept
arguments the same way as with --listener.

Examples:

```toml
[extend-parsers]
MyParser = []
"path/to/MyParser.py" = ["arg1", "arg2"]
```

corresponds to the `--parser parser *` option of _robot_

## extend-paths {#extend-paths}

Type: `str | list[str] | None`

Append extra entries to the paths argument.

Examples:
```toml
extend-paths = ["tests"]
```

## extend-pre-rebot-modifiers {#extend-pre-rebot-modifiers}

Type: `dict[str, list[str | StringExpression]] | None`

Appends entries to the --prerebotmodifier option.

Class to programmatically modify the result
model before creating reports and logs. Accepts
arguments the same way as with --listener.

Examples:

```toml
[extend-pre-rebot-modifiers]
"path/to/Modifier.py" = ["arg1"]
```

corresponds to the `--prerebotmodifier modifier *` option of _robot_

## extend-pre-run-modifiers {#extend-pre-run-modifiers}

Type: `dict[str, list[str | StringExpression]] | None`

Appends entries to the --prerunmodifier option.

Class to programmatically modify the suite
structure before execution. Accepts arguments the
same way as with --listener.

Examples:

```toml
[extend-pre-run-modifiers]
MyModifier = []
"path/to/Modifier.py" = ["arg1"]
```

corresponds to the `--prerunmodifier modifier *` option of _robot_

## extend-profiles {#extend-profiles}

Type: `dict[str, RobotProfile] | None`

Adds profiles to those of the earlier configuration files, for
example in `.robot.toml` to those of `robot.toml`. For a profile
that exists already, a setting given here replaces the one of the
profile, and an `extend-` setting adds to it.

Examples:
```toml
[extend-profiles.local]
description = "My local settings"
extend-variables = { BROWSER = "firefox" }
```

## extend-python-path {#extend-python-path}

Type: `list[str | StringExpression] | None`

Appends entries to the --pythonpath option.

Additional locations (directories, ZIPs) where to
search libraries and other extensions when they are
imported. Multiple paths can be given by separating
them with a colon (`:`) or by using this option
several times. Given path can also be a glob pattern
matching multiple paths.

Examples:

```toml
extend-python-path = ["libs/", "/opt/libs", "libraries.zip"]
```

corresponds to the `-P --pythonpath path *` option of _robot_

## extend-rebot {#extend-rebot}

Type: `RebotProfile | None`

Changes the `[rebot]` options that come before it, from an earlier
configuration file or before a profile: a setting given here
replaces the one of `[rebot]`, and an `extend-` setting adds to it.

Examples:
```toml
[extend-rebot]
report-title = "My run"
```

## extend-rebot.console {#extend-rebot-console}

Type: `str | Literal['verbose', 'quiet', 'none'] | None`

How to report on the console.
Built-in consoles:

**verbose:** show output file paths (default)

**quiet:** no output except for errors/warnings

**none:** no output whatsoever
Other values are interpreted as a custom
console class or module. Argument format is
the same as with --listener.

Examples:

```toml
console = "quiet"
```

```toml
# custom console logger class or module
console = "path/to/Console.py:arg"
```

corresponds to the `--console console` option of _rebot_

## extend-rebot.console-colors {#extend-rebot-console-colors}

Type: `Literal['auto', 'on', 'ansi', 'off'] | None`

Use colors on console output or not.

**auto:** use colors when output not redirected (default)

**on:** always use colors

**ansi:** like `on` but use ANSI colors also on Windows

**off:** disable colors altogether

Examples:

```toml
console-colors = "on"
```

corresponds to the `-C --consolecolors auto|on|ansi|off` option of _robot_

## extend-rebot.console-links {#extend-rebot-console-links}

Type: `Literal['auto', 'off'] | None`

Control making paths to results files hyperlinks.

**auto:** use links when colors are enabled (default)

**off:** disable links unconditionally

Examples:

```toml
console-links = "off"
```

corresponds to the `--consolelinks auto|off` option of _robot_

## extend-rebot.doc {#extend-rebot-doc}

Type: `str | StringExpression | None`

Set the documentation of the top level suite.
Simple formatting is supported (e.g. *bold*). If the
documentation contains spaces, it must be quoted.
If the value is path to an existing file, actual
documentation is read from that file.

Examples:

```toml
doc = "Very *good* example"
```

```toml
# read documentation from a file
doc = "doc_from_file.txt"
```

corresponds to the `-D --doc documentation` option of _robot_

## extend-rebot.end-time {#extend-rebot-end-time}

Type: `str | StringExpression | None`

Same as --starttime but for end time. If both options
are used, elapsed time of the suite is calculated
based on them. For combined suites, it is otherwise
calculated by adding elapsed times of the combined
suites together.

Examples:

```toml
end-time = "2024-12-15 14:35:42.123"
```

corresponds to the `--endtime timestamp` option of _rebot_

## extend-rebot.excludes {#extend-rebot-excludes}

Type: `list[str | StringExpression] | None`

Select test cases not to run by tag. These tests are
not run even if included with --include. Tags are
matched using same rules as with --include.

Examples:

```toml
excludes = ["smoke", "wip*"]
```

corresponds to the `-e --exclude tag *` option of _robot_

## extend-rebot.expand-keywords {#extend-rebot-expand-keywords}

Type: `list[str | NamePattern | TagPattern] | None`

Matching keywords will be automatically expanded in
the log file. Matching against keyword name or tags
work using same rules as with --removekeywords.

Examples:

```toml
expand-keywords = ["name:BuiltIn.Log", "tag:expand"]
```

corresponds to the `--expandkeywords name:<pattern>|tag:<pattern> *` option of _robot_

## extend-rebot.extend-excludes {#extend-rebot-extend-excludes}

Type: `list[str | StringExpression] | None`

Appends entries to the --exclude option.

Select test cases not to run by tag. These tests are
not run even if included with --include. Tags are
matched using same rules as with --include.

Examples:

```toml
extend-excludes = ["smoke", "wip*"]
```

corresponds to the `-e --exclude tag *` option of _robot_

## extend-rebot.extend-expand-keywords {#extend-rebot-extend-expand-keywords}

Type: `list[str | NamePattern | TagPattern] | None`

Appends entries to the --expandkeywords option.

Matching keywords will be automatically expanded in
the log file. Matching against keyword name or tags
work using same rules as with --removekeywords.

Examples:

```toml
extend-expand-keywords = ["name:BuiltIn.Log", "tag:expand"]
```

corresponds to the `--expandkeywords name:<pattern>|tag:<pattern> *` option of _robot_

## extend-rebot.extend-flatten-keywords {#extend-rebot-extend-flatten-keywords}

Type: `list[str | Literal['for', 'while', 'iteration'] | NamePattern | TagPattern] | None`

Appends entries to the --flattenkeywords option.

Flattens matching keywords in the generated log file.
Matching keywords get all log messages from their
child keywords and children are discarded otherwise.

**for:** flatten FOR loops fully

**while:** flatten WHILE loops fully

**iteration:** flatten FOR/WHILE loop iterations

**foritem:** deprecated alias for `iteration`

**name:\<pattern>:** flatten matched keywords using same
matching rules as with
`--removekeywords name:<pattern>`

**tag:\<pattern>:** flatten matched keywords using same
matching rules as with
`--removekeywords tag:<pattern>`

Examples:

```toml
extend-flatten-keywords = ["for", "name:Lib.HugeKw", "tag:flatten"]
```

corresponds to the `--flattenkeywords for|while|iteration|name:<pattern>|tag:<pattern> *` option of _robot_

## extend-rebot.extend-includes {#extend-rebot-extend-includes}

Type: `list[str | StringExpression] | None`

Appends entries to the --include option.

Select tests by tag. Similarly as name with --test,
tag is case and space insensitive and it is possible
to use patterns with `*`, `?` and `[]` as wildcards.
Tags and patterns can also be combined together with
`AND`, `OR`, and `NOT` operators.

Examples:

```toml
# match tests tagged "foo" or "bar*"
extend-includes = ["foo", "bar*"]
```

```toml
# tests with both "foo" and "bar*" tags
extend-includes = ["foo AND bar*"]
```

corresponds to the `-i --include tag *` option of _robot_

## extend-rebot.extend-metadata {#extend-rebot-extend-metadata}

Type: `dict[str, str | StringExpression] | None`

Appends entries to the --metadata option.

Set metadata of the top level suite. Value can
contain formatting and be read from a file similarly
as --doc. Example: --metadata Version:1.2

Examples:

```toml
[extend-metadata]
Version = "1.2"
# value can be read from a file (same rules as --doc)
ReleaseNotes = "release_notes.txt"
```

corresponds to the `-M --metadata name:value *` option of _robot_

## extend-rebot.extend-parse-include {#extend-rebot-extend-parse-include}

Type: `list[str | StringExpression] | None`

Appends entries to the --parseinclude option.

Parse only files matching `pattern`. It can be:
- a file name or pattern like `example.robot` or
`*.robot` to parse all files matching that name,
- a file path like `path/to/example.robot`, or
- a directory path like `path/to/example` to parse
all files in that directory, recursively.

Examples:

```toml
extend-parse-include = ["*.robot", "tests/**/*.robot"]
```

corresponds to the `-I --parseinclude pattern *` option of _robot_

## extend-rebot.extend-pre-rebot-modifiers {#extend-rebot-extend-pre-rebot-modifiers}

Type: `dict[str, list[str | StringExpression]] | None`

Appends entries to the --prerebotmodifier option.

Class to programmatically modify the result
model before creating reports and logs. Accepts
arguments the same way as with --listener.

Examples:

```toml
[extend-pre-rebot-modifiers]
"path/to/Modifier.py" = ["arg1"]
```

corresponds to the `--prerebotmodifier modifier *` option of _robot_

## extend-rebot.extend-python-path {#extend-rebot-extend-python-path}

Type: `list[str | StringExpression] | None`

Appends entries to the --pythonpath option.

Additional locations (directories, ZIPs) where to
search libraries and other extensions when they are
imported. Multiple paths can be given by separating
them with a colon (`:`) or by using this option
several times. Given path can also be a glob pattern
matching multiple paths.

Examples:

```toml
extend-python-path = ["libs/", "/opt/libs", "libraries.zip"]
```

corresponds to the `-P --pythonpath path *` option of _robot_

## extend-rebot.extend-remove-keywords {#extend-rebot-extend-remove-keywords}

Type: `list[str | Literal['all', 'passed', 'for', 'wuks'] | NamePattern | TagPattern] | None`

Appends entries to the --removekeywords option.

Remove keyword data from the generated log file.
Keywords containing warnings are not removed except
in the `all` mode.

**all:** remove data from all keywords

**passed:** remove data only from keywords in passed
test cases and suites

**for:** remove passed iterations from FOR loops

**while:** remove passed iterations from WHILE loops

**wuks:** remove all but the last failing keyword
inside `BuiltIn.Wait Until Keyword Succeeds`

**name:\<pattern>:** remove data from keywords that match
the given pattern. The pattern is matched
against the full name of the keyword (e.g.
'MyLib.Keyword', 'resource.Second Keyword'),
is case, space, and underscore insensitive,
and may contain `*`, `?` and `[]` wildcards.



**tag:\<pattern>:** remove data from keywords that match
the given pattern. Tags are case and space
insensitive and patterns can contain `*`,
`?` and `[]` wildcards. Tags and patterns
can also be combined together with `AND`,
`OR`, and `NOT` operators.

Examples:

```toml
# match by keyword name
extend-remove-keywords = ["name:Lib.HugeKw", "name:myresource.*"]
```

```toml
# match by tag pattern (same rules as --include)
extend-remove-keywords = ["foo", "foo AND bar*"]
```

corresponds to the `--removekeywords all|passed|for|wuks|name:<pattern>|tag:<pattern> *` option of _robot_

## extend-rebot.extend-set-tag {#extend-rebot-extend-set-tag}

Type: `list[str | StringExpression] | None`

Appends entries to the --settag option.

Sets given tag(s) to all executed tests.

Examples:

```toml
extend-set-tag = ["my-suite-tag", "ci"]
```

corresponds to the `-G --settag tag *` option of _robot_

## extend-rebot.extend-suites {#extend-rebot-extend-suites}

Type: `list[str | StringExpression] | None`

Appends entries to the --suite option.

Select suites by name. When this option is used with
--test, --include or --exclude, only tests in
matching suites and also matching other filtering
criteria are selected. Name can be a simple pattern
similarly as with --test and it can contain parent
name separated with a dot. For example, `-s X.Y`
selects suite `Y` only if its parent is `X`.

Examples:

```toml
# match a suite by name or by parent.child path
extend-suites = ["MySuite", "Tests.SubSuite"]
```

corresponds to the `-s --suite name *` option of _robot_

## extend-rebot.extend-tag-doc {#extend-rebot-extend-tag-doc}

Type: `dict[str, str | StringExpression] | None`

Appends entries to the --tagdoc option.

Add documentation to tags matching the given
pattern. Documentation is shown in `Test Details` and
also as a tooltip in `Statistics by Tag`. Pattern can
use `*`, `?` and `[]` as wildcards like --test.

Examples:

```toml
[extend-tag-doc]
mytag = "Example"
"owner-*" = "Original author"
```

corresponds to the `--tagdoc pattern:doc *` option of _robot_

## extend-rebot.extend-tag-stat-combine {#extend-rebot-extend-tag-stat-combine}

Type: `list[str | dict[str, str]] | None`

Appends entries to the --tagstatcombine option.

Create combined statistics based on tags.
These statistics are added into `Statistics by Tag`.
If the optional `name` is not given, name of the
combined tag is got from the specified tags. Tags are
matched using the same rules as with --include.

Examples:

```toml
extend-tag-stat-combine = ["requirement-*", { "tag1 AND tag2" = "My_name" }]
```

corresponds to the `--tagstatcombine tags:name *` option of _robot_

## extend-rebot.extend-tag-stat-exclude {#extend-rebot-extend-tag-stat-exclude}

Type: `list[str | StringExpression] | None`

Appends entries to the --tagstatexclude option.

Exclude matching tags from `Statistics by Tag`.
This option can be used with --tagstatinclude
similarly as --exclude is used with --include.

Examples:

```toml
extend-tag-stat-exclude = ["bug-*"]
```

corresponds to the `--tagstatexclude tag *` option of _robot_

## extend-rebot.extend-tag-stat-include {#extend-rebot-extend-tag-stat-include}

Type: `list[str | StringExpression] | None`

Appends entries to the --tagstatinclude option.

Include only matching tags in `Statistics by Tag`
in log and report. By default all tags are shown.
Given tag can be a pattern like with --include.

Examples:

```toml
extend-tag-stat-include = ["owner-*", "feature-*"]
```

corresponds to the `--tagstatinclude tag *` option of _robot_

## extend-rebot.extend-tag-stat-link {#extend-rebot-extend-tag-stat-link}

Type: `dict[str, str | StringExpression] | None`

Appends entries to the --tagstatlink option.

Add external links into `Statistics by
Tag`. Pattern can use `*`, `?` and `[]` as wildcards
like --test. Characters matching to `*` and `?`
wildcards can be used in link and title with syntax
%N, where N is index of the match (starting from 1).

Examples:

```toml
[extend-tag-stat-link]
mytag = "http://my.domain:Title"
"bug-*" = "http://url/id=%1:Issue Tracker"
```

corresponds to the `--tagstatlink pattern:link:title *` option of _robot_

## extend-rebot.extend-tasks {#extend-rebot-extend-tasks}

Type: `list[str | StringExpression] | None`

Appends entries to the --task option.

Alias to --test. Especially applicable with --rpa.

Examples:

```toml
extend-tasks = ["My Task", "Smoke*"]
```

corresponds to the `--task name *` option of _robot_

## extend-rebot.extend-tests {#extend-rebot-extend-tests}

Type: `list[str | StringExpression] | None`

Appends entries to the --test option.

Select tests by name or by long name containing also
parent suite name like `Parent.Test`. Name is case
and space insensitive and it can also be a simple
pattern where `*` matches anything, `?` matches any
single character, and `[chars]` matches one character
in brackets.

Examples:

```toml
extend-tests = ["My Test", "Smoke*"]
```

corresponds to the `-t --test name *` option of _robot_

## extend-rebot.flatten-keywords {#extend-rebot-flatten-keywords}

Type: `list[str | Literal['for', 'while', 'iteration'] | NamePattern | TagPattern] | None`

Flattens matching keywords in the generated log file.
Matching keywords get all log messages from their
child keywords and children are discarded otherwise.

**for:** flatten FOR loops fully

**while:** flatten WHILE loops fully

**iteration:** flatten FOR/WHILE loop iterations

**foritem:** deprecated alias for `iteration`

**name:\<pattern>:** flatten matched keywords using same
matching rules as with
`--removekeywords name:<pattern>`

**tag:\<pattern>:** flatten matched keywords using same
matching rules as with
`--removekeywords tag:<pattern>`

Examples:

```toml
flatten-keywords = ["for", "name:Lib.HugeKw", "tag:flatten"]
```

corresponds to the `--flattenkeywords for|while|iteration|name:<pattern>|tag:<pattern> *` option of _robot_

## extend-rebot.includes {#extend-rebot-includes}

Type: `list[str | StringExpression] | None`

Select tests by tag. Similarly as name with --test,
tag is case and space insensitive and it is possible
to use patterns with `*`, `?` and `[]` as wildcards.
Tags and patterns can also be combined together with
`AND`, `OR`, and `NOT` operators.

Examples:

```toml
# match tests tagged "foo" or "bar*"
includes = ["foo", "bar*"]
```

```toml
# tests with both "foo" and "bar*" tags
includes = ["foo AND bar*"]
```

corresponds to the `-i --include tag *` option of _robot_

## extend-rebot.legacy-output {#extend-rebot-legacy-output}

Type: `bool | Flag | None`

Create XML output file in format compatible with
Robot Framework 6.x and earlier.

Examples:

```toml
legacy-output = true
```

corresponds to the `--legacyoutput` option of _robot_

## extend-rebot.log {#extend-rebot-log}

Type: `str | StringExpression | None`

HTML log file. Can be disabled by giving a special
value `NONE`. Default: log.html

Examples:

```toml
log = "mylog.html"
```

```toml
# disable log file generation
log = "NONE"
```

corresponds to the `-l --log file` option of _robot_

## extend-rebot.log-level {#extend-rebot-log-level}

Type: `str | StringExpression | None`

Threshold for selecting messages. Available levels:
TRACE (default), DEBUG, INFO, WARN, NONE (no msgs).
Use syntax `LOGLEVEL:DEFAULT` to define the default
visible log level in log files.

Examples:

```toml
log-level = "DEBUG"
```

```toml
# explicit visible level (default: INFO)
log-level = "DEBUG:INFO"
```

corresponds to the `-L --loglevel level` option of _rebot_

## extend-rebot.log-title {#extend-rebot-log-title}

Type: `str | StringExpression | None`

Title for the generated log file. The default title
is `<SuiteName> Log`.

Examples:

```toml
log-title = "My Project Log"
```

corresponds to the `--logtitle title` option of _robot_

## extend-rebot.merge {#extend-rebot-merge}

Type: `bool | Flag | None`

When combining results, merge outputs together
instead of putting them under a new top level suite.

**Example:** rebot --merge orig.xml rerun.xml

Examples:

```toml
merge = true
```

corresponds to the `-R --merge` option of _rebot_

## extend-rebot.metadata {#extend-rebot-metadata}

Type: `dict[str, str | StringExpression] | None`

Set metadata of the top level suite. Value can
contain formatting and be read from a file similarly
as --doc. Example: --metadata Version:1.2

Examples:

```toml
[metadata]
Version = "1.2"
# value can be read from a file (same rules as --doc)
ReleaseNotes = "release_notes.txt"
```

corresponds to the `-M --metadata name:value *` option of _robot_

## extend-rebot.name {#extend-rebot-name}

Type: `str | StringExpression | None`

Set the name of the top level suite. By default the
name is created based on the executed file or
directory.

Examples:

```toml
name = "My Project"
```

corresponds to the `-N --name name` option of _robot_

## extend-rebot.no-status-rc {#extend-rebot-no-status-rc}

Type: `bool | Flag | None`

Sets the return code to zero regardless of failures
in test cases. Error codes are returned normally.

Examples:

```toml
# always exit 0 regardless of failed tests
no-status-rc = true
```

corresponds to the `--nostatusrc` option of _robot_

## extend-rebot.output {#extend-rebot-output}

Type: `str | StringExpression | None`

XML output file. Not created unless this option is
specified. Given path, similarly as paths given to
--log, --report and --xunit, is relative to
--outputdir unless given as an absolute path.

Examples:

```toml
output = "output.xml"
```

corresponds to the `-o --output file` option of _rebot_

## extend-rebot.output-dir {#extend-rebot-output-dir}

Type: `str | StringExpression | None`

Where to create output files. The default is the
directory where tests are run from and the given path
is considered relative to that unless it is absolute.

Examples:

```toml
output-dir = "results"
```

corresponds to the `-d --outputdir dir` option of _robot_

## extend-rebot.parse-include {#extend-rebot-parse-include}

Type: `list[str | StringExpression] | None`

Parse only files matching `pattern`. It can be:
- a file name or pattern like `example.robot` or
`*.robot` to parse all files matching that name,
- a file path like `path/to/example.robot`, or
- a directory path like `path/to/example` to parse
all files in that directory, recursively.

Examples:

```toml
parse-include = ["*.robot", "tests/**/*.robot"]
```

corresponds to the `-I --parseinclude pattern *` option of _robot_

## extend-rebot.pre-rebot-modifiers {#extend-rebot-pre-rebot-modifiers}

Type: `dict[str, list[str | StringExpression]] | None`

Class to programmatically modify the result
model before creating reports and logs. Accepts
arguments the same way as with --listener.

Examples:

```toml
[pre-rebot-modifiers]
"path/to/Modifier.py" = ["arg1"]
```

corresponds to the `--prerebotmodifier modifier *` option of _robot_

## extend-rebot.process-empty-suite {#extend-rebot-process-empty-suite}

Type: `bool | Flag | None`

Processes output also if the top level suite is
empty. Useful e.g. with --include/--exclude when it
is not an error that there are no matches.

Examples:

```toml
process-empty-suite = true
```

corresponds to the `--processemptysuite` option of _rebot_

## extend-rebot.python-path {#extend-rebot-python-path}

Type: `list[str | StringExpression] | None`

Additional locations (directories, ZIPs) where to
search libraries and other extensions when they are
imported. Multiple paths can be given by separating
them with a colon (`:`) or by using this option
several times. Given path can also be a glob pattern
matching multiple paths.

Examples:

```toml
python-path = ["libs/", "/opt/libs", "libraries.zip"]
```

corresponds to the `-P --pythonpath path *` option of _robot_

## extend-rebot.quiet {#extend-rebot-quiet}

Type: `bool | Flag | None`

Shortcut for `--console quiet`.

Examples:

```toml
quiet = true
```

corresponds to the `--quiet` option of _rebot_

## extend-rebot.remove-keywords {#extend-rebot-remove-keywords}

Type: `list[str | Literal['all', 'passed', 'for', 'wuks'] | NamePattern | TagPattern] | None`

Remove keyword data from the generated log file.
Keywords containing warnings are not removed except
in the `all` mode.

**all:** remove data from all keywords

**passed:** remove data only from keywords in passed
test cases and suites

**for:** remove passed iterations from FOR loops

**while:** remove passed iterations from WHILE loops

**wuks:** remove all but the last failing keyword
inside `BuiltIn.Wait Until Keyword Succeeds`

**name:\<pattern>:** remove data from keywords that match
the given pattern. The pattern is matched
against the full name of the keyword (e.g.
'MyLib.Keyword', 'resource.Second Keyword'),
is case, space, and underscore insensitive,
and may contain `*`, `?` and `[]` wildcards.



**tag:\<pattern>:** remove data from keywords that match
the given pattern. Tags are case and space
insensitive and patterns can contain `*`,
`?` and `[]` wildcards. Tags and patterns
can also be combined together with `AND`,
`OR`, and `NOT` operators.

Examples:

```toml
# match by keyword name
remove-keywords = ["name:Lib.HugeKw", "name:myresource.*"]
```

```toml
# match by tag pattern (same rules as --include)
remove-keywords = ["foo", "foo AND bar*"]
```

corresponds to the `--removekeywords all|passed|for|wuks|name:<pattern>|tag:<pattern> *` option of _robot_

## extend-rebot.report {#extend-rebot-report}

Type: `str | StringExpression | None`

HTML report file. Can be disabled with `NONE`
similarly as --log. Default: report.html

Examples:

```toml
report = "report.html"
```

corresponds to the `-r --report file` option of _robot_

## extend-rebot.report-background {#extend-rebot-report-background}

Type: `str | StringExpression | None`

Background colors to use in the report file.
Given in format `passed:failed:skipped` where the
`:skipped` part can be omitted. Both color names and
codes work.

Examples:

```toml
# pass:fail:skip colours
report-background = "green:red:yellow"
```

```toml
# pass:fail (skip uses the fail colour)
report-background = "#00E:#E00"
```

corresponds to the `--reportbackground colors` option of _robot_

## extend-rebot.report-title {#extend-rebot-report-title}

Type: `str | StringExpression | None`

Title for the generated report file. The default
title is `<SuiteName> Report`.

Examples:

```toml
report-title = "My Project Report"
```

corresponds to the `--reporttitle title` option of _robot_

## extend-rebot.rpa {#extend-rebot-rpa}

Type: `bool | Flag | None`

Turn on the generic automation mode. Mainly affects
terminology so that "test" is replaced with "task"
in logs and reports. By default the mode is got
from test/task header in data files.

Examples:

```toml
rpa = true
```

corresponds to the `--rpa` option of _robot_

## extend-rebot.set-tag {#extend-rebot-set-tag}

Type: `list[str | StringExpression] | None`

Sets given tag(s) to all executed tests.

Examples:

```toml
set-tag = ["my-suite-tag", "ci"]
```

corresponds to the `-G --settag tag *` option of _robot_

## extend-rebot.split-log {#extend-rebot-split-log}

Type: `bool | Flag | None`

Split the log file into smaller pieces that open in
browsers transparently.

Examples:

```toml
split-log = true
```

corresponds to the `--splitlog` option of _robot_

## extend-rebot.start-time {#extend-rebot-start-time}

Type: `str | StringExpression | None`

Set execution start time. Timestamp must be given in
format `2007-10-01 15:12:42.268` where all separators
are optional (e.g. `20071001151242268` is ok too) and
parts from milliseconds to hours can be omitted if
they are zero (e.g. `2007-10-01`). This can be used
to override start time of a single suite or to set
start time for a combined suite, which would
otherwise be `N/A`.

Examples:

```toml
start-time = "2024-12-15 14:30:00.000"
```

corresponds to the `--starttime timestamp` option of _rebot_

## extend-rebot.suite-stat-level {#extend-rebot-suite-stat-level}

Type: `int | None`

How many levels to show in `Statistics by Suite`
in log and report. By default all suite levels are
shown. Example:  --suitestatlevel 3

Examples:

```toml
suite-stat-level = 2
```

corresponds to the `--suitestatlevel level` option of _robot_

## extend-rebot.suites {#extend-rebot-suites}

Type: `list[str | StringExpression] | None`

Select suites by name. When this option is used with
--test, --include or --exclude, only tests in
matching suites and also matching other filtering
criteria are selected. Name can be a simple pattern
similarly as with --test and it can contain parent
name separated with a dot. For example, `-s X.Y`
selects suite `Y` only if its parent is `X`.

Examples:

```toml
# match a suite by name or by parent.child path
suites = ["MySuite", "Tests.SubSuite"]
```

corresponds to the `-s --suite name *` option of _robot_

## extend-rebot.tag-doc {#extend-rebot-tag-doc}

Type: `dict[str, str | StringExpression] | None`

Add documentation to tags matching the given
pattern. Documentation is shown in `Test Details` and
also as a tooltip in `Statistics by Tag`. Pattern can
use `*`, `?` and `[]` as wildcards like --test.

Examples:

```toml
[tag-doc]
mytag = "Example"
"owner-*" = "Original author"
```

corresponds to the `--tagdoc pattern:doc *` option of _robot_

## extend-rebot.tag-stat-combine {#extend-rebot-tag-stat-combine}

Type: `list[str | dict[str, str]] | None`

Create combined statistics based on tags.
These statistics are added into `Statistics by Tag`.
If the optional `name` is not given, name of the
combined tag is got from the specified tags. Tags are
matched using the same rules as with --include.

Examples:

```toml
tag-stat-combine = ["requirement-*", { "tag1 AND tag2" = "My_name" }]
```

corresponds to the `--tagstatcombine tags:name *` option of _robot_

## extend-rebot.tag-stat-exclude {#extend-rebot-tag-stat-exclude}

Type: `list[str | StringExpression] | None`

Exclude matching tags from `Statistics by Tag`.
This option can be used with --tagstatinclude
similarly as --exclude is used with --include.

Examples:

```toml
tag-stat-exclude = ["bug-*"]
```

corresponds to the `--tagstatexclude tag *` option of _robot_

## extend-rebot.tag-stat-include {#extend-rebot-tag-stat-include}

Type: `list[str | StringExpression] | None`

Include only matching tags in `Statistics by Tag`
in log and report. By default all tags are shown.
Given tag can be a pattern like with --include.

Examples:

```toml
tag-stat-include = ["owner-*", "feature-*"]
```

corresponds to the `--tagstatinclude tag *` option of _robot_

## extend-rebot.tag-stat-link {#extend-rebot-tag-stat-link}

Type: `dict[str, str | StringExpression] | None`

Add external links into `Statistics by
Tag`. Pattern can use `*`, `?` and `[]` as wildcards
like --test. Characters matching to `*` and `?`
wildcards can be used in link and title with syntax
%N, where N is index of the match (starting from 1).

Examples:

```toml
[tag-stat-link]
mytag = "http://my.domain:Title"
"bug-*" = "http://url/id=%1:Issue Tracker"
```

corresponds to the `--tagstatlink pattern:link:title *` option of _robot_

## extend-rebot.tasks {#extend-rebot-tasks}

Type: `list[str | StringExpression] | None`

Alias to --test. Especially applicable with --rpa.

Examples:

```toml
tasks = ["My Task", "Smoke*"]
```

corresponds to the `--task name *` option of _robot_

## extend-rebot.tests {#extend-rebot-tests}

Type: `list[str | StringExpression] | None`

Select tests by name or by long name containing also
parent suite name like `Parent.Test`. Name is case
and space insensitive and it can also be a simple
pattern where `*` matches anything, `?` matches any
single character, and `[chars]` matches one character
in brackets.

Examples:

```toml
tests = ["My Test", "Smoke*"]
```

corresponds to the `-t --test name *` option of _robot_

## extend-rebot.timestamp-outputs {#extend-rebot-timestamp-outputs}

Type: `bool | Flag | None`

When this option is used, timestamp in a format
`YYYYMMDD-hhmmss` is added to all generated output
files between their basename and extension. For
example `-T -o output.xml -r report.html -l none`
creates files like `output-20070503-154410.xml` and
`report-20070503-154410.html`.

Examples:

```toml
timestamp-outputs = true
```

corresponds to the `-T --timestampoutputs` option of _robot_

## extend-rebot.xunit {#extend-rebot-xunit}

Type: `str | StringExpression | None`

xUnit compatible result file. Not created unless this
option is specified.

Examples:

```toml
xunit = "xunit.xml"
```

corresponds to the `-x --xunit file` option of _robot_

## extend-remove-keywords {#extend-remove-keywords}

Type: `list[str | Literal['all', 'passed', 'for', 'wuks'] | NamePattern | TagPattern] | None`

Appends entries to the --removekeywords option.

Remove keyword data from the generated log file.
Keywords containing warnings are not removed except
in the `all` mode.

**all:** remove data from all keywords

**passed:** remove data only from keywords in passed
test cases and suites

**for:** remove passed iterations from FOR loops

**while:** remove passed iterations from WHILE loops

**wuks:** remove all but the last failing keyword
inside `BuiltIn.Wait Until Keyword Succeeds`

**name:\<pattern>:** remove data from keywords that match
the given pattern. The pattern is matched
against the full name of the keyword (e.g.
'MyLib.Keyword', 'resource.Second Keyword'),
is case, space, and underscore insensitive,
and may contain `*`, `?` and `[]` wildcards.



**tag:\<pattern>:** remove data from keywords that match
the given pattern. Tags are case and space
insensitive and patterns can contain `*`,
`?` and `[]` wildcards. Tags and patterns
can also be combined together with `AND`,
`OR`, and `NOT` operators.

Examples:

```toml
# match by keyword name
extend-remove-keywords = ["name:Lib.HugeKw", "name:myresource.*"]
```

```toml
# match by tag pattern (same rules as --include)
extend-remove-keywords = ["foo", "foo AND bar*"]
```

corresponds to the `--removekeywords all|passed|for|wuks|name:<pattern>|tag:<pattern> *` option of _robot_

## extend-set-tag {#extend-set-tag}

Type: `list[str | StringExpression] | None`

Appends entries to the --settag option.

Sets given tag(s) to all executed tests.

Examples:

```toml
extend-set-tag = ["my-suite-tag", "ci"]
```

corresponds to the `-G --settag tag *` option of _robot_

## extend-skip {#extend-skip}

Type: `list[str | StringExpression] | None`

Appends entries to the --skip option.

Tests having given tag will be skipped. Tag can be
a pattern.

Examples:

```toml
extend-skip = ["bug-*", "wip"]
```

corresponds to the `--skip tag *` option of _robot_

## extend-skip-on-failure {#extend-skip-on-failure}

Type: `list[str | StringExpression] | None`

Appends entries to the --skiponfailure option.

Tests having given tag will be skipped if they fail.
Tag can be a pattern

Examples:

```toml
extend-skip-on-failure = ["unstable"]
```

corresponds to the `--skiponfailure tag *` option of _robot_

## extend-suites {#extend-suites}

Type: `list[str | StringExpression] | None`

Appends entries to the --suite option.

Select suites by name. When this option is used with
--test, --include or --exclude, only tests in
matching suites and also matching other filtering
criteria are selected. Name can be a simple pattern
similarly as with --test and it can contain parent
name separated with a dot. For example, `-s X.Y`
selects suite `Y` only if its parent is `X`.

Examples:

```toml
# match a suite by name or by parent.child path
extend-suites = ["MySuite", "Tests.SubSuite"]
```

corresponds to the `-s --suite name *` option of _robot_

## extend-tag-doc {#extend-tag-doc}

Type: `dict[str, str | StringExpression] | None`

Appends entries to the --tagdoc option.

Add documentation to tags matching the given
pattern. Documentation is shown in `Test Details` and
also as a tooltip in `Statistics by Tag`. Pattern can
use `*`, `?` and `[]` as wildcards like --test.

Examples:

```toml
[extend-tag-doc]
mytag = "Example"
"owner-*" = "Original author"
```

corresponds to the `--tagdoc pattern:doc *` option of _robot_

## extend-tag-stat-combine {#extend-tag-stat-combine}

Type: `list[str | dict[str, str]] | None`

Appends entries to the --tagstatcombine option.

Create combined statistics based on tags.
These statistics are added into `Statistics by Tag`.
If the optional `name` is not given, name of the
combined tag is got from the specified tags. Tags are
matched using the same rules as with --include.

Examples:

```toml
extend-tag-stat-combine = ["requirement-*", { "tag1 AND tag2" = "My_name" }]
```

corresponds to the `--tagstatcombine tags:name *` option of _robot_

## extend-tag-stat-exclude {#extend-tag-stat-exclude}

Type: `list[str | StringExpression] | None`

Appends entries to the --tagstatexclude option.

Exclude matching tags from `Statistics by Tag`.
This option can be used with --tagstatinclude
similarly as --exclude is used with --include.

Examples:

```toml
extend-tag-stat-exclude = ["bug-*"]
```

corresponds to the `--tagstatexclude tag *` option of _robot_

## extend-tag-stat-include {#extend-tag-stat-include}

Type: `list[str | StringExpression] | None`

Appends entries to the --tagstatinclude option.

Include only matching tags in `Statistics by Tag`
in log and report. By default all tags are shown.
Given tag can be a pattern like with --include.

Examples:

```toml
extend-tag-stat-include = ["owner-*", "feature-*"]
```

corresponds to the `--tagstatinclude tag *` option of _robot_

## extend-tag-stat-link {#extend-tag-stat-link}

Type: `dict[str, str | StringExpression] | None`

Appends entries to the --tagstatlink option.

Add external links into `Statistics by
Tag`. Pattern can use `*`, `?` and `[]` as wildcards
like --test. Characters matching to `*` and `?`
wildcards can be used in link and title with syntax
%N, where N is index of the match (starting from 1).

Examples:

```toml
[extend-tag-stat-link]
mytag = "http://my.domain:Title"
"bug-*" = "http://url/id=%1:Issue Tracker"
```

corresponds to the `--tagstatlink pattern:link:title *` option of _robot_

## extend-tasks {#extend-tasks}

Type: `list[str | StringExpression] | None`

Appends entries to the --task option.

Alias to --test. Especially applicable with --rpa.

Examples:

```toml
extend-tasks = ["My Task", "Smoke*"]
```

corresponds to the `--task name *` option of _robot_

## extend-testdoc {#extend-testdoc}

Type: `TestDocProfile | None`

Changes the `[testdoc]` options that come before it, from an earlier
configuration file or before a profile: a setting given here
replaces the one of `[testdoc]`, and an `extend-` setting adds to it.

Examples:
```toml
[extend-testdoc]
title = "My tests"
```

## extend-testdoc.doc {#extend-testdoc-doc}

Type: `str | StringExpression | None`

Override the documentation of the top level suite.

Examples:

```toml
doc = "Very *good* example"
```

```toml
# read documentation from a file
doc = "doc_from_file.txt"
```

corresponds to the `-D --doc document` option of _testdoc_

## extend-testdoc.excludes {#extend-testdoc-excludes}

Type: `list[str | StringExpression] | None`

Exclude tests by tags.

Examples:

```toml
excludes = ["smoke", "wip*"]
```

corresponds to the `-e --exclude tag *` option of _testdoc_

## extend-testdoc.extend-excludes {#extend-testdoc-extend-excludes}

Type: `list[str | StringExpression] | None`

Appends entries to the --exclude option.

Exclude tests by tags.

Examples:

```toml
extend-excludes = ["smoke", "wip*"]
```

corresponds to the `-e --exclude tag *` option of _testdoc_

## extend-testdoc.extend-includes {#extend-testdoc-extend-includes}

Type: `list[str | StringExpression] | None`

Appends entries to the --include option.

Include tests by tags.

Examples:

```toml
# match tests tagged "foo" or "bar*"
extend-includes = ["foo", "bar*"]
```

```toml
# tests with both "foo" and "bar*" tags
extend-includes = ["foo AND bar*"]
```

corresponds to the `-i --include tag *` option of _testdoc_

## extend-testdoc.extend-metadata {#extend-testdoc-extend-metadata}

Type: `dict[str, str | StringExpression] | None`

Appends entries to the --metadata option.

Set/override metadata of the top level suite.

Examples:

```toml
[extend-metadata]
Version = "1.2"
# value can be read from a file (same rules as --doc)
ReleaseNotes = "release_notes.txt"
```

corresponds to the `-M --metadata name:value *` option of _testdoc_

## extend-testdoc.extend-set-tag {#extend-testdoc-extend-set-tag}

Type: `list[str | StringExpression] | None`

Appends entries to the --settag option.

Set given tag(s) to all test cases.

Examples:

```toml
extend-set-tag = ["my-suite-tag", "ci"]
```

corresponds to the `-G --settag tag *` option of _testdoc_

## extend-testdoc.extend-suites {#extend-testdoc-extend-suites}

Type: `list[str | StringExpression] | None`

Appends entries to the --suite option.

Include suites by name.

Examples:

```toml
# match a suite by name or by parent.child path
extend-suites = ["MySuite", "Tests.SubSuite"]
```

corresponds to the `-s --suite name *` option of _testdoc_

## extend-testdoc.extend-tests {#extend-testdoc-extend-tests}

Type: `list[str | StringExpression] | None`

Appends entries to the --test option.

Include tests by name.

Examples:

```toml
extend-tests = ["My Test", "Smoke*"]
```

corresponds to the `-t --test name *` option of _testdoc_

## extend-testdoc.includes {#extend-testdoc-includes}

Type: `list[str | StringExpression] | None`

Include tests by tags.

Examples:

```toml
# match tests tagged "foo" or "bar*"
includes = ["foo", "bar*"]
```

```toml
# tests with both "foo" and "bar*" tags
includes = ["foo AND bar*"]
```

corresponds to the `-i --include tag *` option of _testdoc_

## extend-testdoc.metadata {#extend-testdoc-metadata}

Type: `dict[str, str | StringExpression] | None`

Set/override metadata of the top level suite.

Examples:

```toml
[metadata]
Version = "1.2"
# value can be read from a file (same rules as --doc)
ReleaseNotes = "release_notes.txt"
```

corresponds to the `-M --metadata name:value *` option of _testdoc_

## extend-testdoc.name {#extend-testdoc-name}

Type: `str | StringExpression | None`

Override the name of the top level suite.

Examples:

```toml
name = "My Project"
```

corresponds to the `-N --name name` option of _testdoc_

## extend-testdoc.set-tag {#extend-testdoc-set-tag}

Type: `list[str | StringExpression] | None`

Set given tag(s) to all test cases.

Examples:

```toml
set-tag = ["my-suite-tag", "ci"]
```

corresponds to the `-G --settag tag *` option of _testdoc_

## extend-testdoc.suites {#extend-testdoc-suites}

Type: `list[str | StringExpression] | None`

Include suites by name.

Examples:

```toml
# match a suite by name or by parent.child path
suites = ["MySuite", "Tests.SubSuite"]
```

corresponds to the `-s --suite name *` option of _testdoc_

## extend-testdoc.tests {#extend-testdoc-tests}

Type: `list[str | StringExpression] | None`

Include tests by name.

Examples:

```toml
tests = ["My Test", "Smoke*"]
```

corresponds to the `-t --test name *` option of _testdoc_

## extend-testdoc.title {#extend-testdoc-title}

Type: `str | StringExpression | None`

Set the title of the generated documentation.
Underscores in the title are converted to spaces.
The default title is the name of the top level suite.

Examples:

```toml
title = "My Library"
```

corresponds to the `-T --title title` option of _testdoc_

## extend-tests {#extend-tests}

Type: `list[str | StringExpression] | None`

Appends entries to the --test option.

Select tests by name or by long name containing also
parent suite name like `Parent.Test`. Name is case
and space insensitive and it can also be a simple
pattern where `*` matches anything, `?` matches any
single character, and `[chars]` matches one character
in brackets.

Examples:

```toml
extend-tests = ["My Test", "Smoke*"]
```

corresponds to the `-t --test name *` option of _robot_

## extend-variable-files {#extend-variable-files}

Type: `list[str | StringExpression] | None`

Appends entries to the --variablefile option.

Python or YAML file file to read variables from.
Possible arguments to the variable file can be given
after the path using colon or semicolon as separator.

Examples:

```toml
extend-variable-files = ["path/vars.yaml", "environment.py:testing"]
```

corresponds to the `-V --variablefile path *` option of _robot_

## extend-variables {#extend-variables}

Type: `dict[str, str | StringExpression] | None`

Appends entries to the --variable option.

Set variables in the test data. Only scalar
variables with string value are supported and name is
given without `${}`. See --variablefile for a more
powerful variable setting mechanism.

Examples:

```toml
# sets ${name} to "Robot"
[extend-variables]
name = "Robot"
```

corresponds to the `-v --variable name:value *` option of _robot_

## extend-wrapper {#extend-wrapper}

Type: `list[str | StringExpression] | None`

Append extra entries to the `wrapper` command prefix.

Examples:
```toml
extend-wrapper = ["--some-flag"]
```

## extensions {#extensions}

Type: `str | StringExpression | None`

Parse only files with this extension when executing
a directory. Has no effect when running individual
files or when using resource files. If more than one
extension is needed, separate them with a colon.


Only `*.robot` files are parsed by default.

Examples:

```toml
extensions = "txt"
```

```toml
# parse multiple extensions (separator: colon)
extensions = "robot:txt"
```

corresponds to the `-F --extension value` option of _robot_

## flatten-keywords {#flatten-keywords}

Type: `list[str | Literal['for', 'while', 'iteration'] | NamePattern | TagPattern] | None`

Flattens matching keywords in the generated log file.
Matching keywords get all log messages from their
child keywords and children are discarded otherwise.

**for:** flatten FOR loops fully

**while:** flatten WHILE loops fully

**iteration:** flatten FOR/WHILE loop iterations

**foritem:** deprecated alias for `iteration`

**name:\<pattern>:** flatten matched keywords using same
matching rules as with
`--removekeywords name:<pattern>`

**tag:\<pattern>:** flatten matched keywords using same
matching rules as with
`--removekeywords tag:<pattern>`

Examples:

```toml
flatten-keywords = ["for", "name:Lib.HugeKw", "tag:flatten"]
```

corresponds to the `--flattenkeywords for|while|iteration|name:<pattern>|tag:<pattern> *` option of _robot_

## includes {#includes}

Type: `list[str | StringExpression] | None`

Select tests by tag. Similarly as name with --test,
tag is case and space insensitive and it is possible
to use patterns with `*`, `?` and `[]` as wildcards.
Tags and patterns can also be combined together with
`AND`, `OR`, and `NOT` operators.

Examples:

```toml
# match tests tagged "foo" or "bar*"
includes = ["foo", "bar*"]
```

```toml
# tests with both "foo" and "bar*" tags
includes = ["foo AND bar*"]
```

corresponds to the `-i --include tag *` option of _robot_

## languages {#languages}

Type: `list[str | StringExpression] | None`

Activate localization. `lang` can be a name or a code
of a built-in language, or a path or a module name of
a custom language file.

Examples:

```toml
languages = ["German", "Finnish"]
```

corresponds to the `--language lang *` option of _robot_

## legacy-output {#legacy-output}

Type: `bool | Flag | None`

Create XML output file in format compatible with
Robot Framework 6.x and earlier.

Examples:

```toml
legacy-output = true
```

corresponds to the `--legacyoutput` option of _robot_

## libdoc {#libdoc}

Type: `LibDocProfile | None`

Options to be passed to _libdoc_. Of the settings outside of this
table, _libdoc_ gets only `python-path`, and this table wins over it.

## libdoc.doc-format {#libdoc-doc-format}

Type: `Literal['ROBOT', 'MARKDOWN', 'HTML', 'TEXT', 'REST'] | None`

Specifies the source documentation format. Possible
values are Robot Framework's documentation format,
Markdown, HTML, plain text and reStructuredText.
The default value can be specified in library source
code and the initial default value is ROBOT. Markdown
support is new in RF 7.5.

Examples:

```toml
doc-format = "REST"
```

corresponds to the `-F --docformat ROBOT|MARKDOWN|HTML|TEXT|REST` option of _libdoc_

## libdoc.extend-python-path {#libdoc-extend-python-path}

Type: `list[str | StringExpression] | None`

Appends entries to the --pythonpath option.

Additional locations where to search for libraries
and resources.

Examples:

```toml
extend-python-path = ["libs/", "/opt/libs", "libraries.zip"]
```

corresponds to the `-P --pythonpath path *` option of _libdoc_

## libdoc.format {#libdoc-format}

Type: `Literal['HTML', 'XML', 'JSON', 'LIBSPEC', 'MARKDOWN'] | None`

Specifies whether to generate an HTML output for
humans, a machine readable spec file in XML or JSON
format, or a Markdown file. The LIBSPEC format means
XML spec with documentations converted to HTML. The
default format is got from the output file
extension. MARKDOWN is new in RF 7.5.

Examples:

```toml
format = "HTML"
```

corresponds to the `-f --format HTML|XML|JSON|LIBSPEC|MARKDOWN` option of _libdoc_

## libdoc.name {#libdoc-name}

Type: `str | StringExpression | None`

Sets the name of the documented library or resource.

Examples:

```toml
name = "My Project"
```

corresponds to the `-n --name name` option of _libdoc_

## libdoc.python-path {#libdoc-python-path}

Type: `list[str | StringExpression] | None`

Additional locations where to search for libraries
and resources.

Examples:

```toml
python-path = ["libs/", "/opt/libs", "libraries.zip"]
```

corresponds to the `-P --pythonpath path *` option of _libdoc_

## libdoc.quiet {#libdoc-quiet}

Type: `bool | Flag | None`

Do not print the path of the generated output file
to the console.

Examples:

```toml
quiet = true
```

corresponds to the `--quiet` option of _libdoc_

## libdoc.spec-doc-format {#libdoc-spec-doc-format}

Type: `Literal['RAW', 'HTML'] | None`

Specifies the documentation format used with XML and
JSON spec files. RAW means preserving the original
documentation format and HTML means converting
documentation to HTML. The default is RAW with XML
spec files and HTML with JSON specs and when using
the special LIBSPEC format. Not applicable with HTML
or MARKDOWN outputs.

Examples:

```toml
spec-doc-format = "HTML"
```

corresponds to the `-s --specdocformat RAW|HTML` option of _libdoc_

## libdoc.theme {#libdoc-theme}

Type: `Literal['DARK', 'LIGHT', 'NONE'] | None`

Use dark or light HTML theme. If this option is not
used, or the value is NONE, the theme is selected
based on the browser color scheme. New in RF 6.0.

Examples:

```toml
theme = "DARK"
```

corresponds to the `--theme DARK|LIGHT|NONE` option of _libdoc_

## listeners {#listeners}

Type: `dict[str, list[str | StringExpression]] | None`

Class or module for monitoring test execution.
Gets notifications e.g. when tests start and end.
Arguments to the listener class can be given after
the name using a colon or a semicolon as a separator.

Examples:

```toml
[listeners]
MyListener = []
"path/to/Listener.py" = ["arg1", "arg2"]
```

corresponds to the `--listener listener *` option of _robot_

## log {#log}

Type: `str | StringExpression | None`

HTML log file. Can be disabled by giving a special
value `NONE`. Default: log.html

Examples:

```toml
log = "mylog.html"
```

```toml
# disable log file generation
log = "NONE"
```

corresponds to the `-l --log file` option of _robot_

## log-level {#log-level}

Type: `str | StringExpression | None`

Threshold level for logging. Available levels: TRACE,
DEBUG, INFO (default), WARN, NONE (no logging). Use
syntax `LOGLEVEL:DEFAULT` to define the default
visible log level in log files.

Examples:

```toml
log-level = "DEBUG"
```

```toml
# explicit visible level (default: INFO)
log-level = "DEBUG:INFO"
```

corresponds to the `-L --loglevel level` option of _robot_

## log-title {#log-title}

Type: `str | StringExpression | None`

Title for the generated log file. The default title
is `<SuiteName> Log`.

Examples:

```toml
log-title = "My Project Log"
```

corresponds to the `--logtitle title` option of _robot_

## max-assign-length {#max-assign-length}

Type: `int | None`

Maximum number of characters to show in log
when variables are assigned. Zero or negative values
can be used to avoid showing assigned values at all.
Default is 200.

Examples:

```toml
max-assign-length = 200
```

corresponds to the `--maxassignlength characters` option of _robot_

## max-error-lines {#max-error-lines}

Type: `int | Literal['NONE'] | None`

Maximum number of error message lines to show in
report when tests fail. Default is 40, minimum is 10
and `NONE` can be used to show the full message.

Examples:

```toml
max-error-lines = 40
```

```toml
max-error-lines = "NONE"
```

corresponds to the `--maxerrorlines lines` option of _robot_

## metadata {#metadata}

Type: `dict[str, str | StringExpression] | None`

Set metadata of the top level suite. Value can
contain formatting and be read from a file similarly
as --doc. Example: --metadata Version:1.2

Examples:

```toml
[metadata]
Version = "1.2"
# value can be read from a file (same rules as --doc)
ReleaseNotes = "release_notes.txt"
```

corresponds to the `-M --metadata name:value *` option of _robot_

## name {#name}

Type: `str | StringExpression | None`

Set the name of the top level suite. By default the
name is created based on the executed file or
directory.

Examples:

```toml
name = "My Project"
```

corresponds to the `-N --name name` option of _robot_

## no-status-rc {#no-status-rc}

Type: `bool | Flag | None`

Sets the return code to zero regardless of failures
in test cases. Error codes are returned normally.

Examples:

```toml
# always exit 0 regardless of failed tests
no-status-rc = true
```

corresponds to the `--nostatusrc` option of _robot_

## output {#output}

Type: `str | StringExpression | None`

XML output file. Given path, similarly as paths given
to --log, --report, --xunit, and --debugfile, is
relative to --outputdir unless given as an absolute
path. Other output files are created based on XML
output files after the test execution and XML outputs
can also be further processed with Rebot tool. Can be
disabled by giving a special value `NONE`.

**Default:** output.xml

Examples:

```toml
output = "output.xml"
```

corresponds to the `-o --output file` option of _robot_

## output-dir {#output-dir}

Type: `str | StringExpression | None`

Where to create output files. The default is the
directory where tests are run from and the given path
is considered relative to that unless it is absolute.

Examples:

```toml
output-dir = "results"
```

corresponds to the `-d --outputdir dir` option of _robot_

## parse-include {#parse-include}

Type: `list[str | StringExpression] | None`

Parse only files matching `pattern`. It can be:
- a file name or pattern like `example.robot` or
`*.robot` to parse all files matching that name,
- a file path like `path/to/example.robot`, or
- a directory path like `path/to/example` to parse
all files in that directory, recursively.

Examples:

```toml
parse-include = ["*.robot", "tests/**/*.robot"]
```

corresponds to the `-I --parseinclude pattern *` option of _robot_

## parsers {#parsers}

Type: `dict[str, list[str | StringExpression]] | None`

Custom parser class or module. Parser classes accept
arguments the same way as with --listener.

Examples:

```toml
[parsers]
MyParser = []
"path/to/MyParser.py" = ["arg1", "arg2"]
```

corresponds to the `--parser parser *` option of _robot_

## paths {#paths}

Type: `str | list[str] | None`

Specifies the paths where robot/robotcode should discover tests.
If no paths are given at the command line this value is used.

Examples:
```toml
paths = ["tests"]
```

Corresponds to the `paths` argument of __robot__.

## pre-rebot-modifiers {#pre-rebot-modifiers}

Type: `dict[str, list[str | StringExpression]] | None`

Class to programmatically modify the result
model before creating reports and logs. Accepts
arguments the same way as with --listener.

Examples:

```toml
[pre-rebot-modifiers]
"path/to/Modifier.py" = ["arg1"]
```

corresponds to the `--prerebotmodifier modifier *` option of _robot_

## pre-run-modifiers {#pre-run-modifiers}

Type: `dict[str, list[str | StringExpression]] | None`

Class to programmatically modify the suite
structure before execution. Accepts arguments the
same way as with --listener.

Examples:

```toml
[pre-run-modifiers]
MyModifier = []
"path/to/Modifier.py" = ["arg1"]
```

corresponds to the `--prerunmodifier modifier *` option of _robot_

## profiles {#profiles}

Type: `dict[str, RobotProfile] | None`

Execution profiles: named sets of settings that are applied on top
of the other settings when the profile is selected, for example
with `robotcode -p ci`. In a later configuration file, such as
`.robot.toml`, `profiles` replaces all profiles of the earlier
files; `extend-profiles` adds to them.

Examples:
```toml
[profiles.ci]
description = "CI server"
output-dir = "results/ci"
```

## python-path {#python-path}

Type: `list[str | StringExpression] | None`

Additional locations (directories, ZIPs) where to
search libraries and other extensions when they are
imported. Multiple paths can be given by separating
them with a colon (`:`) or by using this option
several times. Given path can also be a glob pattern
matching multiple paths.

Examples:

```toml
python-path = ["libs/", "/opt/libs", "libraries.zip"]
```

corresponds to the `-P --pythonpath path *` option of _robot_

## quiet {#quiet}

Type: `bool | Flag | None`

Shortcut for `--console quiet`.

Examples:

```toml
quiet = true
```

corresponds to the `--quiet` option of _robot_

## randomize {#randomize}

Type: `str | Literal['all', 'suites', 'tests', 'none'] | None`

Randomizes the test execution order.

**all:** randomizes both suites and tests

**suites:** randomizes suites

**tests:** randomizes tests

**none:** no randomization (default)
Use syntax `VALUE:SEED` to give a custom random seed.
The seed must be an integer.

Examples:

```toml
randomize = "all"
```

```toml
# randomize tests with a fixed seed
randomize = "tests:1234"
```

corresponds to the `--randomize all|suites|tests|none` option of _robot_

## re-run-failed {#re-run-failed}

Type: `str | StringExpression | None`

Select failed tests from an earlier output file to be
re-executed. Equivalent to selecting same tests
individually using --test.

Examples:

```toml
re-run-failed = "output.xml"
```

corresponds to the `-R --rerunfailed output` option of _robot_

## re-run-failed-suites {#re-run-failed-suites}

Type: `str | StringExpression | None`

Select failed suites from an earlier output
file to be re-executed.

Examples:

```toml
re-run-failed-suites = "output.xml"
```

corresponds to the `-S --rerunfailedsuites output` option of _robot_

## rebot {#rebot}

Type: `RebotProfile | None`

Options to be passed to _rebot_. They win over the settings outside
of this table. Of those, _rebot_ gets the ones that Robot Framework
itself passes from _robot_ to _rebot_ after a run, so not
`includes`, `excludes`, `tests`, `suites`, `parse-include`, `name`,
`doc`, `metadata`, `set-tag`, `output`, `log-level`,
`timestamp-outputs`, `console` and `quiet`; `run-empty-suite`
becomes `process-empty-suite`.

## rebot.console {#rebot-console}

Type: `str | Literal['verbose', 'quiet', 'none'] | None`

How to report on the console.
Built-in consoles:

**verbose:** show output file paths (default)

**quiet:** no output except for errors/warnings

**none:** no output whatsoever
Other values are interpreted as a custom
console class or module. Argument format is
the same as with --listener.

Examples:

```toml
console = "quiet"
```

```toml
# custom console logger class or module
console = "path/to/Console.py:arg"
```

corresponds to the `--console console` option of _rebot_

## rebot.console-colors {#rebot-console-colors}

Type: `Literal['auto', 'on', 'ansi', 'off'] | None`

Use colors on console output or not.

**auto:** use colors when output not redirected (default)

**on:** always use colors

**ansi:** like `on` but use ANSI colors also on Windows

**off:** disable colors altogether

Examples:

```toml
console-colors = "on"
```

corresponds to the `-C --consolecolors auto|on|ansi|off` option of _robot_

## rebot.console-links {#rebot-console-links}

Type: `Literal['auto', 'off'] | None`

Control making paths to results files hyperlinks.

**auto:** use links when colors are enabled (default)

**off:** disable links unconditionally

Examples:

```toml
console-links = "off"
```

corresponds to the `--consolelinks auto|off` option of _robot_

## rebot.doc {#rebot-doc}

Type: `str | StringExpression | None`

Set the documentation of the top level suite.
Simple formatting is supported (e.g. *bold*). If the
documentation contains spaces, it must be quoted.
If the value is path to an existing file, actual
documentation is read from that file.

Examples:

```toml
doc = "Very *good* example"
```

```toml
# read documentation from a file
doc = "doc_from_file.txt"
```

corresponds to the `-D --doc documentation` option of _robot_

## rebot.end-time {#rebot-end-time}

Type: `str | StringExpression | None`

Same as --starttime but for end time. If both options
are used, elapsed time of the suite is calculated
based on them. For combined suites, it is otherwise
calculated by adding elapsed times of the combined
suites together.

Examples:

```toml
end-time = "2024-12-15 14:35:42.123"
```

corresponds to the `--endtime timestamp` option of _rebot_

## rebot.excludes {#rebot-excludes}

Type: `list[str | StringExpression] | None`

Select test cases not to run by tag. These tests are
not run even if included with --include. Tags are
matched using same rules as with --include.

Examples:

```toml
excludes = ["smoke", "wip*"]
```

corresponds to the `-e --exclude tag *` option of _robot_

## rebot.expand-keywords {#rebot-expand-keywords}

Type: `list[str | NamePattern | TagPattern] | None`

Matching keywords will be automatically expanded in
the log file. Matching against keyword name or tags
work using same rules as with --removekeywords.

Examples:

```toml
expand-keywords = ["name:BuiltIn.Log", "tag:expand"]
```

corresponds to the `--expandkeywords name:<pattern>|tag:<pattern> *` option of _robot_

## rebot.extend-excludes {#rebot-extend-excludes}

Type: `list[str | StringExpression] | None`

Appends entries to the --exclude option.

Select test cases not to run by tag. These tests are
not run even if included with --include. Tags are
matched using same rules as with --include.

Examples:

```toml
extend-excludes = ["smoke", "wip*"]
```

corresponds to the `-e --exclude tag *` option of _robot_

## rebot.extend-expand-keywords {#rebot-extend-expand-keywords}

Type: `list[str | NamePattern | TagPattern] | None`

Appends entries to the --expandkeywords option.

Matching keywords will be automatically expanded in
the log file. Matching against keyword name or tags
work using same rules as with --removekeywords.

Examples:

```toml
extend-expand-keywords = ["name:BuiltIn.Log", "tag:expand"]
```

corresponds to the `--expandkeywords name:<pattern>|tag:<pattern> *` option of _robot_

## rebot.extend-flatten-keywords {#rebot-extend-flatten-keywords}

Type: `list[str | Literal['for', 'while', 'iteration'] | NamePattern | TagPattern] | None`

Appends entries to the --flattenkeywords option.

Flattens matching keywords in the generated log file.
Matching keywords get all log messages from their
child keywords and children are discarded otherwise.

**for:** flatten FOR loops fully

**while:** flatten WHILE loops fully

**iteration:** flatten FOR/WHILE loop iterations

**foritem:** deprecated alias for `iteration`

**name:\<pattern>:** flatten matched keywords using same
matching rules as with
`--removekeywords name:<pattern>`

**tag:\<pattern>:** flatten matched keywords using same
matching rules as with
`--removekeywords tag:<pattern>`

Examples:

```toml
extend-flatten-keywords = ["for", "name:Lib.HugeKw", "tag:flatten"]
```

corresponds to the `--flattenkeywords for|while|iteration|name:<pattern>|tag:<pattern> *` option of _robot_

## rebot.extend-includes {#rebot-extend-includes}

Type: `list[str | StringExpression] | None`

Appends entries to the --include option.

Select tests by tag. Similarly as name with --test,
tag is case and space insensitive and it is possible
to use patterns with `*`, `?` and `[]` as wildcards.
Tags and patterns can also be combined together with
`AND`, `OR`, and `NOT` operators.

Examples:

```toml
# match tests tagged "foo" or "bar*"
extend-includes = ["foo", "bar*"]
```

```toml
# tests with both "foo" and "bar*" tags
extend-includes = ["foo AND bar*"]
```

corresponds to the `-i --include tag *` option of _robot_

## rebot.extend-metadata {#rebot-extend-metadata}

Type: `dict[str, str | StringExpression] | None`

Appends entries to the --metadata option.

Set metadata of the top level suite. Value can
contain formatting and be read from a file similarly
as --doc. Example: --metadata Version:1.2

Examples:

```toml
[extend-metadata]
Version = "1.2"
# value can be read from a file (same rules as --doc)
ReleaseNotes = "release_notes.txt"
```

corresponds to the `-M --metadata name:value *` option of _robot_

## rebot.extend-parse-include {#rebot-extend-parse-include}

Type: `list[str | StringExpression] | None`

Appends entries to the --parseinclude option.

Parse only files matching `pattern`. It can be:
- a file name or pattern like `example.robot` or
`*.robot` to parse all files matching that name,
- a file path like `path/to/example.robot`, or
- a directory path like `path/to/example` to parse
all files in that directory, recursively.

Examples:

```toml
extend-parse-include = ["*.robot", "tests/**/*.robot"]
```

corresponds to the `-I --parseinclude pattern *` option of _robot_

## rebot.extend-pre-rebot-modifiers {#rebot-extend-pre-rebot-modifiers}

Type: `dict[str, list[str | StringExpression]] | None`

Appends entries to the --prerebotmodifier option.

Class to programmatically modify the result
model before creating reports and logs. Accepts
arguments the same way as with --listener.

Examples:

```toml
[extend-pre-rebot-modifiers]
"path/to/Modifier.py" = ["arg1"]
```

corresponds to the `--prerebotmodifier modifier *` option of _robot_

## rebot.extend-python-path {#rebot-extend-python-path}

Type: `list[str | StringExpression] | None`

Appends entries to the --pythonpath option.

Additional locations (directories, ZIPs) where to
search libraries and other extensions when they are
imported. Multiple paths can be given by separating
them with a colon (`:`) or by using this option
several times. Given path can also be a glob pattern
matching multiple paths.

Examples:

```toml
extend-python-path = ["libs/", "/opt/libs", "libraries.zip"]
```

corresponds to the `-P --pythonpath path *` option of _robot_

## rebot.extend-remove-keywords {#rebot-extend-remove-keywords}

Type: `list[str | Literal['all', 'passed', 'for', 'wuks'] | NamePattern | TagPattern] | None`

Appends entries to the --removekeywords option.

Remove keyword data from the generated log file.
Keywords containing warnings are not removed except
in the `all` mode.

**all:** remove data from all keywords

**passed:** remove data only from keywords in passed
test cases and suites

**for:** remove passed iterations from FOR loops

**while:** remove passed iterations from WHILE loops

**wuks:** remove all but the last failing keyword
inside `BuiltIn.Wait Until Keyword Succeeds`

**name:\<pattern>:** remove data from keywords that match
the given pattern. The pattern is matched
against the full name of the keyword (e.g.
'MyLib.Keyword', 'resource.Second Keyword'),
is case, space, and underscore insensitive,
and may contain `*`, `?` and `[]` wildcards.



**tag:\<pattern>:** remove data from keywords that match
the given pattern. Tags are case and space
insensitive and patterns can contain `*`,
`?` and `[]` wildcards. Tags and patterns
can also be combined together with `AND`,
`OR`, and `NOT` operators.

Examples:

```toml
# match by keyword name
extend-remove-keywords = ["name:Lib.HugeKw", "name:myresource.*"]
```

```toml
# match by tag pattern (same rules as --include)
extend-remove-keywords = ["foo", "foo AND bar*"]
```

corresponds to the `--removekeywords all|passed|for|wuks|name:<pattern>|tag:<pattern> *` option of _robot_

## rebot.extend-set-tag {#rebot-extend-set-tag}

Type: `list[str | StringExpression] | None`

Appends entries to the --settag option.

Sets given tag(s) to all executed tests.

Examples:

```toml
extend-set-tag = ["my-suite-tag", "ci"]
```

corresponds to the `-G --settag tag *` option of _robot_

## rebot.extend-suites {#rebot-extend-suites}

Type: `list[str | StringExpression] | None`

Appends entries to the --suite option.

Select suites by name. When this option is used with
--test, --include or --exclude, only tests in
matching suites and also matching other filtering
criteria are selected. Name can be a simple pattern
similarly as with --test and it can contain parent
name separated with a dot. For example, `-s X.Y`
selects suite `Y` only if its parent is `X`.

Examples:

```toml
# match a suite by name or by parent.child path
extend-suites = ["MySuite", "Tests.SubSuite"]
```

corresponds to the `-s --suite name *` option of _robot_

## rebot.extend-tag-doc {#rebot-extend-tag-doc}

Type: `dict[str, str | StringExpression] | None`

Appends entries to the --tagdoc option.

Add documentation to tags matching the given
pattern. Documentation is shown in `Test Details` and
also as a tooltip in `Statistics by Tag`. Pattern can
use `*`, `?` and `[]` as wildcards like --test.

Examples:

```toml
[extend-tag-doc]
mytag = "Example"
"owner-*" = "Original author"
```

corresponds to the `--tagdoc pattern:doc *` option of _robot_

## rebot.extend-tag-stat-combine {#rebot-extend-tag-stat-combine}

Type: `list[str | dict[str, str]] | None`

Appends entries to the --tagstatcombine option.

Create combined statistics based on tags.
These statistics are added into `Statistics by Tag`.
If the optional `name` is not given, name of the
combined tag is got from the specified tags. Tags are
matched using the same rules as with --include.

Examples:

```toml
extend-tag-stat-combine = ["requirement-*", { "tag1 AND tag2" = "My_name" }]
```

corresponds to the `--tagstatcombine tags:name *` option of _robot_

## rebot.extend-tag-stat-exclude {#rebot-extend-tag-stat-exclude}

Type: `list[str | StringExpression] | None`

Appends entries to the --tagstatexclude option.

Exclude matching tags from `Statistics by Tag`.
This option can be used with --tagstatinclude
similarly as --exclude is used with --include.

Examples:

```toml
extend-tag-stat-exclude = ["bug-*"]
```

corresponds to the `--tagstatexclude tag *` option of _robot_

## rebot.extend-tag-stat-include {#rebot-extend-tag-stat-include}

Type: `list[str | StringExpression] | None`

Appends entries to the --tagstatinclude option.

Include only matching tags in `Statistics by Tag`
in log and report. By default all tags are shown.
Given tag can be a pattern like with --include.

Examples:

```toml
extend-tag-stat-include = ["owner-*", "feature-*"]
```

corresponds to the `--tagstatinclude tag *` option of _robot_

## rebot.extend-tag-stat-link {#rebot-extend-tag-stat-link}

Type: `dict[str, str | StringExpression] | None`

Appends entries to the --tagstatlink option.

Add external links into `Statistics by
Tag`. Pattern can use `*`, `?` and `[]` as wildcards
like --test. Characters matching to `*` and `?`
wildcards can be used in link and title with syntax
%N, where N is index of the match (starting from 1).

Examples:

```toml
[extend-tag-stat-link]
mytag = "http://my.domain:Title"
"bug-*" = "http://url/id=%1:Issue Tracker"
```

corresponds to the `--tagstatlink pattern:link:title *` option of _robot_

## rebot.extend-tasks {#rebot-extend-tasks}

Type: `list[str | StringExpression] | None`

Appends entries to the --task option.

Alias to --test. Especially applicable with --rpa.

Examples:

```toml
extend-tasks = ["My Task", "Smoke*"]
```

corresponds to the `--task name *` option of _robot_

## rebot.extend-tests {#rebot-extend-tests}

Type: `list[str | StringExpression] | None`

Appends entries to the --test option.

Select tests by name or by long name containing also
parent suite name like `Parent.Test`. Name is case
and space insensitive and it can also be a simple
pattern where `*` matches anything, `?` matches any
single character, and `[chars]` matches one character
in brackets.

Examples:

```toml
extend-tests = ["My Test", "Smoke*"]
```

corresponds to the `-t --test name *` option of _robot_

## rebot.flatten-keywords {#rebot-flatten-keywords}

Type: `list[str | Literal['for', 'while', 'iteration'] | NamePattern | TagPattern] | None`

Flattens matching keywords in the generated log file.
Matching keywords get all log messages from their
child keywords and children are discarded otherwise.

**for:** flatten FOR loops fully

**while:** flatten WHILE loops fully

**iteration:** flatten FOR/WHILE loop iterations

**foritem:** deprecated alias for `iteration`

**name:\<pattern>:** flatten matched keywords using same
matching rules as with
`--removekeywords name:<pattern>`

**tag:\<pattern>:** flatten matched keywords using same
matching rules as with
`--removekeywords tag:<pattern>`

Examples:

```toml
flatten-keywords = ["for", "name:Lib.HugeKw", "tag:flatten"]
```

corresponds to the `--flattenkeywords for|while|iteration|name:<pattern>|tag:<pattern> *` option of _robot_

## rebot.includes {#rebot-includes}

Type: `list[str | StringExpression] | None`

Select tests by tag. Similarly as name with --test,
tag is case and space insensitive and it is possible
to use patterns with `*`, `?` and `[]` as wildcards.
Tags and patterns can also be combined together with
`AND`, `OR`, and `NOT` operators.

Examples:

```toml
# match tests tagged "foo" or "bar*"
includes = ["foo", "bar*"]
```

```toml
# tests with both "foo" and "bar*" tags
includes = ["foo AND bar*"]
```

corresponds to the `-i --include tag *` option of _robot_

## rebot.legacy-output {#rebot-legacy-output}

Type: `bool | Flag | None`

Create XML output file in format compatible with
Robot Framework 6.x and earlier.

Examples:

```toml
legacy-output = true
```

corresponds to the `--legacyoutput` option of _robot_

## rebot.log {#rebot-log}

Type: `str | StringExpression | None`

HTML log file. Can be disabled by giving a special
value `NONE`. Default: log.html

Examples:

```toml
log = "mylog.html"
```

```toml
# disable log file generation
log = "NONE"
```

corresponds to the `-l --log file` option of _robot_

## rebot.log-level {#rebot-log-level}

Type: `str | StringExpression | None`

Threshold for selecting messages. Available levels:
TRACE (default), DEBUG, INFO, WARN, NONE (no msgs).
Use syntax `LOGLEVEL:DEFAULT` to define the default
visible log level in log files.

Examples:

```toml
log-level = "DEBUG"
```

```toml
# explicit visible level (default: INFO)
log-level = "DEBUG:INFO"
```

corresponds to the `-L --loglevel level` option of _rebot_

## rebot.log-title {#rebot-log-title}

Type: `str | StringExpression | None`

Title for the generated log file. The default title
is `<SuiteName> Log`.

Examples:

```toml
log-title = "My Project Log"
```

corresponds to the `--logtitle title` option of _robot_

## rebot.merge {#rebot-merge}

Type: `bool | Flag | None`

When combining results, merge outputs together
instead of putting them under a new top level suite.

**Example:** rebot --merge orig.xml rerun.xml

Examples:

```toml
merge = true
```

corresponds to the `-R --merge` option of _rebot_

## rebot.metadata {#rebot-metadata}

Type: `dict[str, str | StringExpression] | None`

Set metadata of the top level suite. Value can
contain formatting and be read from a file similarly
as --doc. Example: --metadata Version:1.2

Examples:

```toml
[metadata]
Version = "1.2"
# value can be read from a file (same rules as --doc)
ReleaseNotes = "release_notes.txt"
```

corresponds to the `-M --metadata name:value *` option of _robot_

## rebot.name {#rebot-name}

Type: `str | StringExpression | None`

Set the name of the top level suite. By default the
name is created based on the executed file or
directory.

Examples:

```toml
name = "My Project"
```

corresponds to the `-N --name name` option of _robot_

## rebot.no-status-rc {#rebot-no-status-rc}

Type: `bool | Flag | None`

Sets the return code to zero regardless of failures
in test cases. Error codes are returned normally.

Examples:

```toml
# always exit 0 regardless of failed tests
no-status-rc = true
```

corresponds to the `--nostatusrc` option of _robot_

## rebot.output {#rebot-output}

Type: `str | StringExpression | None`

XML output file. Not created unless this option is
specified. Given path, similarly as paths given to
--log, --report and --xunit, is relative to
--outputdir unless given as an absolute path.

Examples:

```toml
output = "output.xml"
```

corresponds to the `-o --output file` option of _rebot_

## rebot.output-dir {#rebot-output-dir}

Type: `str | StringExpression | None`

Where to create output files. The default is the
directory where tests are run from and the given path
is considered relative to that unless it is absolute.

Examples:

```toml
output-dir = "results"
```

corresponds to the `-d --outputdir dir` option of _robot_

## rebot.parse-include {#rebot-parse-include}

Type: `list[str | StringExpression] | None`

Parse only files matching `pattern`. It can be:
- a file name or pattern like `example.robot` or
`*.robot` to parse all files matching that name,
- a file path like `path/to/example.robot`, or
- a directory path like `path/to/example` to parse
all files in that directory, recursively.

Examples:

```toml
parse-include = ["*.robot", "tests/**/*.robot"]
```

corresponds to the `-I --parseinclude pattern *` option of _robot_

## rebot.pre-rebot-modifiers {#rebot-pre-rebot-modifiers}

Type: `dict[str, list[str | StringExpression]] | None`

Class to programmatically modify the result
model before creating reports and logs. Accepts
arguments the same way as with --listener.

Examples:

```toml
[pre-rebot-modifiers]
"path/to/Modifier.py" = ["arg1"]
```

corresponds to the `--prerebotmodifier modifier *` option of _robot_

## rebot.process-empty-suite {#rebot-process-empty-suite}

Type: `bool | Flag | None`

Processes output also if the top level suite is
empty. Useful e.g. with --include/--exclude when it
is not an error that there are no matches.

Examples:

```toml
process-empty-suite = true
```

corresponds to the `--processemptysuite` option of _rebot_

## rebot.python-path {#rebot-python-path}

Type: `list[str | StringExpression] | None`

Additional locations (directories, ZIPs) where to
search libraries and other extensions when they are
imported. Multiple paths can be given by separating
them with a colon (`:`) or by using this option
several times. Given path can also be a glob pattern
matching multiple paths.

Examples:

```toml
python-path = ["libs/", "/opt/libs", "libraries.zip"]
```

corresponds to the `-P --pythonpath path *` option of _robot_

## rebot.quiet {#rebot-quiet}

Type: `bool | Flag | None`

Shortcut for `--console quiet`.

Examples:

```toml
quiet = true
```

corresponds to the `--quiet` option of _rebot_

## rebot.remove-keywords {#rebot-remove-keywords}

Type: `list[str | Literal['all', 'passed', 'for', 'wuks'] | NamePattern | TagPattern] | None`

Remove keyword data from the generated log file.
Keywords containing warnings are not removed except
in the `all` mode.

**all:** remove data from all keywords

**passed:** remove data only from keywords in passed
test cases and suites

**for:** remove passed iterations from FOR loops

**while:** remove passed iterations from WHILE loops

**wuks:** remove all but the last failing keyword
inside `BuiltIn.Wait Until Keyword Succeeds`

**name:\<pattern>:** remove data from keywords that match
the given pattern. The pattern is matched
against the full name of the keyword (e.g.
'MyLib.Keyword', 'resource.Second Keyword'),
is case, space, and underscore insensitive,
and may contain `*`, `?` and `[]` wildcards.



**tag:\<pattern>:** remove data from keywords that match
the given pattern. Tags are case and space
insensitive and patterns can contain `*`,
`?` and `[]` wildcards. Tags and patterns
can also be combined together with `AND`,
`OR`, and `NOT` operators.

Examples:

```toml
# match by keyword name
remove-keywords = ["name:Lib.HugeKw", "name:myresource.*"]
```

```toml
# match by tag pattern (same rules as --include)
remove-keywords = ["foo", "foo AND bar*"]
```

corresponds to the `--removekeywords all|passed|for|wuks|name:<pattern>|tag:<pattern> *` option of _robot_

## rebot.report {#rebot-report}

Type: `str | StringExpression | None`

HTML report file. Can be disabled with `NONE`
similarly as --log. Default: report.html

Examples:

```toml
report = "report.html"
```

corresponds to the `-r --report file` option of _robot_

## rebot.report-background {#rebot-report-background}

Type: `str | StringExpression | None`

Background colors to use in the report file.
Given in format `passed:failed:skipped` where the
`:skipped` part can be omitted. Both color names and
codes work.

Examples:

```toml
# pass:fail:skip colours
report-background = "green:red:yellow"
```

```toml
# pass:fail (skip uses the fail colour)
report-background = "#00E:#E00"
```

corresponds to the `--reportbackground colors` option of _robot_

## rebot.report-title {#rebot-report-title}

Type: `str | StringExpression | None`

Title for the generated report file. The default
title is `<SuiteName> Report`.

Examples:

```toml
report-title = "My Project Report"
```

corresponds to the `--reporttitle title` option of _robot_

## rebot.rpa {#rebot-rpa}

Type: `bool | Flag | None`

Turn on the generic automation mode. Mainly affects
terminology so that "test" is replaced with "task"
in logs and reports. By default the mode is got
from test/task header in data files.

Examples:

```toml
rpa = true
```

corresponds to the `--rpa` option of _robot_

## rebot.set-tag {#rebot-set-tag}

Type: `list[str | StringExpression] | None`

Sets given tag(s) to all executed tests.

Examples:

```toml
set-tag = ["my-suite-tag", "ci"]
```

corresponds to the `-G --settag tag *` option of _robot_

## rebot.split-log {#rebot-split-log}

Type: `bool | Flag | None`

Split the log file into smaller pieces that open in
browsers transparently.

Examples:

```toml
split-log = true
```

corresponds to the `--splitlog` option of _robot_

## rebot.start-time {#rebot-start-time}

Type: `str | StringExpression | None`

Set execution start time. Timestamp must be given in
format `2007-10-01 15:12:42.268` where all separators
are optional (e.g. `20071001151242268` is ok too) and
parts from milliseconds to hours can be omitted if
they are zero (e.g. `2007-10-01`). This can be used
to override start time of a single suite or to set
start time for a combined suite, which would
otherwise be `N/A`.

Examples:

```toml
start-time = "2024-12-15 14:30:00.000"
```

corresponds to the `--starttime timestamp` option of _rebot_

## rebot.suite-stat-level {#rebot-suite-stat-level}

Type: `int | None`

How many levels to show in `Statistics by Suite`
in log and report. By default all suite levels are
shown. Example:  --suitestatlevel 3

Examples:

```toml
suite-stat-level = 2
```

corresponds to the `--suitestatlevel level` option of _robot_

## rebot.suites {#rebot-suites}

Type: `list[str | StringExpression] | None`

Select suites by name. When this option is used with
--test, --include or --exclude, only tests in
matching suites and also matching other filtering
criteria are selected. Name can be a simple pattern
similarly as with --test and it can contain parent
name separated with a dot. For example, `-s X.Y`
selects suite `Y` only if its parent is `X`.

Examples:

```toml
# match a suite by name or by parent.child path
suites = ["MySuite", "Tests.SubSuite"]
```

corresponds to the `-s --suite name *` option of _robot_

## rebot.tag-doc {#rebot-tag-doc}

Type: `dict[str, str | StringExpression] | None`

Add documentation to tags matching the given
pattern. Documentation is shown in `Test Details` and
also as a tooltip in `Statistics by Tag`. Pattern can
use `*`, `?` and `[]` as wildcards like --test.

Examples:

```toml
[tag-doc]
mytag = "Example"
"owner-*" = "Original author"
```

corresponds to the `--tagdoc pattern:doc *` option of _robot_

## rebot.tag-stat-combine {#rebot-tag-stat-combine}

Type: `list[str | dict[str, str]] | None`

Create combined statistics based on tags.
These statistics are added into `Statistics by Tag`.
If the optional `name` is not given, name of the
combined tag is got from the specified tags. Tags are
matched using the same rules as with --include.

Examples:

```toml
tag-stat-combine = ["requirement-*", { "tag1 AND tag2" = "My_name" }]
```

corresponds to the `--tagstatcombine tags:name *` option of _robot_

## rebot.tag-stat-exclude {#rebot-tag-stat-exclude}

Type: `list[str | StringExpression] | None`

Exclude matching tags from `Statistics by Tag`.
This option can be used with --tagstatinclude
similarly as --exclude is used with --include.

Examples:

```toml
tag-stat-exclude = ["bug-*"]
```

corresponds to the `--tagstatexclude tag *` option of _robot_

## rebot.tag-stat-include {#rebot-tag-stat-include}

Type: `list[str | StringExpression] | None`

Include only matching tags in `Statistics by Tag`
in log and report. By default all tags are shown.
Given tag can be a pattern like with --include.

Examples:

```toml
tag-stat-include = ["owner-*", "feature-*"]
```

corresponds to the `--tagstatinclude tag *` option of _robot_

## rebot.tag-stat-link {#rebot-tag-stat-link}

Type: `dict[str, str | StringExpression] | None`

Add external links into `Statistics by
Tag`. Pattern can use `*`, `?` and `[]` as wildcards
like --test. Characters matching to `*` and `?`
wildcards can be used in link and title with syntax
%N, where N is index of the match (starting from 1).

Examples:

```toml
[tag-stat-link]
mytag = "http://my.domain:Title"
"bug-*" = "http://url/id=%1:Issue Tracker"
```

corresponds to the `--tagstatlink pattern:link:title *` option of _robot_

## rebot.tasks {#rebot-tasks}

Type: `list[str | StringExpression] | None`

Alias to --test. Especially applicable with --rpa.

Examples:

```toml
tasks = ["My Task", "Smoke*"]
```

corresponds to the `--task name *` option of _robot_

## rebot.tests {#rebot-tests}

Type: `list[str | StringExpression] | None`

Select tests by name or by long name containing also
parent suite name like `Parent.Test`. Name is case
and space insensitive and it can also be a simple
pattern where `*` matches anything, `?` matches any
single character, and `[chars]` matches one character
in brackets.

Examples:

```toml
tests = ["My Test", "Smoke*"]
```

corresponds to the `-t --test name *` option of _robot_

## rebot.timestamp-outputs {#rebot-timestamp-outputs}

Type: `bool | Flag | None`

When this option is used, timestamp in a format
`YYYYMMDD-hhmmss` is added to all generated output
files between their basename and extension. For
example `-T -o output.xml -r report.html -l none`
creates files like `output-20070503-154410.xml` and
`report-20070503-154410.html`.

Examples:

```toml
timestamp-outputs = true
```

corresponds to the `-T --timestampoutputs` option of _robot_

## rebot.xunit {#rebot-xunit}

Type: `str | StringExpression | None`

xUnit compatible result file. Not created unless this
option is specified.

Examples:

```toml
xunit = "xunit.xml"
```

corresponds to the `-x --xunit file` option of _robot_

## remove-keywords {#remove-keywords}

Type: `list[str | Literal['all', 'passed', 'for', 'wuks'] | NamePattern | TagPattern] | None`

Remove keyword data from the generated log file.
Keywords containing warnings are not removed except
in the `all` mode.

**all:** remove data from all keywords

**passed:** remove data only from keywords in passed
test cases and suites

**for:** remove passed iterations from FOR loops

**while:** remove passed iterations from WHILE loops

**wuks:** remove all but the last failing keyword
inside `BuiltIn.Wait Until Keyword Succeeds`

**name:\<pattern>:** remove data from keywords that match
the given pattern. The pattern is matched
against the full name of the keyword (e.g.
'MyLib.Keyword', 'resource.Second Keyword'),
is case, space, and underscore insensitive,
and may contain `*`, `?` and `[]` wildcards.



**tag:\<pattern>:** remove data from keywords that match
the given pattern. Tags are case and space
insensitive and patterns can contain `*`,
`?` and `[]` wildcards. Tags and patterns
can also be combined together with `AND`,
`OR`, and `NOT` operators.

Examples:

```toml
# match by keyword name
remove-keywords = ["name:Lib.HugeKw", "name:myresource.*"]
```

```toml
# match by tag pattern (same rules as --include)
remove-keywords = ["foo", "foo AND bar*"]
```

corresponds to the `--removekeywords all|passed|for|wuks|name:<pattern>|tag:<pattern> *` option of _robot_

## report {#report}

Type: `str | StringExpression | None`

HTML report file. Can be disabled with `NONE`
similarly as --log. Default: report.html

Examples:

```toml
report = "report.html"
```

corresponds to the `-r --report file` option of _robot_

## report-background {#report-background}

Type: `str | StringExpression | None`

Background colors to use in the report file.
Given in format `passed:failed:skipped` where the
`:skipped` part can be omitted. Both color names and
codes work.

Examples:

```toml
# pass:fail:skip colours
report-background = "green:red:yellow"
```

```toml
# pass:fail (skip uses the fail colour)
report-background = "#00E:#E00"
```

corresponds to the `--reportbackground colors` option of _robot_

## report-title {#report-title}

Type: `str | StringExpression | None`

Title for the generated report file. The default
title is `<SuiteName> Report`.

Examples:

```toml
report-title = "My Project Report"
```

corresponds to the `--reporttitle title` option of _robot_

## rpa {#rpa}

Type: `bool | Flag | None`

Turn on the generic automation mode. Mainly affects
terminology so that "test" is replaced with "task"
in logs and reports. By default the mode is got
from test/task header in data files.

Examples:

```toml
rpa = true
```

corresponds to the `--rpa` option of _robot_

## run-empty-suite {#run-empty-suite}

Type: `bool | Flag | None`

Executes suite even if it contains no tests. Useful
e.g. with --include/--exclude when it is not an error
that no test matches the condition.

Examples:

```toml
run-empty-suite = true
```

corresponds to the `--runemptysuite` option of _robot_

## set-tag {#set-tag}

Type: `list[str | StringExpression] | None`

Sets given tag(s) to all executed tests.

Examples:

```toml
set-tag = ["my-suite-tag", "ci"]
```

corresponds to the `-G --settag tag *` option of _robot_

## skip {#skip}

Type: `list[str | StringExpression] | None`

Tests having given tag will be skipped. Tag can be
a pattern.

Examples:

```toml
skip = ["bug-*", "wip"]
```

corresponds to the `--skip tag *` option of _robot_

## skip-on-failure {#skip-on-failure}

Type: `list[str | StringExpression] | None`

Tests having given tag will be skipped if they fail.
Tag can be a pattern

Examples:

```toml
skip-on-failure = ["unstable"]
```

corresponds to the `--skiponfailure tag *` option of _robot_

## skip-teardown-on-exit {#skip-teardown-on-exit}

Type: `bool | Flag | None`

Causes teardowns to be skipped if test execution is
stopped prematurely.

Examples:

```toml
skip-teardown-on-exit = true
```

corresponds to the `--skipteardownonexit` option of _robot_

## split-log {#split-log}

Type: `bool | Flag | None`

Split the log file into smaller pieces that open in
browsers transparently.

Examples:

```toml
split-log = true
```

corresponds to the `--splitlog` option of _robot_

## suite-stat-level {#suite-stat-level}

Type: `int | None`

How many levels to show in `Statistics by Suite`
in log and report. By default all suite levels are
shown. Example:  --suitestatlevel 3

Examples:

```toml
suite-stat-level = 2
```

corresponds to the `--suitestatlevel level` option of _robot_

## suites {#suites}

Type: `list[str | StringExpression] | None`

Select suites by name. When this option is used with
--test, --include or --exclude, only tests in
matching suites and also matching other filtering
criteria are selected. Name can be a simple pattern
similarly as with --test and it can contain parent
name separated with a dot. For example, `-s X.Y`
selects suite `Y` only if its parent is `X`.

Examples:

```toml
# match a suite by name or by parent.child path
suites = ["MySuite", "Tests.SubSuite"]
```

corresponds to the `-s --suite name *` option of _robot_

## tag-doc {#tag-doc}

Type: `dict[str, str | StringExpression] | None`

Add documentation to tags matching the given
pattern. Documentation is shown in `Test Details` and
also as a tooltip in `Statistics by Tag`. Pattern can
use `*`, `?` and `[]` as wildcards like --test.

Examples:

```toml
[tag-doc]
mytag = "Example"
"owner-*" = "Original author"
```

corresponds to the `--tagdoc pattern:doc *` option of _robot_

## tag-stat-combine {#tag-stat-combine}

Type: `list[str | dict[str, str]] | None`

Create combined statistics based on tags.
These statistics are added into `Statistics by Tag`.
If the optional `name` is not given, name of the
combined tag is got from the specified tags. Tags are
matched using the same rules as with --include.

Examples:

```toml
tag-stat-combine = ["requirement-*", { "tag1 AND tag2" = "My_name" }]
```

corresponds to the `--tagstatcombine tags:name *` option of _robot_

## tag-stat-exclude {#tag-stat-exclude}

Type: `list[str | StringExpression] | None`

Exclude matching tags from `Statistics by Tag`.
This option can be used with --tagstatinclude
similarly as --exclude is used with --include.

Examples:

```toml
tag-stat-exclude = ["bug-*"]
```

corresponds to the `--tagstatexclude tag *` option of _robot_

## tag-stat-include {#tag-stat-include}

Type: `list[str | StringExpression] | None`

Include only matching tags in `Statistics by Tag`
in log and report. By default all tags are shown.
Given tag can be a pattern like with --include.

Examples:

```toml
tag-stat-include = ["owner-*", "feature-*"]
```

corresponds to the `--tagstatinclude tag *` option of _robot_

## tag-stat-link {#tag-stat-link}

Type: `dict[str, str | StringExpression] | None`

Add external links into `Statistics by
Tag`. Pattern can use `*`, `?` and `[]` as wildcards
like --test. Characters matching to `*` and `?`
wildcards can be used in link and title with syntax
%N, where N is index of the match (starting from 1).

Examples:

```toml
[tag-stat-link]
mytag = "http://my.domain:Title"
"bug-*" = "http://url/id=%1:Issue Tracker"
```

corresponds to the `--tagstatlink pattern:link:title *` option of _robot_

## tasks {#tasks}

Type: `list[str | StringExpression] | None`

Alias to --test. Especially applicable with --rpa.

Examples:

```toml
tasks = ["My Task", "Smoke*"]
```

corresponds to the `--task name *` option of _robot_

## testdoc {#testdoc}

Type: `TestDocProfile | None`

Options to be passed to _testdoc_. They win over the settings outside
of this table that _testdoc_ shares with _robot_, such as `name`,
`metadata` or `includes`.

## testdoc.doc {#testdoc-doc}

Type: `str | StringExpression | None`

Override the documentation of the top level suite.

Examples:

```toml
doc = "Very *good* example"
```

```toml
# read documentation from a file
doc = "doc_from_file.txt"
```

corresponds to the `-D --doc document` option of _testdoc_

## testdoc.excludes {#testdoc-excludes}

Type: `list[str | StringExpression] | None`

Exclude tests by tags.

Examples:

```toml
excludes = ["smoke", "wip*"]
```

corresponds to the `-e --exclude tag *` option of _testdoc_

## testdoc.extend-excludes {#testdoc-extend-excludes}

Type: `list[str | StringExpression] | None`

Appends entries to the --exclude option.

Exclude tests by tags.

Examples:

```toml
extend-excludes = ["smoke", "wip*"]
```

corresponds to the `-e --exclude tag *` option of _testdoc_

## testdoc.extend-includes {#testdoc-extend-includes}

Type: `list[str | StringExpression] | None`

Appends entries to the --include option.

Include tests by tags.

Examples:

```toml
# match tests tagged "foo" or "bar*"
extend-includes = ["foo", "bar*"]
```

```toml
# tests with both "foo" and "bar*" tags
extend-includes = ["foo AND bar*"]
```

corresponds to the `-i --include tag *` option of _testdoc_

## testdoc.extend-metadata {#testdoc-extend-metadata}

Type: `dict[str, str | StringExpression] | None`

Appends entries to the --metadata option.

Set/override metadata of the top level suite.

Examples:

```toml
[extend-metadata]
Version = "1.2"
# value can be read from a file (same rules as --doc)
ReleaseNotes = "release_notes.txt"
```

corresponds to the `-M --metadata name:value *` option of _testdoc_

## testdoc.extend-set-tag {#testdoc-extend-set-tag}

Type: `list[str | StringExpression] | None`

Appends entries to the --settag option.

Set given tag(s) to all test cases.

Examples:

```toml
extend-set-tag = ["my-suite-tag", "ci"]
```

corresponds to the `-G --settag tag *` option of _testdoc_

## testdoc.extend-suites {#testdoc-extend-suites}

Type: `list[str | StringExpression] | None`

Appends entries to the --suite option.

Include suites by name.

Examples:

```toml
# match a suite by name or by parent.child path
extend-suites = ["MySuite", "Tests.SubSuite"]
```

corresponds to the `-s --suite name *` option of _testdoc_

## testdoc.extend-tests {#testdoc-extend-tests}

Type: `list[str | StringExpression] | None`

Appends entries to the --test option.

Include tests by name.

Examples:

```toml
extend-tests = ["My Test", "Smoke*"]
```

corresponds to the `-t --test name *` option of _testdoc_

## testdoc.includes {#testdoc-includes}

Type: `list[str | StringExpression] | None`

Include tests by tags.

Examples:

```toml
# match tests tagged "foo" or "bar*"
includes = ["foo", "bar*"]
```

```toml
# tests with both "foo" and "bar*" tags
includes = ["foo AND bar*"]
```

corresponds to the `-i --include tag *` option of _testdoc_

## testdoc.metadata {#testdoc-metadata}

Type: `dict[str, str | StringExpression] | None`

Set/override metadata of the top level suite.

Examples:

```toml
[metadata]
Version = "1.2"
# value can be read from a file (same rules as --doc)
ReleaseNotes = "release_notes.txt"
```

corresponds to the `-M --metadata name:value *` option of _testdoc_

## testdoc.name {#testdoc-name}

Type: `str | StringExpression | None`

Override the name of the top level suite.

Examples:

```toml
name = "My Project"
```

corresponds to the `-N --name name` option of _testdoc_

## testdoc.set-tag {#testdoc-set-tag}

Type: `list[str | StringExpression] | None`

Set given tag(s) to all test cases.

Examples:

```toml
set-tag = ["my-suite-tag", "ci"]
```

corresponds to the `-G --settag tag *` option of _testdoc_

## testdoc.suites {#testdoc-suites}

Type: `list[str | StringExpression] | None`

Include suites by name.

Examples:

```toml
# match a suite by name or by parent.child path
suites = ["MySuite", "Tests.SubSuite"]
```

corresponds to the `-s --suite name *` option of _testdoc_

## testdoc.tests {#testdoc-tests}

Type: `list[str | StringExpression] | None`

Include tests by name.

Examples:

```toml
tests = ["My Test", "Smoke*"]
```

corresponds to the `-t --test name *` option of _testdoc_

## testdoc.title {#testdoc-title}

Type: `str | StringExpression | None`

Set the title of the generated documentation.
Underscores in the title are converted to spaces.
The default title is the name of the top level suite.

Examples:

```toml
title = "My Library"
```

corresponds to the `-T --title title` option of _testdoc_

## tests {#tests}

Type: `list[str | StringExpression] | None`

Select tests by name or by long name containing also
parent suite name like `Parent.Test`. Name is case
and space insensitive and it can also be a simple
pattern where `*` matches anything, `?` matches any
single character, and `[chars]` matches one character
in brackets.

Examples:

```toml
tests = ["My Test", "Smoke*"]
```

corresponds to the `-t --test name *` option of _robot_

## timestamp-outputs {#timestamp-outputs}

Type: `bool | Flag | None`

When this option is used, timestamp in a format
`YYYYMMDD-hhmmss` is added to all generated output
files between their basename and extension. For
example `-T -o output.xml -r report.html -l none`
creates files like `output-20070503-154410.xml` and
`report-20070503-154410.html`.

Examples:

```toml
timestamp-outputs = true
```

corresponds to the `-T --timestampoutputs` option of _robot_

## tool {#tool}

Type: `dict[str, Any] | None`

Settings of other tools, for example `[tool.robotcode-analyze]`
for RobotCode's analysis.

## tool.robotcode-analyze.cache {#tool-robotcode-analyze-cache}

Type: `CacheConfig | None`

Defines the cache configuration.

## tool.robotcode-analyze.cache.cache-dir {#tool-robotcode-analyze-cache-cache-dir}

Type: `str | None`

Path to the cache directory. A relative path counts from the project root.

`robotcode analyze` and the language server keep their cache there, in a `.robotcode_cache`
folder. For `robotcode analyze`, the `ROBOTCODE_CACHE_DIR` environment variable takes precedence.

## tool.robotcode-analyze.cache.cache-namespaces {#tool-robotcode-analyze-cache-cache-namespaces}

Type: `bool | None`

Enable or disable caching of fully analyzed namespace data to disk.
Can speed up startup for large projects by skipping re-analysis of unchanged files.
Defaults to enabled.

Examples:

```toml
[tool.robotcode-analyze.cache]
cache_namespaces = false
```

## tool.robotcode-analyze.cache.extend-ignore-arguments-for-library {#tool-robotcode-analyze-cache-extend-ignore-arguments-for-library}

Type: `list[str] | None`

Extend the ignore arguments for library settings.
It takes effect in `[tool.robotcode-analyze.extend-cache]`, where it adds to the list set so far,
for example in `robot.toml` when used in `.robot.toml`.

## tool.robotcode-analyze.cache.extend-ignored-libraries {#tool-robotcode-analyze-cache-extend-ignored-libraries}

Type: `list[str] | None`

Extend the ignored libraries setting.
It takes effect in `[tool.robotcode-analyze.extend-cache]`, where it adds to the list set so far,
for example in `robot.toml` when used in `.robot.toml`.

## tool.robotcode-analyze.cache.extend-ignored-variables {#tool-robotcode-analyze-cache-extend-ignored-variables}

Type: `list[str] | None`

Extend the ignored variables setting.
It takes effect in `[tool.robotcode-analyze.extend-cache]`, where it adds to the list set so far,
for example in `robot.toml` when used in `.robot.toml`.

## tool.robotcode-analyze.cache.ignore-arguments-for-library {#tool-robotcode-analyze-cache-ignore-arguments-for-library}

Type: `list[str] | None`

Specifies a list of libraries for which arguments will be ignored during analysis.
This is useful if you have a library that gets variables from a python file as arguments that contains
complex data like big dictionaries or complex objects that **RobotCode** can't handle.
You can specify a glob pattern that matches the library name or the source file.

Examples:
- `**/mylibfolder/mylib.py`
- `MyLib`
- `mylib.subpackage.subpackage`

If you change this setting, you may need to run the command
`RobotCode: Clear Cache and Restart Language Servers`.

_Ensure your library functions correctly without arguments e.g. by defining default
values for all arguments._

## tool.robotcode-analyze.cache.ignored-libraries {#tool-robotcode-analyze-cache-ignored-libraries}

Type: `list[str] | None`

Specifies the library names that should not be cached.
This is useful if you have a dynamic or hybrid library that has different keywords depending on
the arguments. You can specify a glob pattern that matches the library name or the source file.

Examples:
- `**/mylibfolder/mylib.py`
- `MyLib`
- `mylib.subpackage.subpackage`

For robot framework internal libraries, you have to specify the full module name like
`robot.libraries.Remote`.

## tool.robotcode-analyze.cache.ignored-variables {#tool-robotcode-analyze-cache-ignored-variables}

Type: `list[str] | None`

Specifies the variable files that should not be cached.
This is useful if you have a dynamic or hybrid variable files that has different variables
depending on the arguments. You can specify a glob pattern that matches the variable module
name or the source file.

Examples:
- `**/variables/myvars.py`
- `MyVariables`
- `myvars.subpackage.subpackage`

## tool.robotcode-analyze.capabilities {#tool-robotcode-analyze-capabilities}

Type: `CapabilitiesConfig | None`

Defines what the analysis does only where it is allowed.

Examples:

```toml
[tool.robotcode-analyze.capabilities]
python-evaluation = "allow"
```

## tool.robotcode-analyze.capabilities.python-evaluation {#tool-robotcode-analyze-capabilities-python-evaluation}

Type: `Literal['allow', 'deny'] | None`

Whether the analysis evaluates inline Python (`${{ … }}`) and the extended variable syntax
(`${var.attr}`, `${var.method()}`) when it resolves variables, for example in import paths.
Unset, it doesn't. A `# robotcode: allow[python-evaluation]` or `deny[python-evaluation]` comment
decides in its place, where the Python code is written.

Examples:

```toml
[tool.robotcode-analyze.capabilities]
python-evaluation = "allow"
```

## tool.robotcode-analyze.code {#tool-robotcode-analyze-code}

Type: `CodeConfig | None`

Defines the code analysis configuration.

Examples:

```toml
[tool.robotcode-analyze.code]
exit_code_mask = "error|warn"
```

## tool.robotcode-analyze.code.collect-unused {#tool-robotcode-analyze-code-collect-unused}

Type: `bool | None`

Enables collection of unused keyword and unused variable diagnostics.
By default this is disabled. Set to `true` to report unused keywords and variables.

Examples:

```toml
[tool.robotcode-analyze.code]
collect_unused = true
```

## tool.robotcode-analyze.code.exit-code-mask {#tool-robotcode-analyze-code-exit-code-mask}

Type: `list[Literal['error', 'warn', 'warning', 'info', 'information', 'hint', 'all']] | None`

Specifies the exit code mask for the code analysis.
This is useful if you want to ignore certain types of diagnostics in the result code.

Examples:
```toml
[tool.robotcode-analyze.code]
exit_code_mask = ["error", "warn"]
```

## tool.robotcode-analyze.code.extend-exit-code-mask {#tool-robotcode-analyze-code-extend-exit-code-mask}

Type: `list[Literal['error', 'warn', 'warning', 'info', 'information', 'hint', 'all']] | None`

Extend the exit code mask setting.
It takes effect in `[tool.robotcode-analyze.extend-code]`, where it adds to the mask set so far,
for example in `robot.toml` when used in `.robot.toml`.

## tool.robotcode-analyze.exclude-patterns {#tool-robotcode-analyze-exclude-patterns}

Type: `list[str] | None`

Specifies glob patterns for excluding files and folders from analysing by the language server.

## tool.robotcode-analyze.extend-cache {#tool-robotcode-analyze-extend-cache}

Type: `CacheConfig | None`

Extend the cache configuration.

## tool.robotcode-analyze.extend-cache.cache-dir {#tool-robotcode-analyze-extend-cache-cache-dir}

Type: `str | None`

Path to the cache directory. A relative path counts from the project root.

`robotcode analyze` and the language server keep their cache there, in a `.robotcode_cache`
folder. For `robotcode analyze`, the `ROBOTCODE_CACHE_DIR` environment variable takes precedence.

## tool.robotcode-analyze.extend-cache.cache-namespaces {#tool-robotcode-analyze-extend-cache-cache-namespaces}

Type: `bool | None`

Enable or disable caching of fully analyzed namespace data to disk.
Can speed up startup for large projects by skipping re-analysis of unchanged files.
Defaults to enabled.

Examples:

```toml
[tool.robotcode-analyze.cache]
cache_namespaces = false
```

## tool.robotcode-analyze.extend-cache.extend-ignore-arguments-for-library {#tool-robotcode-analyze-extend-cache-extend-ignore-arguments-for-library}

Type: `list[str] | None`

Extend the ignore arguments for library settings.
It takes effect in `[tool.robotcode-analyze.extend-cache]`, where it adds to the list set so far,
for example in `robot.toml` when used in `.robot.toml`.

## tool.robotcode-analyze.extend-cache.extend-ignored-libraries {#tool-robotcode-analyze-extend-cache-extend-ignored-libraries}

Type: `list[str] | None`

Extend the ignored libraries setting.
It takes effect in `[tool.robotcode-analyze.extend-cache]`, where it adds to the list set so far,
for example in `robot.toml` when used in `.robot.toml`.

## tool.robotcode-analyze.extend-cache.extend-ignored-variables {#tool-robotcode-analyze-extend-cache-extend-ignored-variables}

Type: `list[str] | None`

Extend the ignored variables setting.
It takes effect in `[tool.robotcode-analyze.extend-cache]`, where it adds to the list set so far,
for example in `robot.toml` when used in `.robot.toml`.

## tool.robotcode-analyze.extend-cache.ignore-arguments-for-library {#tool-robotcode-analyze-extend-cache-ignore-arguments-for-library}

Type: `list[str] | None`

Specifies a list of libraries for which arguments will be ignored during analysis.
This is useful if you have a library that gets variables from a python file as arguments that contains
complex data like big dictionaries or complex objects that **RobotCode** can't handle.
You can specify a glob pattern that matches the library name or the source file.

Examples:
- `**/mylibfolder/mylib.py`
- `MyLib`
- `mylib.subpackage.subpackage`

If you change this setting, you may need to run the command
`RobotCode: Clear Cache and Restart Language Servers`.

_Ensure your library functions correctly without arguments e.g. by defining default
values for all arguments._

## tool.robotcode-analyze.extend-cache.ignored-libraries {#tool-robotcode-analyze-extend-cache-ignored-libraries}

Type: `list[str] | None`

Specifies the library names that should not be cached.
This is useful if you have a dynamic or hybrid library that has different keywords depending on
the arguments. You can specify a glob pattern that matches the library name or the source file.

Examples:
- `**/mylibfolder/mylib.py`
- `MyLib`
- `mylib.subpackage.subpackage`

For robot framework internal libraries, you have to specify the full module name like
`robot.libraries.Remote`.

## tool.robotcode-analyze.extend-cache.ignored-variables {#tool-robotcode-analyze-extend-cache-ignored-variables}

Type: `list[str] | None`

Specifies the variable files that should not be cached.
This is useful if you have a dynamic or hybrid variable files that has different variables
depending on the arguments. You can specify a glob pattern that matches the variable module
name or the source file.

Examples:
- `**/variables/myvars.py`
- `MyVariables`
- `myvars.subpackage.subpackage`

## tool.robotcode-analyze.extend-code {#tool-robotcode-analyze-extend-code}

Type: `CodeConfig | None`

Extend the code analysis configuration.

## tool.robotcode-analyze.extend-code.collect-unused {#tool-robotcode-analyze-extend-code-collect-unused}

Type: `bool | None`

Enables collection of unused keyword and unused variable diagnostics.
By default this is disabled. Set to `true` to report unused keywords and variables.

Examples:

```toml
[tool.robotcode-analyze.code]
collect_unused = true
```

## tool.robotcode-analyze.extend-code.exit-code-mask {#tool-robotcode-analyze-extend-code-exit-code-mask}

Type: `list[Literal['error', 'warn', 'warning', 'info', 'information', 'hint', 'all']] | None`

Specifies the exit code mask for the code analysis.
This is useful if you want to ignore certain types of diagnostics in the result code.

Examples:
```toml
[tool.robotcode-analyze.code]
exit_code_mask = ["error", "warn"]
```

## tool.robotcode-analyze.extend-code.extend-exit-code-mask {#tool-robotcode-analyze-extend-code-extend-exit-code-mask}

Type: `list[Literal['error', 'warn', 'warning', 'info', 'information', 'hint', 'all']] | None`

Extend the exit code mask setting.
It takes effect in `[tool.robotcode-analyze.extend-code]`, where it adds to the mask set so far,
for example in `robot.toml` when used in `.robot.toml`.

## tool.robotcode-analyze.extend-exclude-patterns {#tool-robotcode-analyze-extend-exclude-patterns}

Type: `list[str] | None`

Extend the exclude patterns.

## tool.robotcode-analyze.extend-global-library-search-order {#tool-robotcode-analyze-extend-global-library-search-order}

Type: `list[str] | None`

Extend the global library search order setting.

## tool.robotcode-analyze.extend-modifiers {#tool-robotcode-analyze-extend-modifiers}

Type: `ModifiersConfig | None`

Extends the modifiers for the analysis.

Examples:

```toml
[tool.robotcode-analyze.extend_modifiers]
ignore = ["VariableNotFound"]
extend-hint = ["KeywordNotFound"]
extend-information = ["MultipleKeywords"]
```

## tool.robotcode-analyze.extend-modifiers.error {#tool-robotcode-analyze-extend-modifiers-error}

Type: `list[str] | None`

Specifies the diagnostics codes to treat as errors.

Examples:

```toml
[tool.robotcode-analyze.modifiers]
error = ["VariableNotFound", "multiple-keywords"]
```

## tool.robotcode-analyze.extend-modifiers.extend-error {#tool-robotcode-analyze-extend-modifiers-extend-error}

Type: `list[str] | None`

Extend the diagnostics codes to treat as errors.
It takes effect in `[tool.robotcode-analyze.extend-modifiers]`, where it adds to the codes set so far,
for example in `robot.toml` when used in `.robot.toml`.

Examples:

```toml
[tool.robotcode-analyze.extend-modifiers]
extend-error = ["VariableNotFound", "multiple-keywords"]
```

## tool.robotcode-analyze.extend-modifiers.extend-hint {#tool-robotcode-analyze-extend-modifiers-extend-hint}

Type: `list[str] | None`

Extend the diagnostics codes to treat as hint.
It takes effect in `[tool.robotcode-analyze.extend-modifiers]`, where it adds to the codes set so far,
for example in `robot.toml` when used in `.robot.toml`.

Examples:

```toml
[tool.robotcode-analyze.extend-modifiers]
extend-hint = ["VariableNotFound", "multiple-keywords"]
```

## tool.robotcode-analyze.extend-modifiers.extend-ignore {#tool-robotcode-analyze-extend-modifiers-extend-ignore}

Type: `list[str] | None`

Extend the diagnostics codes to ignore.
It takes effect in `[tool.robotcode-analyze.extend-modifiers]`, where it adds to the codes set so far,
for example in `robot.toml` when used in `.robot.toml`.

Examples:

```toml
[tool.robotcode-analyze.extend-modifiers]
extend-ignore = ["VariableNotFound", "multiple-keywords"]
```

## tool.robotcode-analyze.extend-modifiers.extend-information {#tool-robotcode-analyze-extend-modifiers-extend-information}

Type: `list[str] | None`

Extend the diagnostics codes to treat as information.
It takes effect in `[tool.robotcode-analyze.extend-modifiers]`, where it adds to the codes set so far,
for example in `robot.toml` when used in `.robot.toml`.

Examples:

```toml
[tool.robotcode-analyze.extend-modifiers]
extend-information = ["VariableNotFound", "multiple-keywords"]
```

## tool.robotcode-analyze.extend-modifiers.extend-warning {#tool-robotcode-analyze-extend-modifiers-extend-warning}

Type: `list[str] | None`

Extend the diagnostics codes to treat as warning.
It takes effect in `[tool.robotcode-analyze.extend-modifiers]`, where it adds to the codes set so far,
for example in `robot.toml` when used in `.robot.toml`.

Examples:

```toml
[tool.robotcode-analyze.extend-modifiers]
extend-warning = ["VariableNotFound", "multiple-keywords"]
```

## tool.robotcode-analyze.extend-modifiers.hint {#tool-robotcode-analyze-extend-modifiers-hint}

Type: `list[str] | None`

Specifies the diagnostics codes to treat as hint.

Examples:

```toml
[tool.robotcode-analyze.modifiers]
hint = ["VariableNotFound", "multiple-keywords"]
```

## tool.robotcode-analyze.extend-modifiers.ignore {#tool-robotcode-analyze-extend-modifiers-ignore}

Type: `list[str] | None`

Specifies the diagnostics codes to ignore.

Examples:

```toml
[tool.robotcode-analyze.modifiers]
ignore = ["VariableNotFound", "multiple-keywords"]
```

## tool.robotcode-analyze.extend-modifiers.information {#tool-robotcode-analyze-extend-modifiers-information}

Type: `list[str] | None`

Specifies the diagnostics codes to treat as information.

Examples:

```toml
[tool.robotcode-analyze.modifiers]
information = ["VariableNotFound", "multiple-keywords"]
```

## tool.robotcode-analyze.extend-modifiers.warning {#tool-robotcode-analyze-extend-modifiers-warning}

Type: `list[str] | None`

Specifies the diagnostics codes to treat as warning.

Examples:

```toml
[tool.robotcode-analyze.modifiers]
warning = ["VariableNotFound", "multiple-keywords"]
```

## tool.robotcode-analyze.global-library-search-order {#tool-robotcode-analyze-global-library-search-order}

Type: `list[str] | None`

Specifies a global [search order](https://robotframework.org/robotframework/latest/RobotFrameworkUserGuide.html#specifying-explicit-priority-between-libraries-and-resources)
for libraries and resources.
This is useful when you have libraries containing keywords with the same name. **RobotCode** is unable to
analyze the library search order in a file specified with
[`Set Library Search Order`](https://robotframework.org/robotframework/latest/libraries/BuiltIn.html#Set%20Library%20Search%20Order),
so you can define a global order here. Just make sure to call the `Set Library Search Order`
keyword somewhere in your robot file or internally in your library.

## tool.robotcode-analyze.load-library-timeout {#tool-robotcode-analyze-load-library-timeout}

Type: `int | None`

Specifies the timeout in seconds for loading (importing) libraries and variable files during
analysis. Increase this if your libraries perform heavy initialization (network calls, large
dependency graphs, model loading, etc.).

Must be > 0 when set. If you omit this key, RobotCode will instead look for the environment
variable `ROBOTCODE_LOAD_LIBRARY_TIMEOUT`; otherwise it will use the internal default `10`.

Examples:

```toml
[tool.robotcode-analyze]
# Fast fail if libraries normally import in < 2s
load_library_timeout = 5
```

```toml
[tool.robotcode-analyze]
# Allow heavy bootstrap (e.g. Selenium + large resource trees)
load_library_timeout = 30
```

```toml
[tool.robotcode-analyze]
# Omit to use default
# load_library_timeout = 15
```

## tool.robotcode-analyze.modifiers {#tool-robotcode-analyze-modifiers}

Type: `ModifiersConfig | None`

Defines the modifiers for the analysis.

Examples:

```toml
[tool.robotcode-analyze.modifiers]
ignore = ["VariableNotFound"]
hint = ["KeywordNotFound"]
information = ["MultipleKeywords"]
```

## tool.robotcode-analyze.modifiers.error {#tool-robotcode-analyze-modifiers-error}

Type: `list[str] | None`

Specifies the diagnostics codes to treat as errors.

Examples:

```toml
[tool.robotcode-analyze.modifiers]
error = ["VariableNotFound", "multiple-keywords"]
```

## tool.robotcode-analyze.modifiers.extend-error {#tool-robotcode-analyze-modifiers-extend-error}

Type: `list[str] | None`

Extend the diagnostics codes to treat as errors.
It takes effect in `[tool.robotcode-analyze.extend-modifiers]`, where it adds to the codes set so far,
for example in `robot.toml` when used in `.robot.toml`.

Examples:

```toml
[tool.robotcode-analyze.extend-modifiers]
extend-error = ["VariableNotFound", "multiple-keywords"]
```

## tool.robotcode-analyze.modifiers.extend-hint {#tool-robotcode-analyze-modifiers-extend-hint}

Type: `list[str] | None`

Extend the diagnostics codes to treat as hint.
It takes effect in `[tool.robotcode-analyze.extend-modifiers]`, where it adds to the codes set so far,
for example in `robot.toml` when used in `.robot.toml`.

Examples:

```toml
[tool.robotcode-analyze.extend-modifiers]
extend-hint = ["VariableNotFound", "multiple-keywords"]
```

## tool.robotcode-analyze.modifiers.extend-ignore {#tool-robotcode-analyze-modifiers-extend-ignore}

Type: `list[str] | None`

Extend the diagnostics codes to ignore.
It takes effect in `[tool.robotcode-analyze.extend-modifiers]`, where it adds to the codes set so far,
for example in `robot.toml` when used in `.robot.toml`.

Examples:

```toml
[tool.robotcode-analyze.extend-modifiers]
extend-ignore = ["VariableNotFound", "multiple-keywords"]
```

## tool.robotcode-analyze.modifiers.extend-information {#tool-robotcode-analyze-modifiers-extend-information}

Type: `list[str] | None`

Extend the diagnostics codes to treat as information.
It takes effect in `[tool.robotcode-analyze.extend-modifiers]`, where it adds to the codes set so far,
for example in `robot.toml` when used in `.robot.toml`.

Examples:

```toml
[tool.robotcode-analyze.extend-modifiers]
extend-information = ["VariableNotFound", "multiple-keywords"]
```

## tool.robotcode-analyze.modifiers.extend-warning {#tool-robotcode-analyze-modifiers-extend-warning}

Type: `list[str] | None`

Extend the diagnostics codes to treat as warning.
It takes effect in `[tool.robotcode-analyze.extend-modifiers]`, where it adds to the codes set so far,
for example in `robot.toml` when used in `.robot.toml`.

Examples:

```toml
[tool.robotcode-analyze.extend-modifiers]
extend-warning = ["VariableNotFound", "multiple-keywords"]
```

## tool.robotcode-analyze.modifiers.hint {#tool-robotcode-analyze-modifiers-hint}

Type: `list[str] | None`

Specifies the diagnostics codes to treat as hint.

Examples:

```toml
[tool.robotcode-analyze.modifiers]
hint = ["VariableNotFound", "multiple-keywords"]
```

## tool.robotcode-analyze.modifiers.ignore {#tool-robotcode-analyze-modifiers-ignore}

Type: `list[str] | None`

Specifies the diagnostics codes to ignore.

Examples:

```toml
[tool.robotcode-analyze.modifiers]
ignore = ["VariableNotFound", "multiple-keywords"]
```

## tool.robotcode-analyze.modifiers.information {#tool-robotcode-analyze-modifiers-information}

Type: `list[str] | None`

Specifies the diagnostics codes to treat as information.

Examples:

```toml
[tool.robotcode-analyze.modifiers]
information = ["VariableNotFound", "multiple-keywords"]
```

## tool.robotcode-analyze.modifiers.warning {#tool-robotcode-analyze-modifiers-warning}

Type: `list[str] | None`

Specifies the diagnostics codes to treat as warning.

Examples:

```toml
[tool.robotcode-analyze.modifiers]
warning = ["VariableNotFound", "multiple-keywords"]
```

## tool.robotcode-analyze.semantic-model {#tool-robotcode-analyze-semantic-model}

Type: `bool | None`

Enable the experimental Semantic Model for code analysis. When enabled, LSP features
use the new SemanticAnalyzer instead of the legacy NamespaceAnalyzer. This provides
richer analysis including static resolution of nested variables and improved semantic
highlighting.

**This is experimental and may change without notice.**

Can also be set via VS Code setting `robotcode.experimental.semanticModel`.
If set in both places, either `true` value enables the feature.

Examples:

```toml
[tool.robotcode-analyze]
semantic-model = true
```

## variable-files {#variable-files}

Type: `list[str | StringExpression] | None`

Python or YAML file file to read variables from.
Possible arguments to the variable file can be given
after the path using colon or semicolon as separator.

Examples:

```toml
variable-files = ["path/vars.yaml", "environment.py:testing"]
```

corresponds to the `-V --variablefile path *` option of _robot_

## variables {#variables}

Type: `dict[str, str | StringExpression] | None`

Set variables in the test data. Only scalar
variables with string value are supported and name is
given without `${}`. See --variablefile for a more
powerful variable setting mechanism.

Examples:

```toml
# sets ${name} to "Robot"
[variables]
name = "Robot"
```

corresponds to the `-v --variable name:value *` option of _robot_

## wrapper {#wrapper}

Type: `list[str | StringExpression] | None`

Command prefix the test run is executed through (the actual
`robotcode` command line is appended to it), e.g. to bring up the
services, servers, mocks or session the tests need around them. For
plain environment variables use `env` instead. The selected
profile's `env` is applied first, so the wrapper can rely on it.

Examples:
```toml
[profiles.integration]
wrapper = ["./with-test-services.sh"]
# or a ready-made tool, e.g. ["xvfb-run", "-a"] for headless UI tests
```

## xunit {#xunit}

Type: `str | StringExpression | None`

xUnit compatible result file. Not created unless this
option is specified.

Examples:

```toml
xunit = "xunit.xml"
```

corresponds to the `-x --xunit file` option of _robot_
