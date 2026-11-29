import dataclasses
import datetime
import fnmatch
import os
import pathlib
import platform
import re
from dataclasses import dataclass
from enum import Enum
from pathlib import Path
from typing import (
    Any,
    Callable,
    Dict,
    List,
    Literal,
    Optional,
    Set,
    Tuple,
    Union,
    get_type_hints,
)

import tomli_w
from typing_extensions import Self

from robotcode.core.utils.dataclasses import (
    TypeValidationError,
    ValidateMixin,
    as_dict,
    validate_types,
)
from robotcode.core.utils.safe_eval import safe_eval

EXTEND_PREFIX = "extend_"
EXTEND_PREFIX_LEN = len(EXTEND_PREFIX)


class Flag(str, Enum):
    ON = "on"
    OFF = "off"
    DEFAULT = "default"

    def __str__(self) -> str:
        return self.value

    def __bool__(self) -> bool:
        if self == Flag.ON:
            return True

        return False


def field(
    *args: Any,
    description: Optional[str] = None,
    robot_name: Optional[str] = None,
    robot_short_name: Optional[str] = None,
    robot_is_flag: Optional[bool] = None,
    robot_flag_default: Optional[bool] = None,
    robot_priority: Optional[int] = None,
    alias: Optional[str] = None,
    convert: Optional[Callable[[Any, Any], Any]] = None,
    no_default: bool = False,
    **kwargs: Any,
) -> Any:
    metadata = kwargs.get("metadata", {})
    if description:
        metadata["description"] = "\n".join(line.strip() for line in description.splitlines())

    if convert is not None:
        metadata["convert"] = convert

    if robot_name is not None:
        metadata["robot_name"] = robot_name

    if robot_short_name is not None:
        metadata["robot_short_name"] = robot_short_name

    if robot_is_flag is not None:
        metadata["robot_is_flag"] = robot_is_flag

    if robot_flag_default is not None:
        metadata["robot_flag_default"] = robot_flag_default

    if robot_priority is not None:
        metadata["robot_priority"] = robot_priority

    if alias is not None:
        metadata["alias"] = alias
        metadata["_apischema_alias"] = alias

    if metadata:
        kwargs["metadata"] = metadata

    if "default_factory" not in kwargs and not no_default:
        kwargs["default"] = None

    return dataclasses.field(*args, **kwargs)


class EvaluationError(ValueError):
    """Evaluation error."""

    def __init__(self, expression: str, message: str):
        super().__init__(f"Evaluation of {expression!r} failed: {message}")
        self.expr = expression


SAFE_GLOBALS = {
    "environ": os.environ,
    "re": re,
    "platform": platform,
    "datetime": datetime.datetime,
    "date": datetime.date,
    "time": datetime.time,
    "timedelta": datetime.timedelta,
    "timezone": datetime.timezone,
    "Path": pathlib.Path,
}


@dataclass
class Expression:
    """Expression to evaluate."""

    expr: str = field(
        description="""\
            Expression to evaluate. This must be a Python "eval" expression.
            Only certain names are available, to keep expressions simple queries.
            This is not a sandbox: like the rest of the project, the configuration must come from a trusted source.

            Examples:
            ```toml
            expr = "re.match(r'^\\d+$', environ.get('TEST_VAR', ''))"
            expr = "platform.system() == 'Linux'"
            expr = "Path.cwd() / 'app'"
            ```

            Allowed global names (the name and the corresponding python module/name):

            - `environ` -> os.environ
            - `re` -> re
            - `platform` -> platform
            - `datetime` -> datetime.datetime
            - `date` -> datetime.date
            - `time` -> datetime.time
            - `timedelta` -> datetime.timedelta
            - `timezone` -> datetime.timezone
            - `Path` -> pathlib.Path
            """,
        no_default=True,
    )

    def evaluate(self) -> Any:
        try:
            return safe_eval(self.expr, SAFE_GLOBALS)
        except Exception as e:
            raise EvaluationError(self.expr, f"{type(e).__name__}: {e}") from e


@dataclass
class StringExpression(Expression):
    """Expression to evaluate to a string."""

    def evaluate(self) -> str:
        result = super().evaluate()
        if result is None:
            return ""

        return str(result)

    def __str__(self) -> str:
        return self.evaluate()


@dataclass
class Condition:
    """Condition to evaluate."""

    if_: str = field(
        description="""\
            Condition to evaluate. This must be a Python "eval" expression.
            Only certain names are available, to keep expressions simple queries.
            This is not a sandbox: like the rest of the project, the configuration must come from a trusted source.

            Examples:
            ```toml
            if = "re.match(r'^\\d+$', environ.get('TEST_VAR', ''))"
            if = "platform.system() == 'Linux'"
            ```

            see also `expr` for allowed global names.
            """,
        alias="if",
        no_default=True,
    )

    def evaluate(self) -> bool:
        try:
            return bool(safe_eval(self.if_, SAFE_GLOBALS))
        except Exception as e:
            raise EvaluationError(self.if_, str(e)) from e

    def __bool__(self) -> bool:
        return self.evaluate()


@dataclass()
class NamePattern(ValidateMixin):
    """Name pattern to match."""

    name: str = field(
        description="""\
            Name pattern to match. This is a glob pattern, where ``*`` matches any number of characters
            """,
        no_default=True,
    )

    def __str__(self) -> str:
        return f"name:{self.name}"


@dataclass()
class TagPattern(ValidateMixin):
    """Tag pattern to match."""

    tag: str = field(
        description="""\
            Tag pattern to match. This is a glob pattern, where ``*`` matches any number of characters
            """,
        no_default=True,
    )

    def __str__(self) -> str:
        return f"tag:{self.tag}"


@dataclass
class BaseOptions(ValidateMixin):
    @classmethod
    def _encode_case(cls, s: str) -> str:
        return s.replace("_", "-")

    @classmethod
    def _decode_case(cls, s: str) -> str:
        return s.replace("-", "_")

    @staticmethod
    def _verified_value(name: str, value: Any, types: Union[type, Tuple[type, ...]], target: Any) -> Any:
        errors = validate_types(types, value)
        if errors:
            raise TypeValidationError(
                "Dataclass Type Validation Error",
                target=target,
                errors={name: errors},
            )
        return value

    def evaluated(
        self,
        verbose_callback: Optional[Callable[[Union[str, Callable[[], Any]]], None]] = None,
        error_callback: Optional[Callable[[Union[str, Callable[[], Any]]], None]] = None,
    ) -> Self:
        if verbose_callback is not None:
            verbose_callback("Evaluating options")

        result = dataclasses.replace(self)
        for f in dataclasses.fields(result):
            try:
                if isinstance(getattr(result, f.name), Condition):
                    setattr(result, f.name, getattr(result, f.name).evaluate())
                elif isinstance(getattr(result, f.name), Expression):
                    setattr(result, f.name, getattr(result, f.name).evaluate())
                elif isinstance(getattr(result, f.name), list):
                    setattr(
                        result,
                        f.name,
                        [e.evaluate() if isinstance(e, Expression) else e for e in getattr(result, f.name)],
                    )
                elif isinstance(getattr(result, f.name), dict):
                    setattr(
                        result,
                        f.name,
                        {
                            k: e.evaluate() if isinstance(e, Expression) else e
                            for k, e in getattr(result, f.name).items()
                        },
                    )
            except EvaluationError as e:
                message = f"Evaluation of '{f.name}' failed: {type(e).__name__}: {e}"
                if error_callback is None:
                    raise ValueError(message) from e
                error_callback(message)

        return result

    def add_options(self, config: "BaseOptions", combine_extends: bool = False) -> None:
        type_hints = get_type_hints(type(self))
        base_field_names = [f.name for f in dataclasses.fields(self)]

        # A setting replaces the value before it and its `extend-` setting adds to it, so the settings come first.
        for f in sorted(dataclasses.fields(config), key=lambda f: f.name.startswith(EXTEND_PREFIX)):
            if f.name.startswith(EXTEND_PREFIX):
                if f.name not in base_field_names:
                    continue

                new = self._verified_value(
                    f.name,
                    getattr(config, f.name),
                    type_hints[f.name[EXTEND_PREFIX_LEN:]],
                    config,
                )
                if new is None:
                    continue

                # In a profile from `extend-profiles`, an `extend-` setting adds to the setting of the profile it
                # extends; only if that profile has none does it stay an `extend-` setting of the profile.
                old_field_name = (
                    f.name
                    if combine_extends and getattr(self, f.name[EXTEND_PREFIX_LEN:], None) is None
                    else f.name[EXTEND_PREFIX_LEN:]
                )

                old = getattr(self, old_field_name)
                if old is None:
                    setattr(self, old_field_name, new)
                else:
                    if isinstance(old, dict):
                        if any(True for e in new.values() if isinstance(e, BaseOptions)):
                            for key, value in new.items():
                                if isinstance(value, BaseOptions) and key in old:
                                    old[key].add_options(value, True)
                                else:
                                    old[key] = value
                        else:
                            setattr(self, old_field_name, {**old, **new})
                    elif isinstance(old, list):
                        setattr(self, old_field_name, [*old, *new])
                    elif isinstance(old, tuple):
                        setattr(self, old_field_name, (*old, *new))
                    elif isinstance(old, BaseOptions):
                        # The tables of `rebot`, `libdoc` and `testdoc` keep an `extend-` setting that they don't set
                        # themselves, because the command adds the table to the settings outside of it. The tables of
                        # the analysis are read as they are, so there it becomes the setting.
                        old.add_options(new, isinstance(old, (RebotProfile, LibDocProfile, TestDocProfile)))
                    else:
                        setattr(self, old_field_name, new)
                continue

            if f.name not in base_field_names:
                continue

            if combine_extends:
                if EXTEND_PREFIX + f.name in base_field_names and getattr(config, f.name, None) is not None:
                    setattr(self, EXTEND_PREFIX + f.name, None)

            new = self._verified_value(f.name, getattr(config, f.name), type_hints[f.name], config)
            if new is not None:
                setattr(self, f.name, new)


