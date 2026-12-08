import functools
import hashlib
from enum import Enum
from pathlib import Path
from typing import Any, Optional, Sequence, Tuple, cast

from robot.utils.escaping import split_from_equals as robot_split_from_equals
from robot.variables.search import contains_variable as robot_contains_variable
from robot.variables.search import is_scalar_assign as robot_is_scalar_assign
from robot.variables.search import is_variable as robot_is_variable
from robot.variables.search import search_variable as robot_search_variable
from robotcode.robot.utils.match import normalize

from . import RF_VERSION


class InvalidVariableError(Exception):
    pass


class VariableMatcher:
    if RF_VERSION >= (7, 3):

        def __init__(
            self, string: str, identifiers: str = "$@&%", parse_type: bool = False, ignore_errors: bool = True
        ) -> None:
            self.string = string

            self.match = robot_search_variable(
                string, identifiers=identifiers, parse_type=parse_type, ignore_errors=ignore_errors
            )

            if not ignore_errors and self.match.base is None:
                raise InvalidVariableError(f"Invalid variable '{string}'")

            self.base = self.match.base
            self.identifier = self.match.identifier
            self.name = "%s{%s}" % (self.identifier, self.base.strip()) if self.base else None
            self.type = self.match.type
            self.items = self.match.items
            self.start = self.match.start
            self.end = self.match.end
            self.after = self.match.after
            self.before = self.match.before

            self.normalized_name = normalize(self.base) if self.base else None

    else:

        def __init__(
            self, string: str, identifiers: str = "$@&%", parse_type: bool = False, ignore_errors: bool = True
        ) -> None:
            self.string = string

            self.match = robot_search_variable(string, identifiers=identifiers, ignore_errors=ignore_errors)

            if not ignore_errors and self.match.base is None:
                raise InvalidVariableError(f"Invalid variable '{string}'")

            self.base = self.match.base
            self.identifier = self.match.identifier
            self.name = "%s{%s}" % (self.identifier, self.base.strip()) if self.base else None
            self.type = None
            self.items = self.match.items
            self.start = self.match.start
            self.end = self.match.end
            self.after = self.match.after
            self.before = self.match.before

            self.normalized_name = normalize(self.base) if self.base else None

    def __eq__(self, o: object) -> bool:
        if self.normalized_name is None:
            return False

        if type(o) is VariableMatcher:
            return o.normalized_name == self.normalized_name

        if type(o) is str:
            match = search_variable(o, "$@&%", ignore_errors=True)
            base = match.base
            if base is None:
                return False

            normalized = normalize(base)
            return self.normalized_name == normalized

        return False

    def __hash__(self) -> int:
        return hash(self.normalized_name)

    def __str__(self) -> str:
        return self.string

    def __repr__(self) -> str:
        return f"{type(self).__name__}(name={self.string!r})"

    def resolve_base(self, variables: Any, ignore_errors: bool = False) -> None:
        self.match.resolve_base(variables, ignore_errors)

    def is_variable(self) -> bool:
        return bool(self.match.is_variable())

    def is_scalar_variable(self) -> bool:
        return bool(self.match.is_scalar_variable())

    def is_list_variable(self) -> bool:
        return bool(self.match.is_list_variable())

    def is_dict_variable(self) -> bool:
        return bool(self.match.is_dict_variable())

    if RF_VERSION >= (6, 1):

        def is_assign(
            self, allow_assign_mark: bool = False, allow_nested: bool = False, allow_items: bool = False
        ) -> bool:
            return bool(
                self.match.is_assign(
                    allow_assign_mark=allow_assign_mark, allow_nested=allow_nested, allow_items=allow_items
                )
            )
    else:

        def is_assign(
            self, allow_assign_mark: bool = False, allow_nested: bool = False, allow_items: bool = False
        ) -> bool:
            return bool(self.match.is_assign(allow_assign_mark=allow_assign_mark))

    if RF_VERSION >= (6, 1):

        def is_scalar_assign(self, allow_assign_mark: bool = False, allow_nested: bool = False) -> bool:
            return bool(self.match.is_scalar_assign(allow_assign_mark=allow_assign_mark, allow_nested=allow_nested))
    else:

        def is_scalar_assign(self, allow_assign_mark: bool = False, allow_nested: bool = False) -> bool:
            return bool(self.match.is_scalar_assign(allow_assign_mark=allow_assign_mark))

    if RF_VERSION >= (6, 1):

        def is_list_assign(
            self,
            allow_assign_mark: bool = False,
            allow_nested: bool = False,
        ) -> bool:
            return bool(self.match.is_list_assign(allow_assign_mark=allow_assign_mark, allow_nested=allow_nested))
    else:

        def is_list_assign(
            self,
            allow_assign_mark: bool = False,
            allow_nested: bool = False,
        ) -> bool:
            return bool(self.match.is_list_assign(allow_assign_mark=allow_assign_mark))

    if RF_VERSION >= (6, 1):

        def is_dict_assign(self, allow_assign_mark: bool = False, allow_nested: bool = False) -> bool:
            return bool(self.match.is_dict_assign(allow_assign_mark=allow_assign_mark, allow_nested=allow_nested))
    else:

        def is_dict_assign(self, allow_assign_mark: bool = False, allow_nested: bool = False) -> bool:
            return bool(self.match.is_dict_assign(allow_assign_mark=allow_assign_mark))