@dataclass
class RobotBaseOptions(BaseOptions):
    """Base class for all options."""

    def build_command_line(self) -> List[str]:
        """Build the arguments to pass to Robot Framework."""
        result = []

        sorted_fields = sorted(
            (f for f in dataclasses.fields(self) if f.metadata.get("robot_priority", -1) > -1),
            key=lambda f: f.metadata.get("robot_priority", 0),
        )

        def append_name(field: "dataclasses.Field[Any]", add_flag: Optional[str] = None) -> None:
            if "robot_short_name" in field.metadata and not add_flag:
                result.append(f"-{field.metadata['robot_short_name']}")
            elif "robot_name" in field.metadata:
                result.append(f"--{'no' if add_flag else ''}{field.metadata['robot_name']}")

        for field in sorted_fields:
            try:
                value = getattr(self, field.name)
                if value is None:
                    continue

                if field.metadata.get("robot_is_flag", False):
                    if value is None or value == Flag.DEFAULT:
                        continue

                    append_name(
                        field,
                        bool(value) != field.metadata.get("robot_flag_default", True),
                    )

                    continue

                if isinstance(value, list):
                    for item in value:
                        append_name(field)
                        if isinstance(item, dict):
                            for k, v in item.items():
                                result.append(f"{k}:{v}")
                        else:
                            result.append(str(item))
                elif isinstance(value, dict):
                    for key, item in value.items():
                        append_name(field)
                        if isinstance(item, list):
                            str_item = [str(i) for i in item]
                            separator = ";" if any(True for s in str_item if ":" in s) else ":"
                            result.append(f"{key}{separator if item else ''}{separator.join(str_item)}")
                        else:
                            result.append(f"{key}:{item}")
                else:
                    append_name(field)
                    result.append(str(value))
            except EvaluationError as e:
                raise ValueError(f"Evaluation of '{field.name}' failed: {e!s}") from e

        return result


# start generated code


@dataclass
class CommonOptions(RobotBaseOptions):
    """Common options for all _robot_ commands."""

    console_colors: Optional[Literal["auto", "on", "ansi", "off"]] = field(
        description="""\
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
            """,
        robot_name="consolecolors",
        robot_priority=500,
        robot_short_name="C",
        alias="console-colors",
    )
    console_links: Optional[Literal["auto", "off"]] = field(
        description="""\
            Control making paths to results files hyperlinks.

            **auto:** use links when colors are enabled (default)

            **off:** disable links unconditionally

            Examples:

            ```toml
            console-links = "off"
            ```

            corresponds to the `--consolelinks auto|off` option of _robot_
            """,
        robot_name="consolelinks",
        robot_priority=500,
        alias="console-links",
    )
    doc: Optional[Union[str, StringExpression]] = field(
        description="""\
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
            """,
        robot_name="doc",
        robot_priority=500,
        robot_short_name="D",
    )
    excludes: Optional[List[Union[str, StringExpression]]] = field(
        description="""\
            Select test cases not to run by tag. These tests are
            not run even if included with --include. Tags are
            matched using same rules as with --include.

            Examples:

            ```toml
            excludes = ["smoke", "wip*"]
            ```

            corresponds to the `-e --exclude tag *` option of _robot_
            """,
        robot_name="exclude",
        robot_priority=500,
        robot_short_name="e",
    )
    expand_keywords: Optional[List[Union[str, NamePattern, TagPattern]]] = field(
        description="""\
            Matching keywords will be automatically expanded in
            the log file. Matching against keyword name or tags
            work using same rules as with --removekeywords.

            Examples:

            ```toml
            expand-keywords = ["name:BuiltIn.Log", "tag:expand"]
            ```

            corresponds to the `--expandkeywords name:<pattern>|tag:<pattern> *` option of _robot_
            """,
        robot_name="expandkeywords",
        robot_priority=500,
        alias="expand-keywords",
    )
    flatten_keywords: Optional[List[Union[str, Literal["for", "while", "iteration"], NamePattern, TagPattern]]] = field(
        description="""\
            Flattens matching keywords in the generated log file.
            Matching keywords get all log messages from their
            child keywords and children are discarded otherwise.

            **for:** flatten FOR loops fully

            **while:** flatten WHILE loops fully

            **iteration:** flatten FOR/WHILE loop iterations

            **foritem:** deprecated alias for `iteration`

            **name:\\<pattern>:** flatten matched keywords using same
            matching rules as with
            `--removekeywords name:<pattern>`

            **tag:\\<pattern>:** flatten matched keywords using same
            matching rules as with
            `--removekeywords tag:<pattern>`

            Examples:

            ```toml
            flatten-keywords = ["for", "name:Lib.HugeKw", "tag:flatten"]
            ```

            corresponds to the `--flattenkeywords for|while|iteration|name:<pattern>|tag:<pattern> *` option of _robot_
            """,
        robot_name="flattenkeywords",
        robot_priority=500,
        alias="flatten-keywords",
    )
    includes: Optional[List[Union[str, StringExpression]]] = field(
        description="""\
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
            """,
        robot_name="include",
        robot_priority=500,
        robot_short_name="i",
    )
    legacy_output: Union[bool, Flag, None] = field(
        description="""\
            Create XML output file in format compatible with
            Robot Framework 6.x and earlier.

            Examples:

            ```toml
            legacy-output = true
            ```

            corresponds to the `--legacyoutput` option of _robot_
            """,
        robot_name="legacyoutput",
        robot_priority=500,
        robot_is_flag=True,
        alias="legacy-output",
    )
    log: Optional[Union[str, StringExpression]] = field(
        description="""\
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
            """,
        robot_name="log",
        robot_priority=500,
        robot_short_name="l",
    )
    log_title: Optional[Union[str, StringExpression]] = field(
        description="""\
            Title for the generated log file. The default title
            is `<SuiteName> Log`.

            Examples:

            ```toml
            log-title = "My Project Log"
            ```

            corresponds to the `--logtitle title` option of _robot_
            """,
        robot_name="logtitle",
        robot_priority=500,
        alias="log-title",
    )
    metadata: Optional[Dict[str, Union[str, StringExpression]]] = field(
        description="""\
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
            """,
        robot_name="metadata",
        robot_priority=500,
        robot_short_name="M",
    )
    name: Optional[Union[str, StringExpression]] = field(
        description="""\
            Set the name of the top level suite. By default the
            name is created based on the executed file or
            directory.

            Examples:

            ```toml
            name = "My Project"
            ```

            corresponds to the `-N --name name` option of _robot_
            """,
        robot_name="name",
        robot_priority=500,
        robot_short_name="N",
    )
    no_status_rc: Union[bool, Flag, None] = field(
        description="""\
            Sets the return code to zero regardless of failures
            in test cases. Error codes are returned normally.

            Examples:

            ```toml
            # always exit 0 regardless of failed tests
            no-status-rc = true
            ```

            corresponds to the `--nostatusrc` option of _robot_
            """,
        robot_name="statusrc",
        robot_priority=500,
        robot_is_flag=True,
        robot_flag_default=False,
        alias="no-status-rc",
    )
    output_dir: Optional[Union[str, StringExpression]] = field(
        description="""\
            Where to create output files. The default is the
            directory where tests are run from and the given path
            is considered relative to that unless it is absolute.

            Examples:

            ```toml
            output-dir = "results"
            ```

            corresponds to the `-d --outputdir dir` option of _robot_
            """,
        robot_name="outputdir",
        robot_priority=500,
        robot_short_name="d",
        alias="output-dir",
    )
    parse_include: Optional[List[Union[str, StringExpression]]] = field(
        description="""\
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
            """,
        robot_name="parseinclude",
        robot_priority=500,
        robot_short_name="I",
        alias="parse-include",
    )
    pre_rebot_modifiers: Optional[Dict[str, List[Union[str, StringExpression]]]] = field(
        description="""\
            Class to programmatically modify the result
            model before creating reports and logs. Accepts
            arguments the same way as with --listener.

            Examples:

            ```toml
            [pre-rebot-modifiers]
            "path/to/Modifier.py" = ["arg1"]
            ```

            corresponds to the `--prerebotmodifier modifier *` option of _robot_
            """,
        robot_name="prerebotmodifier",
        robot_priority=500,
        alias="pre-rebot-modifiers",
    )
    python_path: Optional[List[Union[str, StringExpression]]] = field(
        description="""\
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
            """,
        robot_name="pythonpath",
        robot_priority=500,
        robot_short_name="P",
        alias="python-path",
    )
    remove_keywords: Optional[List[Union[str, Literal["all", "passed", "for", "wuks"], NamePattern, TagPattern]]] = (
        field(
            description="""\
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

            **name:\\<pattern>:** remove data from keywords that match
            the given pattern. The pattern is matched
            against the full name of the keyword (e.g.
            'MyLib.Keyword', 'resource.Second Keyword'),
            is case, space, and underscore insensitive,
            and may contain `*`, `?` and `[]` wildcards.



            **tag:\\<pattern>:** remove data from keywords that match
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
            """,
            robot_name="removekeywords",
            robot_priority=500,
            alias="remove-keywords",
        )
    )
    report: Optional[Union[str, StringExpression]] = field(
        description="""\
            HTML report file. Can be disabled with `NONE`
            similarly as --log. Default: report.html

            Examples:

            ```toml
            report = "report.html"
            ```

            corresponds to the `-r --report file` option of _robot_
            """,
        robot_name="report",
        robot_priority=500,
        robot_short_name="r",
    )
    report_background: Optional[Union[str, StringExpression]] = field(
        description="""\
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
            """,
        robot_name="reportbackground",
        robot_priority=500,
        alias="report-background",
    )
    report_title: Optional[Union[str, StringExpression]] = field(
        description="""\
            Title for the generated report file. The default
            title is `<SuiteName> Report`.

            Examples:

            ```toml
            report-title = "My Project Report"
            ```

            corresponds to the `--reporttitle title` option of _robot_
            """,
        robot_name="reporttitle",
        robot_priority=500,
        alias="report-title",
    )
    rpa: Union[bool, Flag, None] = field(
        description="""\
            Turn on the generic automation mode. Mainly affects
            terminology so that "test" is replaced with "task"
            in logs and reports. By default the mode is got
            from test/task header in data files.

            Examples:

            ```toml
            rpa = true
            ```

            corresponds to the `--rpa` option of _robot_
            """,
        robot_name="rpa",
        robot_priority=500,
        robot_is_flag=True,
    )
    set_tag: Optional[List[Union[str, StringExpression]]] = field(
        description="""\
            Sets given tag(s) to all executed tests.

            Examples:

            ```toml
            set-tag = ["my-suite-tag", "ci"]
            ```

            corresponds to the `-G --settag tag *` option of _robot_
            """,
        robot_name="settag",
        robot_priority=500,
        robot_short_name="G",
        alias="set-tag",
    )
    split_log: Union[bool, Flag, None] = field(
        description="""\
            Split the log file into smaller pieces that open in
            browsers transparently.

            Examples:

            ```toml
            split-log = true
            ```

            corresponds to the `--splitlog` option of _robot_
            """,
        robot_name="splitlog",
        robot_priority=500,
        robot_is_flag=True,
        alias="split-log",
    )
    suites: Optional[List[Union[str, StringExpression]]] = field(
        description="""\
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
            """,
        robot_name="suite",
        robot_priority=500,
        robot_short_name="s",
    )
    suite_stat_level: Optional[int] = field(
        description="""\
            How many levels to show in `Statistics by Suite`
            in log and report. By default all suite levels are
            shown. Example:  --suitestatlevel 3

            Examples:

            ```toml
            suite-stat-level = 2
            ```

            corresponds to the `--suitestatlevel level` option of _robot_
            """,
        robot_name="suitestatlevel",
        robot_priority=500,
        alias="suite-stat-level",
    )
    tag_doc: Optional[Dict[str, Union[str, StringExpression]]] = field(
        description="""\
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
            """,
        robot_name="tagdoc",
        robot_priority=500,
        alias="tag-doc",
    )
    tag_stat_combine: Optional[List[Union[str, Dict[str, str]]]] = field(
        description="""\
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
            """,
        robot_name="tagstatcombine",
        robot_priority=500,
        alias="tag-stat-combine",
    )
    tag_stat_exclude: Optional[List[Union[str, StringExpression]]] = field(
        description="""\
            Exclude matching tags from `Statistics by Tag`.
            This option can be used with --tagstatinclude
            similarly as --exclude is used with --include.

            Examples:

            ```toml
            tag-stat-exclude = ["bug-*"]
            ```

            corresponds to the `--tagstatexclude tag *` option of _robot_
            """,
        robot_name="tagstatexclude",
        robot_priority=500,
        alias="tag-stat-exclude",
    )
    tag_stat_include: Optional[List[Union[str, StringExpression]]] = field(
        description="""\
            Include only matching tags in `Statistics by Tag`
            in log and report. By default all tags are shown.
            Given tag can be a pattern like with --include.

            Examples:

            ```toml
            tag-stat-include = ["owner-*", "feature-*"]
            ```

            corresponds to the `--tagstatinclude tag *` option of _robot_
            """,
        robot_name="tagstatinclude",
        robot_priority=500,
        alias="tag-stat-include",
    )
    tag_stat_link: Optional[Dict[str, Union[str, StringExpression]]] = field(
        description="""\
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
            """,
        robot_name="tagstatlink",
        robot_priority=500,
        alias="tag-stat-link",
    )
    tasks: Optional[List[Union[str, StringExpression]]] = field(
        description="""\
            Alias to --test. Especially applicable with --rpa.

            Examples:

            ```toml
            tasks = ["My Task", "Smoke*"]
            ```

            corresponds to the `--task name *` option of _robot_
            """,
        robot_name="task",
        robot_priority=500,
    )
    tests: Optional[List[Union[str, StringExpression]]] = field(
        description="""\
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
            """,
        robot_name="test",
        robot_priority=500,
        robot_short_name="t",
    )
    timestamp_outputs: Union[bool, Flag, None] = field(
        description="""\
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
            """,
        robot_name="timestampoutputs",
        robot_priority=500,
        robot_short_name="T",
        robot_is_flag=True,
        alias="timestamp-outputs",
    )
    xunit: Optional[Union[str, StringExpression]] = field(
        description="""\
            xUnit compatible result file. Not created unless this
            option is specified.

            Examples:

            ```toml
            xunit = "xunit.xml"
            ```

            corresponds to the `-x --xunit file` option of _robot_
            """,
        robot_name="xunit",
        robot_priority=500,
        robot_short_name="x",
    )