BUILTIN_VARIABLES = [
    "${CURDIR}",
    "${EMPTY}",
    "${TEMPDIR}",
    "${EXECDIR}",
    "${/}",
    "${:}",
    "${\\n}",
    "${SPACE}",
    "${True}",
    "${False}",
    "${None}",
    "${null}",
    "${OPTIONS}",
    "${TEST_NAME}",
    "@{TEST_TAGS}",
    "${TEST_DOCUMENTATION}",
    "${TEST_STATUS}",
    "${TEST_MESSAGE}",
    "${PREV_TEST_NAME}",
    "${PREV_TEST_STATUS}",
    "${PREV_TEST_MESSAGE}",
    "${SUITE_NAME}",
    "${SUITE_SOURCE}",
    "${SUITE_DOCUMENTATION}",
    "&{SUITE_METADATA}",
    "${SUITE_STATUS}",
    "${SUITE_MESSAGE}",
    "${KEYWORD_STATUS}",
    "${KEYWORD_MESSAGE}",
    "${LOG_LEVEL}",
    "${OUTPUT_FILE}",
    "${LOG_FILE}",
    "${REPORT_FILE}",
    "${DEBUG_FILE}",
    "${OUTPUT_DIR}",
]

if RF_VERSION >= (7, 5):
    BUILTIN_VARIABLES.insert(BUILTIN_VARIABLES.index("${PREV_TEST_NAME}"), "&{TEST_METADATA}")


@functools.lru_cache(maxsize=1024)
def contains_variable(string: str, identifiers: str = "$@&") -> bool:
    return cast(bool, robot_contains_variable(string, identifiers))


@functools.lru_cache(maxsize=1024)
def is_scalar_assign(string: str, allow_assign_mark: bool = False) -> bool:
    return cast(bool, robot_is_scalar_assign(string, allow_assign_mark))


@functools.lru_cache(maxsize=1024)
def is_variable(string: str, identifiers: str = "$@&") -> bool:
    return cast(bool, robot_is_variable(string, identifiers))


@functools.lru_cache(maxsize=1024)
def search_variable(
    string: str, identifiers: str = "$@&%*", parse_type: bool = False, ignore_errors: bool = False
) -> VariableMatcher:
    return VariableMatcher(string, identifiers, parse_type, ignore_errors)


@functools.lru_cache(maxsize=1024)
def split_from_equals(string: str) -> Tuple[str, Optional[str]]:
    return cast(Tuple[str, Optional[str]], robot_split_from_equals(string))


_NUMBER_LITERAL_BASES = {"0b": 2, "0o": 8, "0x": 16}