@dataclass
class CommonExtendOptions(RobotBaseOptions):
    """Extra common options for all _robot_ commands."""

    extend_excludes: Optional[List[Union[str, StringExpression]]] = field(
        description="""\
            Appends entries to the --exclude option.

            Select test cases not to run by tag. These tests are
            not run even if included with --include. Tags are
            matched using same rules as with --include.

            Examples:

            ```toml
            extend-excludes = ["smoke", "wip*"]
            ```

            corresponds to the `-e --exclude tag *` option of _robot_
            """,
        alias="extend-excludes",
    )
    extend_expand_keywords: Optional[List[Union[str, NamePattern, TagPattern]]] = field(
        description="""\
            Appends entries to the --expandkeywords option.

            Matching keywords will be automatically expanded in
            the log file. Matching against keyword name or tags
            work using same rules as with --removekeywords.

            Examples:

            ```toml
            extend-expand-keywords = ["name:BuiltIn.Log", "tag:expand"]
            ```

            corresponds to the `--expandkeywords name:<pattern>|tag:<pattern> *` option of _robot_
            """,
        alias="extend-expand-keywords",
    )
    extend_flatten_keywords: Optional[
        List[Union[str, Literal["for", "while", "iteration"], NamePattern, TagPattern]]
    ] = field(
        description="""\
            Appends entries to the --flattenkeywords option.

            Flattens matching keywords in the generated log file.
            Matching keywords get all log messages from their
            child keywords and children are discarded otherwise.

            **for:** flatten FOR loops fully

            **while:** flatten WHILE loops fully

            **iteration:** flatten FOR/WHILE loop iterations

            **foritem:** deprecated alias for `iteration`

            **name:\\<pattern>:** flatten matched keywords using same
            matching rules as with
            `--removekeywords name:<pattern>`

            **tag:\\<pattern>:** flatten matched keywords using same
            matching rules as with
            `--removekeywords tag:<pattern>`

            Examples:

            ```toml
            extend-flatten-keywords = ["for", "name:Lib.HugeKw", "tag:flatten"]
            ```

            corresponds to the `--flattenkeywords for|while|iteration|name:<pattern>|tag:<pattern> *` option of _robot_
            """,
        alias="extend-flatten-keywords",
    )
    extend_includes: Optional[List[Union[str, StringExpression]]] = field(
        description="""\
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
            """,
        alias="extend-includes",
    )
    extend_metadata: Optional[Dict[str, Union[str, StringExpression]]] = field(
        description="""\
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
            """,
        alias="extend-metadata",
    )
    extend_parse_include: Optional[List[Union[str, StringExpression]]] = field(
        description="""\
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
            """,
        alias="extend-parse-include",
    )
    extend_pre_rebot_modifiers: Optional[Dict[str, List[Union[str, StringExpression]]]] = field(
        description="""\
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
            """,
        alias="extend-pre-rebot-modifiers",
    )
    extend_python_path: Optional[List[Union[str, StringExpression]]] = field(
        description="""\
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
            """,
        alias="extend-python-path",
    )
    extend_remove_keywords: Optional[
        List[Union[str, Literal["all", "passed", "for", "wuks"], NamePattern, TagPattern]]
    ] = field(
        description="""\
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

            **name:\\<pattern>:** remove data from keywords that match
            the given pattern. The pattern is matched
            against the full name of the keyword (e.g.
            'MyLib.Keyword', 'resource.Second Keyword'),
            is case, space, and underscore insensitive,
            and may contain `*`, `?` and `[]` wildcards.



            **tag:\\<pattern>:** remove data from keywords that match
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
            """,
        alias="extend-remove-keywords",
    )
    extend_set_tag: Optional[List[Union[str, StringExpression]]] = field(
        description="""\
            Appends entries to the --settag option.

            Sets given tag(s) to all executed tests.

            Examples:

            ```toml
            extend-set-tag = ["my-suite-tag", "ci"]
            ```

            corresponds to the `-G --settag tag *` option of _robot_
            """,
        alias="extend-set-tag",
    )
    extend_suites: Optional[List[Union[str, StringExpression]]] = field(
        description="""\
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
            """,
        alias="extend-suites",
    )
    extend_tag_doc: Optional[Dict[str, Union[str, StringExpression]]] = field(
        description="""\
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
            """,
        alias="extend-tag-doc",
    )
    extend_tag_stat_combine: Optional[List[Union[str, Dict[str, str]]]] = field(
        description="""\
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
            """,
        alias="extend-tag-stat-combine",
    )
    extend_tag_stat_exclude: Optional[List[Union[str, StringExpression]]] = field(
        description="""\
            Appends entries to the --tagstatexclude option.

            Exclude matching tags from `Statistics by Tag`.
            This option can be used with --tagstatinclude
            similarly as --exclude is used with --include.

            Examples:

            ```toml
            extend-tag-stat-exclude = ["bug-*"]
            ```

            corresponds to the `--tagstatexclude tag *` option of _robot_
            """,
        alias="extend-tag-stat-exclude",
    )
    extend_tag_stat_include: Optional[List[Union[str, StringExpression]]] = field(
        description="""\
            Appends entries to the --tagstatinclude option.

            Include only matching tags in `Statistics by Tag`
            in log and report. By default all tags are shown.
            Given tag can be a pattern like with --include.

            Examples:

            ```toml
            extend-tag-stat-include = ["owner-*", "feature-*"]
            ```

            corresponds to the `--tagstatinclude tag *` option of _robot_
            """,
        alias="extend-tag-stat-include",
    )
    extend_tag_stat_link: Optional[Dict[str, Union[str, StringExpression]]] = field(
        description="""\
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
            """,
        alias="extend-tag-stat-link",
    )
    extend_tasks: Optional[List[Union[str, StringExpression]]] = field(
        description="""\
            Appends entries to the --task option.

            Alias to --test. Especially applicable with --rpa.

            Examples:

            ```toml
            extend-tasks = ["My Task", "Smoke*"]
            ```

            corresponds to the `--task name *` option of _robot_
            """,
        alias="extend-tasks",
    )
    extend_tests: Optional[List[Union[str, StringExpression]]] = field(
        description="""\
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
            """,
        alias="extend-tests",
    )


@dataclass
class RobotOptions(RobotBaseOptions):
    """Options for _robot_ command."""

    console: Optional[Union[str, Literal["verbose", "dotted", "quiet", "none"]]] = field(
        description="""\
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
            """,
        robot_name="console",
        robot_priority=500,
    )
    console_markers: Optional[Literal["auto", "on", "off"]] = field(
        description="""\
            Show markers on the console when top level
            keywords in a test case end. Values have same
            semantics as with --consolecolors.

            Examples:

            ```toml
            console-markers = "off"
            ```

            corresponds to the `-K --consolemarkers auto|on|off` option of _robot_
            """,
        robot_name="consolemarkers",
        robot_priority=500,
        robot_short_name="K",
        alias="console-markers",
    )
    console_width: Optional[int] = field(
        description="""\
            Width of the console output. Default is 78.

            Examples:

            ```toml
            console-width = 100
            ```

            corresponds to the `-W --consolewidth chars` option of _robot_
            """,
        robot_name="consolewidth",
        robot_priority=500,
        robot_short_name="W",
        alias="console-width",
    )
    debug_file: Optional[Union[str, StringExpression]] = field(
        description="""\
            Debug file written during execution. Not created
            unless this option is specified.

            Examples:

            ```toml
            debug-file = "debug.log"
            ```

            corresponds to the `-b --debugfile file` option of _robot_
            """,
        robot_name="debugfile",
        robot_priority=500,
        robot_short_name="b",
        alias="debug-file",
    )
    dotted: Union[bool, Flag, None] = field(
        description="""\
            Shortcut for `--console dotted`.

            Examples:

            ```toml
            dotted = true
            ```

            corresponds to the `-. --dotted` option of _robot_
            """,
        robot_name="dotted",
        robot_priority=500,
        robot_short_name=".",
        robot_is_flag=True,
    )
    dry_run: Union[bool, Flag, None] = field(
        description="""\
            Verifies test data and runs tests so that library
            keywords are not executed.

            Examples:

            ```toml
            dry-run = true
            ```

            corresponds to the `--dryrun` option of _robot_
            """,
        robot_name="dryrun",
        robot_priority=500,
        robot_is_flag=True,
        alias="dry-run",
    )
    exit_on_error: Union[bool, Flag, None] = field(
        description="""\
            Stops test execution if any error occurs when parsing
            test data, importing libraries, and so on.

            Examples:

            ```toml
            exit-on-error = true
            ```

            corresponds to the `--exitonerror` option of _robot_
            """,
        robot_name="exitonerror",
        robot_priority=500,
        robot_is_flag=True,
        alias="exit-on-error",
    )
    exit_on_failure: Union[bool, Flag, None] = field(
        description="""\
            Stops test execution if any test fails.

            Examples:

            ```toml
            exit-on-failure = true
            ```

            corresponds to the `-X --exitonfailure` option of _robot_
            """,
        robot_name="exitonfailure",
        robot_priority=500,
        robot_short_name="X",
        robot_is_flag=True,
        alias="exit-on-failure",
    )
    extensions: Optional[Union[str, StringExpression]] = field(
        description="""\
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
            """,
        robot_name="extension",
        robot_priority=500,
        robot_short_name="F",
    )
    languages: Optional[List[Union[str, StringExpression]]] = field(
        description="""\
            Activate localization. `lang` can be a name or a code
            of a built-in language, or a path or a module name of
            a custom language file.

            Examples:

            ```toml
            languages = ["German", "Finnish"]
            ```

            corresponds to the `--language lang *` option of _robot_
            """,
        robot_name="language",
        robot_priority=500,
    )
    listeners: Optional[Dict[str, List[Union[str, StringExpression]]]] = field(
        description="""\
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
            """,
        robot_name="listener",
        robot_priority=500,
    )
    log_level: Optional[Union[str, StringExpression]] = field(
        description="""\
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
            """,
        robot_name="loglevel",
        robot_priority=500,
        robot_short_name="L",
        alias="log-level",
    )
    max_assign_length: Optional[int] = field(
        description="""\
            Maximum number of characters to show in log
            when variables are assigned. Zero or negative values
            can be used to avoid showing assigned values at all.
            Default is 200.

            Examples:

            ```toml
            max-assign-length = 200
            ```

            corresponds to the `--maxassignlength characters` option of _robot_
            """,
        robot_name="maxassignlength",
        robot_priority=500,
        alias="max-assign-length",
    )
    max_error_lines: Optional[Union[int, Literal["NONE"]]] = field(
        description="""\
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
            """,
        robot_name="maxerrorlines",
        robot_priority=500,
        alias="max-error-lines",
    )
    output: Optional[Union[str, StringExpression]] = field(
        description="""\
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
            """,
        robot_name="output",
        robot_priority=500,
        robot_short_name="o",
    )
    parsers: Optional[Dict[str, List[Union[str, StringExpression]]]] = field(
        description="""\
            Custom parser class or module. Parser classes accept
            arguments the same way as with --listener.

            Examples:

            ```toml
            [parsers]
            MyParser = []
            "path/to/MyParser.py" = ["arg1", "arg2"]
            ```

            corresponds to the `--parser parser *` option of _robot_
            """,
        robot_name="parser",
        robot_priority=500,
    )
    pre_run_modifiers: Optional[Dict[str, List[Union[str, StringExpression]]]] = field(
        description="""\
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
            """,
        robot_name="prerunmodifier",
        robot_priority=500,
        alias="pre-run-modifiers",
    )
    quiet: Union[bool, Flag, None] = field(
        description="""\
            Shortcut for `--console quiet`.

            Examples:

            ```toml
            quiet = true
            ```

            corresponds to the `--quiet` option of _robot_
            """,
        robot_name="quiet",
        robot_priority=500,
        robot_is_flag=True,
    )
    randomize: Optional[Union[str, Literal["all", "suites", "tests", "none"]]] = field(
        description="""\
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
            """,
        robot_name="randomize",
        robot_priority=500,
    )
    re_run_failed: Optional[Union[str, StringExpression]] = field(
        description="""\
            Select failed tests from an earlier output file to be
            re-executed. Equivalent to selecting same tests
            individually using --test.

            Examples:

            ```toml
            re-run-failed = "output.xml"
            ```

            corresponds to the `-R --rerunfailed output` option of _robot_
            """,
        robot_name="rerunfailed",
        robot_priority=500,
        robot_short_name="R",
        alias="re-run-failed",
    )
    re_run_failed_suites: Optional[Union[str, StringExpression]] = field(
        description="""\
            Select failed suites from an earlier output
            file to be re-executed.

            Examples:

            ```toml
            re-run-failed-suites = "output.xml"
            ```

            corresponds to the `-S --rerunfailedsuites output` option of _robot_
            """,
        robot_name="rerunfailedsuites",
        robot_priority=500,
        robot_short_name="S",
        alias="re-run-failed-suites",
    )
    run_empty_suite: Union[bool, Flag, None] = field(
        description="""\
            Executes suite even if it contains no tests. Useful
            e.g. with --include/--exclude when it is not an error
            that no test matches the condition.

            Examples:

            ```toml
            run-empty-suite = true
            ```

            corresponds to the `--runemptysuite` option of _robot_
            """,
        robot_name="runemptysuite",
        robot_priority=500,
        robot_is_flag=True,
        alias="run-empty-suite",
    )
    skip: Optional[List[Union[str, StringExpression]]] = field(
        description="""\
            Tests having given tag will be skipped. Tag can be
            a pattern.

            Examples:

            ```toml
            skip = ["bug-*", "wip"]
            ```

            corresponds to the `--skip tag *` option of _robot_
            """,
        robot_name="skip",
        robot_priority=500,
    )
    skip_on_failure: Optional[List[Union[str, StringExpression]]] = field(
        description="""\
            Tests having given tag will be skipped if they fail.
            Tag can be a pattern

            Examples:

            ```toml
            skip-on-failure = ["unstable"]
            ```

            corresponds to the `--skiponfailure tag *` option of _robot_
            """,
        robot_name="skiponfailure",
        robot_priority=500,
        alias="skip-on-failure",
    )
    skip_teardown_on_exit: Union[bool, Flag, None] = field(
        description="""\
            Causes teardowns to be skipped if test execution is
            stopped prematurely.

            Examples:

            ```toml
            skip-teardown-on-exit = true
            ```

            corresponds to the `--skipteardownonexit` option of _robot_
            """,
        robot_name="skipteardownonexit",
        robot_priority=500,
        robot_is_flag=True,
        alias="skip-teardown-on-exit",
    )
    variables: Optional[Dict[str, Union[str, StringExpression]]] = field(
        description="""\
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
            """,
        robot_name="variable",
        robot_priority=500,
        robot_short_name="v",
    )
    variable_files: Optional[List[Union[str, StringExpression]]] = field(
        description="""\
            Python or YAML file file to read variables from.
            Possible arguments to the variable file can be given
            after the path using colon or semicolon as separator.

            Examples:

            ```toml
            variable-files = ["path/vars.yaml", "environment.py:testing"]
            ```

            corresponds to the `-V --variablefile path *` option of _robot_
            """,
        robot_name="variablefile",
        robot_priority=500,
        robot_short_name="V",
        alias="variable-files",
    )


@dataclass
class RobotExtendOptions(RobotBaseOptions):
    """Extra options for _robot_ command."""

    extend_languages: Optional[List[Union[str, StringExpression]]] = field(
        description="""\
            Appends entries to the --language option.

            Activate localization. `lang` can be a name or a code
            of a built-in language, or a path or a module name of
            a custom language file.

            Examples:

            ```toml
            extend-languages = ["German", "Finnish"]
            ```

            corresponds to the `--language lang *` option of _robot_
            """,
        alias="extend-languages",
    )
    extend_listeners: Optional[Dict[str, List[Union[str, StringExpression]]]] = field(
        description="""\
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
            """,
        alias="extend-listeners",
    )
    extend_parsers: Optional[Dict[str, List[Union[str, StringExpression]]]] = field(
        description="""\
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
            """,
        alias="extend-parsers",
    )
    extend_pre_run_modifiers: Optional[Dict[str, List[Union[str, StringExpression]]]] = field(
        description="""\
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
            """,
        alias="extend-pre-run-modifiers",
    )
    extend_skip: Optional[List[Union[str, StringExpression]]] = field(
        description="""\
            Appends entries to the --skip option.

            Tests having given tag will be skipped. Tag can be
            a pattern.

            Examples:

            ```toml
            extend-skip = ["bug-*", "wip"]
            ```

            corresponds to the `--skip tag *` option of _robot_
            """,
        alias="extend-skip",
    )
    extend_skip_on_failure: Optional[List[Union[str, StringExpression]]] = field(
        description="""\
            Appends entries to the --skiponfailure option.

            Tests having given tag will be skipped if they fail.
            Tag can be a pattern

            Examples:

            ```toml
            extend-skip-on-failure = ["unstable"]
            ```

            corresponds to the `--skiponfailure tag *` option of _robot_
            """,
        alias="extend-skip-on-failure",
    )
    extend_variables: Optional[Dict[str, Union[str, StringExpression]]] = field(
        description="""\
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
            """,
        alias="extend-variables",
    )
    extend_variable_files: Optional[List[Union[str, StringExpression]]] = field(
        description="""\
            Appends entries to the --variablefile option.

            Python or YAML file file to read variables from.
            Possible arguments to the variable file can be given
            after the path using colon or semicolon as separator.

            Examples:

            ```toml
            extend-variable-files = ["path/vars.yaml", "environment.py:testing"]
            ```

            corresponds to the `-V --variablefile path *` option of _robot_
            """,
        alias="extend-variable-files",
    )


@dataclass
class RebotOptions(RobotBaseOptions):
    """Options for _rebot_ command."""

    console: Optional[Union[str, Literal["verbose", "quiet", "none"]]] = field(
        description="""\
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
            """,
        robot_name="console",
        robot_priority=500,
    )
    end_time: Optional[Union[str, StringExpression]] = field(
        description="""\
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
            """,
        robot_name="endtime",
        robot_priority=500,
        alias="end-time",
    )
    log_level: Optional[Union[str, StringExpression]] = field(
        description="""\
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
            """,
        robot_name="loglevel",
        robot_priority=500,
        robot_short_name="L",
        alias="log-level",
    )
    merge: Union[bool, Flag, None] = field(
        description="""\
            When combining results, merge outputs together
            instead of putting them under a new top level suite.

            **Example:** rebot --merge orig.xml rerun.xml

            Examples:

            ```toml
            merge = true
            ```

            corresponds to the `-R --merge` option of _rebot_
            """,
        robot_name="merge",
        robot_priority=500,
        robot_short_name="R",
        robot_is_flag=True,
    )
    output: Optional[Union[str, StringExpression]] = field(
        description="""\
            XML output file. Not created unless this option is
            specified. Given path, similarly as paths given to
            --log, --report and --xunit, is relative to
            --outputdir unless given as an absolute path.

            Examples:

            ```toml
            output = "output.xml"
            ```

            corresponds to the `-o --output file` option of _rebot_
            """,
        robot_name="output",
        robot_priority=500,
        robot_short_name="o",
    )
    process_empty_suite: Union[bool, Flag, None] = field(
        description="""\
            Processes output also if the top level suite is
            empty. Useful e.g. with --include/--exclude when it
            is not an error that there are no matches.

            Examples:

            ```toml
            process-empty-suite = true
            ```

            corresponds to the `--processemptysuite` option of _rebot_
            """,
        robot_name="processemptysuite",
        robot_priority=500,
        robot_is_flag=True,
        alias="process-empty-suite",
    )
    quiet: Union[bool, Flag, None] = field(
        description="""\
            Shortcut for `--console quiet`.

            Examples:

            ```toml
            quiet = true
            ```

            corresponds to the `--quiet` option of _rebot_
            """,
        robot_name="quiet",
        robot_priority=500,
        robot_is_flag=True,
    )
    start_time: Optional[Union[str, StringExpression]] = field(
        description="""\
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
            """,
        robot_name="starttime",
        robot_priority=500,
        alias="start-time",
    )