@functools.lru_cache(maxsize=1024)
def try_resolve_number_literal(var_ref: str) -> Optional[str]:
    """Detect RF number literals like ``${1}``, ``${3.14}``, ``${0xFF}``.

    Static reimplementation of RF's ``NumberFinder`` (which we avoid depending on
    directly for compatibility): strips spaces, lowercases, then tries ``int()``
    with ``0b`` / ``0o`` / ``0x`` prefix support, falling back to ``float()``.
    Only ``${...}`` form is accepted; anything else returns ``None``.

    Returns the canonical string representation of the number, or ``None``.
    """
    if not (var_ref.startswith("${") and var_ref.endswith("}")):
        return None
    inner = "".join(var_ref[2:-1].split()).casefold()
    if not inner:
        return None
    for prefix, base in _NUMBER_LITERAL_BASES.items():
        if inner.startswith(prefix):
            try:
                return str(int(inner[2:], base))
            except ValueError:
                return None
    try:
        return str(int(inner))
    except ValueError:
        pass
    try:
        return str(float(inner))
    except ValueError:
        return None


def is_number_literal(name: str) -> bool:
    """Check if ``name`` is an RF scalar number literal like ``${1}``, ``${3.14}``."""
    return try_resolve_number_literal(name) is not None


def replace_curdir_in_variable_values(values: Sequence[str], source: str) -> Tuple[str, ...]:
    """Replace ${CURDIR} in variable values with the escaped parent directory of source."""
    curdir = str(Path(source).parent).replace("\\", "\\\\")
    return tuple(s.replace("${CURDIR}", curdir) for s in values)


def environment_value_hash(value: Optional[str]) -> Optional[str]:
    """The SHA-256 of the value of an environment variable, or None when it is not set.

    What the analysis cache keeps instead of the value, so that no value of the environment ends up in it.
    """
    return hashlib.sha256(value.encode("utf-8", "surrogateescape")).hexdigest() if value is not None else None


class VariableScope(Enum):
    """A scope a debugger sets a variable in, named as the debuggers show it."""

    LOCAL = "Local"
    TEST = "Test"
    SUITE = "Suite"
    GLOBAL = "Global"


def is_whole_variable(text: str) -> bool:
    """Whether `text` is one variable, `${name}`, `@{name}` or `&{name}`, without items, a variable in its name or
    inline Python, as only such a variable can be set."""
    match = search_variable(text, identifiers="$@&", ignore_errors=True)
    return (
        match.is_variable()
        and not match.items
        and match.base is not None
        and not match.base.startswith("{")
        and not contains_variable(match.base)
    )


def _check_variable_exists(variables: Any, scope: VariableScope, name: str) -> None:
    if name[2:-1] not in variables:
        raise NameError(f"Variable '{name}' not found in the {scope.value} scope.")


def set_local_variable(variables: Any, name: str, value: Any) -> None:
    """Set the existing variable `name` in `variables`, the own variables of a frame."""
    _check_variable_exists(variables, VariableScope.LOCAL, name)
    variables[name] = value


def set_scope_variable(scopes: Any, scope: VariableScope, name: str, value: Any) -> None:
    """Set the existing variable `name` in the Test, Suite or Global scope of `scopes`, Robot Framework's
    `VariableScopes`, as `Set Test Variable`, `Set Suite Variable` and `Set Global Variable` do: the scopes from the
    current one up to the target one get the value too."""
    if scope == VariableScope.TEST:
        if scopes._test is None:
            raise RuntimeError("No test is running.")
        _check_variable_exists(scopes._test, scope, name)
        scopes.set_test(name, value)
    elif scope == VariableScope.SUITE:
        _check_variable_exists(scopes._suite, scope, name)
        scopes.set_suite(name, value)
    elif scope == VariableScope.GLOBAL:
        _check_variable_exists(scopes._global, scope, name)
        scopes.set_global(name, value)
    else:
        raise ValueError(f"{scope.value} is not a shared scope.")