@dataclass
class LibDocOptions(RobotBaseOptions):
    """Options for _libdoc_ command."""

    doc_format: Optional[Literal["ROBOT", "MARKDOWN", "HTML", "TEXT", "REST"]] = field(
        description="""\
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
            """,
        robot_name="docformat",
        robot_priority=500,
        robot_short_name="F",
        alias="doc-format",
    )
    format: Optional[Literal["HTML", "XML", "JSON", "LIBSPEC", "MARKDOWN"]] = field(
        description="""\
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
            """,
        robot_name="format",
        robot_priority=500,
        robot_short_name="f",
    )
    name: Optional[Union[str, StringExpression]] = field(
        description="""\
            Sets the name of the documented library or resource.

            Examples:

            ```toml
            name = "My Project"
            ```

            corresponds to the `-n --name name` option of _libdoc_
            """,
        robot_name="name",
        robot_priority=500,
        robot_short_name="n",
    )
    python_path: Optional[List[Union[str, StringExpression]]] = field(
        description="""\
            Additional locations where to search for libraries
            and resources.

            Examples:

            ```toml
            python-path = ["libs/", "/opt/libs", "libraries.zip"]
            ```

            corresponds to the `-P --pythonpath path *` option of _libdoc_
            """,
        robot_name="pythonpath",
        robot_priority=500,
        robot_short_name="P",
        alias="python-path",
    )
    quiet: Union[bool, Flag, None] = field(
        description="""\
            Do not print the path of the generated output file
            to the console.

            Examples:

            ```toml
            quiet = true
            ```

            corresponds to the `--quiet` option of _libdoc_
            """,
        robot_name="quiet",
        robot_priority=500,
        robot_is_flag=True,
    )
    spec_doc_format: Optional[Literal["RAW", "HTML"]] = field(
        description="""\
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
            """,
        robot_name="specdocformat",
        robot_priority=500,
        robot_short_name="s",
        alias="spec-doc-format",
    )
    theme: Optional[Literal["DARK", "LIGHT", "NONE"]] = field(
        description="""\
            Use dark or light HTML theme. If this option is not
            used, or the value is NONE, the theme is selected
            based on the browser color scheme. New in RF 6.0.

            Examples:

            ```toml
            theme = "DARK"
            ```

            corresponds to the `--theme DARK|LIGHT|NONE` option of _libdoc_
            """,
        robot_name="theme",
        robot_priority=500,
    )


@dataclass
class LibDocExtendOptions(RobotBaseOptions):
    """Extra options for _libdoc_ command."""

    extend_python_path: Optional[List[Union[str, StringExpression]]] = field(
        description="""\
            Appends entries to the --pythonpath option.

            Additional locations where to search for libraries
            and resources.

            Examples:

            ```toml
            extend-python-path = ["libs/", "/opt/libs", "libraries.zip"]
            ```

            corresponds to the `-P --pythonpath path *` option of _libdoc_
            """,
        alias="extend-python-path",
    )


@dataclass
class TestDocOptions(RobotBaseOptions):
    """Options for _testdoc_ command."""

    doc: Optional[Union[str, StringExpression]] = field(
        description="""\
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
            """,
        robot_name="doc",
        robot_priority=500,
        robot_short_name="D",
    )
    excludes: Optional[List[Union[str, StringExpression]]] = field(
        description="""\
            Exclude tests by tags.

            Examples:

            ```toml
            excludes = ["smoke", "wip*"]
            ```

            corresponds to the `-e --exclude tag *` option of _testdoc_
            """,
        robot_name="exclude",
        robot_priority=500,
        robot_short_name="e",
    )
    includes: Optional[List[Union[str, StringExpression]]] = field(
        description="""\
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
            """,
        robot_name="include",
        robot_priority=500,
        robot_short_name="i",
    )
    metadata: Optional[Dict[str, Union[str, StringExpression]]] = field(
        description="""\
            Set/override metadata of the top level suite.

            Examples:

            ```toml
            [metadata]
            Version = "1.2"
            # value can be read from a file (same rules as --doc)
            ReleaseNotes = "release_notes.txt"
            ```

            corresponds to the `-M --metadata name:value *` option of _testdoc_
            """,
        robot_name="metadata",
        robot_priority=500,
        robot_short_name="M",
    )
    name: Optional[Union[str, StringExpression]] = field(
        description="""\
            Override the name of the top level suite.

            Examples:

            ```toml
            name = "My Project"
            ```

            corresponds to the `-N --name name` option of _testdoc_
            """,
        robot_name="name",
        robot_priority=500,
        robot_short_name="N",
    )
    set_tag: Optional[List[Union[str, StringExpression]]] = field(
        description="""\
            Set given tag(s) to all test cases.

            Examples:

            ```toml
            set-tag = ["my-suite-tag", "ci"]
            ```

            corresponds to the `-G --settag tag *` option of _testdoc_
            """,
        robot_name="settag",
        robot_priority=500,
        robot_short_name="G",
        alias="set-tag",
    )
    suites: Optional[List[Union[str, StringExpression]]] = field(
        description="""\
            Include suites by name.

            Examples:

            ```toml
            # match a suite by name or by parent.child path
            suites = ["MySuite", "Tests.SubSuite"]
            ```

            corresponds to the `-s --suite name *` option of _testdoc_
            """,
        robot_name="suite",
        robot_priority=500,
        robot_short_name="s",
    )
    tests: Optional[List[Union[str, StringExpression]]] = field(
        description="""\
            Include tests by name.

            Examples:

            ```toml
            tests = ["My Test", "Smoke*"]
            ```

            corresponds to the `-t --test name *` option of _testdoc_
            """,
        robot_name="test",
        robot_priority=500,
        robot_short_name="t",
    )
    title: Optional[Union[str, StringExpression]] = field(
        description="""\
            Set the title of the generated documentation.
            Underscores in the title are converted to spaces.
            The default title is the name of the top level suite.

            Examples:

            ```toml
            title = "My Library"
            ```

            corresponds to the `-T --title title` option of _testdoc_
            """,
        robot_name="title",
        robot_priority=500,
        robot_short_name="T",
    )


@dataclass
class TestDocExtendOptions(RobotBaseOptions):
    """Extra options for _testdoc_ command."""

    extend_excludes: Optional[List[Union[str, StringExpression]]] = field(
        description="""\
            Appends entries to the --exclude option.

            Exclude tests by tags.

            Examples:

            ```toml
            extend-excludes = ["smoke", "wip*"]
            ```

            corresponds to the `-e --exclude tag *` option of _testdoc_
            """,
        alias="extend-excludes",
    )
    extend_includes: Optional[List[Union[str, StringExpression]]] = field(
        description="""\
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
            """,
        alias="extend-includes",
    )
    extend_metadata: Optional[Dict[str, Union[str, StringExpression]]] = field(
        description="""\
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
            """,
        alias="extend-metadata",
    )
    extend_set_tag: Optional[List[Union[str, StringExpression]]] = field(
        description="""\
            Appends entries to the --settag option.

            Set given tag(s) to all test cases.

            Examples:

            ```toml
            extend-set-tag = ["my-suite-tag", "ci"]
            ```

            corresponds to the `-G --settag tag *` option of _testdoc_
            """,
        alias="extend-set-tag",
    )
    extend_suites: Optional[List[Union[str, StringExpression]]] = field(
        description="""\
            Appends entries to the --suite option.

            Include suites by name.

            Examples:

            ```toml
            # match a suite by name or by parent.child path
            extend-suites = ["MySuite", "Tests.SubSuite"]
            ```

            corresponds to the `-s --suite name *` option of _testdoc_
            """,
        alias="extend-suites",
    )
    extend_tests: Optional[List[Union[str, StringExpression]]] = field(
        description="""\
            Appends entries to the --test option.

            Include tests by name.

            Examples:

            ```toml
            extend-tests = ["My Test", "Smoke*"]
            ```

            corresponds to the `-t --test name *` option of _testdoc_
            """,
        alias="extend-tests",
    )


# end generated code


@dataclass
class RebotProfile(RebotOptions, CommonOptions, CommonExtendOptions):
    """Profile for _rebot_ command."""


@dataclass
class LibDocProfile(LibDocOptions, LibDocExtendOptions):
    """Profile for _libdoc_ command."""


@dataclass
class TestDocProfile(TestDocOptions, TestDocExtendOptions):
    """Profile for _testdoc_ command."""


@dataclass
class RobotBaseProfile(CommonOptions, CommonExtendOptions, RobotOptions, RobotExtendOptions):
    """Base profile for Robot Framework."""

    args: Optional[List[str]] = field(
        description="""\
            Arguments to be passed to _robot_.

            Examples:
            ```toml
            args = ["-t", "abc"]
            ```
            """,
        robot_priority=1000,
    )
    paths: Union[str, List[str], None] = field(
        description="""\
            Specifies the paths where robot/robotcode should discover tests.
            If no paths are given at the command line this value is used.

            Examples:
            ```toml
            paths = ["tests"]
            ```

            Corresponds to the `paths` argument of __robot__.
            """
    )
    env: Optional[Dict[str, Union[str, StringExpression]]] = field(
        description="""\
            Define environment variables to be set before running tests.

            Examples:
            ```toml
            [env]
            TEST_VAR = "test"
            SECRET = "password"
            ```
            """
    )

    wrapper: Optional[List[Union[str, StringExpression]]] = field(
        description="""\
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
            """,
    )

    rebot: Optional[RebotProfile] = field(
        description="""\
            Options to be passed to _rebot_. They win over the settings outside
            of this table. Of those, _rebot_ gets the ones that Robot Framework
            itself passes from _robot_ to _rebot_ after a run, so not
            `includes`, `excludes`, `tests`, `suites`, `parse-include`, `name`,
            `doc`, `metadata`, `set-tag`, `output`, `log-level`,
            `timestamp-outputs`, `console` and `quiet`; `run-empty-suite`
            becomes `process-empty-suite`.
            """
    )

    libdoc: Optional[LibDocProfile] = field(
        description="""\
            Options to be passed to _libdoc_. Of the settings outside of this
            table, _libdoc_ gets only `python-path`, and this table wins over it.
            """
    )

    testdoc: Optional[TestDocProfile] = field(
        description="""\
            Options to be passed to _testdoc_. They win over the settings outside
            of this table that _testdoc_ shares with _robot_, such as `name`,
            `metadata` or `includes`.
            """
    )

    def save(self, path: "os.PathLike[str]") -> None:
        Path(path).parent.mkdir(parents=True, exist_ok=True)
        with Path(path).open("w", encoding="utf-8") as f:
            f.write(tomli_w.dumps(as_dict(self, remove_defaults=True)))

    def evaluated_with_env(
        self,
        verbose_callback: Optional[Callable[[Union[str, Callable[[], Any]]], None]] = None,
        error_callback: Optional[Callable[[Union[str, Callable[[], Any]]], None]] = None,
    ) -> Self:
        if self.env:
            for k, v in self.env.items():
                os.environ[k] = str(v)
                if verbose_callback:
                    verbose_callback(lambda: f"Set environment variable `{k}` to `{v}`")

        return self.evaluated(verbose_callback, error_callback)


@dataclass
class RobotExtendBaseProfile(RobotBaseProfile):
    """Base profile for Robot Framework with Extras."""

    extend_args: Optional[List[str]] = field(
        description="""\
            Append extra arguments to be passed to _robot_.

            Examples:
            ```toml
            extend-args = ["-t", "abc"]
            ```
            """,
        alias="extend-args",
    )

    extend_env: Optional[Dict[str, Union[str, StringExpression]]] = field(
        description="""\
            Append extra environment variables to be set before run.

            Examples:
            ```toml
            [extend-env]
            EXTRA_VAR = "value"

            ```
            """,
        alias="extend-env",
    )

    extend_wrapper: Optional[List[Union[str, StringExpression]]] = field(
        description="""\
            Append extra entries to the `wrapper` command prefix.

            Examples:
            ```toml
            extend-wrapper = ["--some-flag"]
            ```
            """,
        alias="extend-wrapper",
    )

    extend_rebot: Optional[RebotProfile] = field(
        description="""\
            Changes the `[rebot]` options that come before it, from an earlier
            configuration file or before a profile: a setting given here
            replaces the one of `[rebot]`, and an `extend-` setting adds to it.

            Examples:
            ```toml
            [extend-rebot]
            report-title = "My run"
            ```
            """,
        alias="extend-rebot",
    )

    extend_libdoc: Optional[LibDocProfile] = field(
        description="""\
            Changes the `[libdoc]` options that come before it, from an earlier
            configuration file or before a profile: a setting given here
            replaces the one of `[libdoc]`, and an `extend-` setting adds to it.

            Examples:
            ```toml
            [extend-libdoc]
            theme = "DARK"
            ```
            """,
        alias="extend-libdoc",
    )

    extend_testdoc: Optional[TestDocProfile] = field(
        description="""\
            Changes the `[testdoc]` options that come before it, from an earlier
            configuration file or before a profile: a setting given here
            replaces the one of `[testdoc]`, and an `extend-` setting adds to it.

            Examples:
            ```toml
            [extend-testdoc]
            title = "My tests"
            ```
            """,
        alias="extend-testdoc",
    )

    extend_paths: Union[str, List[str], None] = field(
        description="""\
            Append extra entries to the paths argument.

            Examples:
            ```toml
            extend-paths = ["tests"]
            ```
            """,
        alias="extend-paths",
    )


@dataclass
class RobotProfile(RobotExtendBaseProfile):
    """Robot Framework configuration profile."""

    def __hash__(self) -> int:
        return id(self)

    description: Optional[str] = field(description="Description of the profile.")

    detached: Optional[bool] = field(
        description="""\
            Starts the profile from scratch: the settings outside of profiles,
            from all configuration files, and the profiles applied before it
            are not used.

            Examples:
            ```toml
            [profiles.clean]
            detached = true
            paths = ["tests"]
            ```
            """
    )

    enabled: Union[bool, Condition, None] = field(
        description="""\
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
            """
    )

    def is_enabled(self) -> bool:
        return self.enabled is None or bool(self.enabled)

    hidden: Union[bool, Condition, None] = field(
        description="""\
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
            """
    )

    precedence: Optional[int] = field(
        description="""\
        Precedence of the profile. Lower values are executed first. A profile without a precedence counts as 0;
        profiles with the same precedence are applied in the order they are selected, for example on the command line.
        """
    )

    inherits: Union[str, StringExpression, List[Union[str, StringExpression]], None] = field(
        description="""\
            Profiles to inherit from. Selecting this profile selects them too;
            they are applied before it unless they have a higher `precedence`.

            Examples:
            ```toml
            inherits = ["default", "Firefox"]
            ```
            """
    )


@dataclass(frozen=True)
class UnknownProfile:
    """A profile name or pattern that selects no profile, and where it comes from."""

    name: str
    # the profile whose `inherits` names it; None for a name of the selection or of `default-profiles`
    inherited_by: Optional[str] = None
    # whether it comes from `default-profiles`
    default: bool = False

    @property
    def selected(self) -> bool:
        """Whether the name comes from the selection: `-p`, `ROBOTCODE_PROFILES` or an editor."""
        return self.inherited_by is None and not self.default

    @property
    def message(self) -> str:
        return f"No profile matches '{self.name}'."


class ProfileNotFoundError(ValueError):
    """A profile name or pattern that selects no profile."""

    def __init__(self, unknown: UnknownProfile) -> None:
        super().__init__(unknown.message)
        self.unknown = unknown


class ProfileInheritanceError(ValueError):
    """A profile that inherits itself, directly or through other profiles."""

    def __init__(self, path: Tuple[str, ...]) -> None:
        super().__init__(f"The profile '{path[0]}' inherits itself: {' -> '.join(path)}.")
        self.path = path


@dataclass
class RobotConfig(RobotExtendBaseProfile):
    """Robot Framework configuration."""

    default_profiles: Union[str, List[str], None] = field(
        description="""\
            The profiles to use when no profile is selected, for example with
            `-p` on the command line or in the editor.

            Examples:
            ```toml
            default-profiles = "default"
            ```

            ```toml
            default-profiles = ["default", "Firefox"]
            ```
            """,
        alias="default-profiles",
    )
    profiles: Optional[Dict[str, RobotProfile]] = field(
        description="""\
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
            """
    )

    extend_profiles: Optional[Dict[str, RobotProfile]] = field(
        description="""\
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
            """,
        alias="extend-profiles",
    )

    tool: Optional[Dict[str, Any]] = field(
        description="""\
            Settings of other tools, for example `[tool.robotcode-analyze]`
            for RobotCode's analysis.
            """
    )

    def _select_profiles(
        self,
        *names: str,
        verbose_callback: Optional[Callable[[Union[str, Callable[[], Any]]], None]] = None,
        error_callback: Optional[Callable[[Union[str, Callable[[], Any]]], None]] = None,
        unknown_profile_callback: Optional[Callable[[UnknownProfile], None]] = None,
    ) -> Dict[str, Tuple[RobotProfile, Optional[Set[Tuple[str, RobotProfile]]]]]:
        result: Dict[str, Tuple[RobotProfile, Optional[Set[Tuple[str, RobotProfile]]]]] = {}

        profiles = self.profiles or {}

        from_default_profiles = not names
        if not names:
            if verbose_callback:
                verbose_callback("No profiles given, try to check if there are default profiles specified.")

            default_profile = (
                [self.default_profiles] if isinstance(self.default_profiles, str) else self.default_profiles
            )

            if verbose_callback and default_profile:
                verbose_callback(f"Using default profiles: {', '.join(default_profile)}.")

            names = (*(default_profile or ()),)

        # each name that selects no profile is reported once for each place it comes from
        reported: Set[UnknownProfile] = set()

        def report(unknown: UnknownProfile) -> None:
            if unknown in reported:
                return
            reported.add(unknown)

            # a name that selects no profile is an error of the configuration; only callers that must go on, such as
            # the language server, take it and go on without it
            if unknown_profile_callback is not None:
                unknown_profile_callback(unknown)
            # a name of `default-profiles` is only reported: the `default-profiles` of the user configuration can name
            # a profile of that file, which the `[profiles]` of a project replace
            elif unknown.default and error_callback is not None:
                error_callback(unknown.message)
            else:
                raise ProfileNotFoundError(unknown)

        # `path` holds the profiles whose `inherits` lead to the name; the last one names it
        def select(name: str, path: Tuple[str, ...] = ()) -> None:
            if not name:
                return

            nonlocal result

            parent = path[-1] if path else None

            if verbose_callback:
                if parent is not None:
                    verbose_callback(f"Selecting profiles matching '{name}' for parent profile '{parent}'.")
                else:
                    verbose_callback(f"Selecting profiles matching '{name}'.")

            if name in profiles:
                # an exact name selects its profile, also when it contains `*`, `?` or `[`
                profile_names = [name]
            else:
                # a pattern in `inherits` does not match the profile that has it
                profile_names = [p for p in profiles.keys() if p != parent and fnmatch.fnmatchcase(p, name)]

            if not profile_names:
                report(UnknownProfile(name, inherited_by=parent, default=from_default_profiles and parent is None))
                return

            parent_profiles = {(parent, profiles[parent])} if parent is not None else None

            for v in profile_names:
                if v in path:
                    raise ProfileInheritanceError((*path[path.index(v) :], v))

                p = profiles[v]

                if p.inherits:
                    if isinstance(p.inherits, list):
                        for i in p.inherits:
                            select(str(i), (*path, v))
                    else:
                        select(str(p.inherits), (*path, v))

                if v in result:
                    if parent_profiles is None:
                        result[v] = (p, None)
                    else:
                        parents = result[v][1]
                        if parents is not None:
                            parents.update(parent_profiles)

                else:
                    result.update({v: (p, parent_profiles)})

        for name in names:
            select(name)

        return result

    def combine_profiles(
        self,
        *names: str,
        verbose_callback: Optional[Callable[[Union[str, Callable[[], Any]]], None]] = None,
        error_callback: Optional[Callable[[Union[str, Callable[[], Any]]], None]] = None,
        unknown_profile_callback: Optional[Callable[[UnknownProfile], None]] = None,
    ) -> RobotBaseProfile:
        return self.combine_profiles_ex(
            *names,
            verbose_callback=verbose_callback,
            error_callback=error_callback,
            unknown_profile_callback=unknown_profile_callback,
        )[0]

    def combine_profiles_ex(
        self,
        *names: str,
        verbose_callback: Optional[Callable[[Union[str, Callable[[], Any]]], None]] = None,
        error_callback: Optional[Callable[[Union[str, Callable[[], Any]]], None]] = None,
        unknown_profile_callback: Optional[Callable[[UnknownProfile], None]] = None,
    ) -> Tuple[RobotBaseProfile, Dict[str, RobotProfile], List[str]]:
        enabled_profiles = []
        type_hints = get_type_hints(RobotBaseProfile)
        base_field_names = [f.name for f in dataclasses.fields(RobotBaseProfile)]

        if self.env:
            for k, v in self.env.items():
                os.environ[k] = str(v)
                if verbose_callback:
                    verbose_callback(lambda: f"Set environment variable `{k}` to `{v}`")

        result = RobotBaseProfile(
            **{
                f.name: self._verified_value(f.name, new, type_hints[f.name], self)
                for f in dataclasses.fields(RobotBaseProfile)
                if (new := getattr(self, f.name)) is not None
            }
        )

        selected_profiles = self._select_profiles(
            *names,
            verbose_callback=verbose_callback,
            error_callback=error_callback,
            unknown_profile_callback=unknown_profile_callback,
        )
        if verbose_callback:
            if selected_profiles:
                verbose_callback(f"Selected profiles: {', '.join(selected_profiles.keys())}")
            else:
                verbose_callback("No profiles selected.")

        # whether a selected profile is enabled; None when its condition has an error, which is reported only once
        enabled_states: Dict[str, Optional[bool]] = {}

        def is_enabled(name: str) -> Optional[bool]:
            if name not in enabled_states:
                try:
                    enabled_states[name] = selected_profiles[name][0].is_enabled()
                except EvaluationError as e:
                    message = f"Error evaluating 'enabled' condition for profile '{name}': {e}"

                    if error_callback is None:
                        raise ValueError(message) from e

                    error_callback(message)
                    enabled_states[name] = None
            return enabled_states[name]

        # a profile is used when it is enabled and selected itself, or when one of the profiles that inherit it is
        # used, so that a disabled profile brings none of the profiles it inherits from along, at any depth
        used_states: Dict[str, bool] = {}

        def is_used(name: str) -> bool:
            if name not in used_states:
                parents = selected_profiles[name][1]
                used_states[name] = bool(is_enabled(name)) and (
                    parents is None or any(is_used(parent_name) for parent_name, _ in parents)
                )
            return used_states[name]

        for profile_name, (profile, parent_profiles) in sorted(
            selected_profiles.items(), key=lambda x: x[1][0].precedence or 0
        ):
            profile_enabled = is_enabled(profile_name)
            if profile_enabled is None:
                continue

            if not profile_enabled:
                if verbose_callback:
                    verbose_callback(f'Skipping profile "{profile_name}" because it\'s disabled.')
                continue

            if not is_used(profile_name):
                if verbose_callback:
                    verbose_callback(
                        f"Skipping inherited profile '{profile_name}' because none of the profiles that inherit it"
                        f" is used: {', '.join(sorted(name for name, _ in parent_profiles or ()))}."
                    )
                continue

            if verbose_callback:
                verbose_callback(f'Using profile "{profile_name}".')

            enabled_profiles.append(profile_name)

            if profile.env:
                for k, v in profile.env.items():
                    os.environ[k] = str(v)
                    if verbose_callback:
                        verbose_callback(lambda: f"Set environment variable '{k}' to '{v}'")

            if profile.detached:
                result = RobotBaseProfile()

            # A setting replaces the value before it and its `extend-` setting adds to it, so the settings come first.
            for f in sorted(dataclasses.fields(profile), key=lambda f: f.name.startswith(EXTEND_PREFIX)):
                if f.name.startswith(EXTEND_PREFIX):
                    new = self._verified_value(
                        f.name,
                        getattr(profile, f.name),
                        type_hints[f.name[EXTEND_PREFIX_LEN:]],
                        profile,
                    )
                    if new is None:
                        continue

                    old = getattr(result, f.name[EXTEND_PREFIX_LEN:])
                    if old is None:
                        setattr(result, f.name[EXTEND_PREFIX_LEN:], new)
                    else:
                        if isinstance(old, dict):
                            setattr(
                                result,
                                f.name[EXTEND_PREFIX_LEN:],
                                {**old, **new},
                            )
                        elif isinstance(old, list):
                            setattr(result, f.name[EXTEND_PREFIX_LEN:], [*old, *new])
                        elif isinstance(old, tuple):
                            setattr(result, f.name[EXTEND_PREFIX_LEN:], (*old, *new))
                        elif isinstance(old, BaseOptions):
                            # a table such as `[rebot]`, changed on a copy because `old` may be the configuration's own;
                            # it keeps the `extend-` settings it doesn't set itself, see `add_options`
                            changed = dataclasses.replace(old)
                            changed.add_options(new, True)
                            setattr(result, f.name[EXTEND_PREFIX_LEN:], changed)
                        else:
                            setattr(result, f.name[EXTEND_PREFIX_LEN:], new)
                    continue

                if f.name not in base_field_names:
                    continue

                new = self._verified_value(
                    f.name,
                    getattr(profile, f.name),
                    type_hints[f.name],
                    profile,
                )
                if new is not None:
                    setattr(result, f.name, new)

        return result, {k: v[0] for k, v in selected_profiles.items()}, enabled_profiles
