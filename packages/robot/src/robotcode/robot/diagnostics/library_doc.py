from __future__ import annotations

import ast
import functools
import hashlib
import importlib
import importlib.util
import io
import os
import pkgutil
import re
import sys
import tempfile
import traceback
from contextlib import contextmanager
from dataclasses import MISSING, dataclass, field, fields, replace
from enum import Enum
from pathlib import Path
from types import ModuleType
from typing import (
    AbstractSet,
    Any,
    Callable,
    Dict,
    FrozenSet,
    Iterable,
    Iterator,
    List,
    Literal,
    Mapping,
    NamedTuple,
    Optional,
    Sequence,
    Set,
    Tuple,
    TypeVar,
    Union,
    cast,
)

import robot.running.testlibraries
from robot.errors import DataError, VariableError
from robot.libdocpkg import LibraryDocumentation
from robot.libdocpkg.htmlwriter import LibdocHtmlWriter
from robot.libdocpkg.robotbuilder import KeywordDocBuilder
from robot.libraries import STDLIBS
from robot.model.tags import Tags as RobotTags
from robot.output.logger import LOGGER
from robot.output.loggerhelper import AbstractLogger
from robot.parsing.lexer.tokens import Token
from robot.parsing.lexer.tokens import Token as RobotToken
from robot.parsing.model.blocks import Keyword, KeywordSection, Section, SettingSection, VariableSection
from robot.parsing.model.statements import Arguments, KeywordName, Statement
from robot.parsing.model.statements import LibraryImport as RobotLibraryImport
from robot.parsing.model.statements import ResourceImport as RobotResourceImport
from robot.parsing.model.statements import VariablesImport as RobotVariablesImport
from robot.running.arguments.argumentresolver import ArgumentResolver, DictToKwargs, NamedArgumentResolver
from robot.running.arguments.argumentresolver import VariableReplacer as ArgumentsVariableReplacer
from robot.running.arguments.argumentspec import ArgInfo
from robot.running.arguments.argumentspec import (
    ArgumentSpec as RobotArgumentSpec,
)
from robot.running.arguments.embedded import EmbeddedArguments
from robot.running.builder.transformers import ResourceBuilder
from robot.running.outputcapture import OutputCapturer
from robot.running.runkwregister import RUN_KW_REGISTER
from robot.utils.escaping import unescape
from robot.utils.htmlformatters import HeaderFormatter as RobotHeaderFormatter
from robot.utils.importer import Importer
from robot.utils.robotpath import find_file as robot_find_file
from robot.utils.text import getshortdoc
from robot.variables import Variables
from robot.variables.filesetter import PythonImporter, YamlImporter
from robot.variables.finders import (
    NOT_FOUND,
    ExtendedFinder,
    InlinePythonFinder,
    VariableFinder,
)
from robot.variables.replacer import VariableReplacer
from robot.variables.resolvable import Resolvable
from robot.variables.search import search_variable as robot_search_variable
from robot.variables.store import VariableStore
from robotcode.core.lsp.types import Position, Range
from robotcode.core.utils.path import FileId, file_id, normalized_path

from ..utils import RF_VERSION
from ..utils.ast import (
    cached_isinstance,
    get_first_variable_token,
    range_from_token,
    strip_variable_token,
)
from ..utils.markdown_docs import (
    REFERENCE_KEYWORD,
    REFERENCE_LINK,
    REFERENCE_SECTION,
    REFERENCE_TYPE,
    LinkResolver,
    ReferenceTarget,
    code_span,
    code_span_variables,
    escape_link_text,
    escape_text,
    extract_reference_definitions,
    heading_anchors,
    iter_headings,
    normalize_markdown_doc,
    normalize_reference,
    replace_toc,
    section_anchors,
    shift_headings,
    slugify,
    unescape_text,
    unique_reference_labels,
)
from ..utils.markdownformatter import MarkDownFormatter, NameLinker
from ..utils.match import normalize, normalize_namespace
from ..utils.robot_patching import patch_variable_not_found
from ..utils.robot_path import ImportNotFoundError
from ..utils.variables import contains_variable, replace_curdir_in_variable_values, search_variable
from .diagnostics_modifier import Capability, CapabilityRules, get_capability_rules
from .entities import (
    ArgumentDefinition,
    DefinedValue,
    Import,
    ImportedVariableDefinition,
    LibraryArgumentDefinition,
    LibraryImport,
    NativeValue,
    PythonEvaluation,
    ResourceImport,
    SourceEntity,
    VariableDefinition,
    VariablesImport,
)
from .errors import Error as DiagnosticError

if RF_VERSION < (7, 0):
    from robot.running.handlers import _PythonHandler, _PythonInitHandler  # pyright: ignore[reportMissingImports]
    from robot.running.model import ResourceFile  # pyright: ignore[reportMissingImports]
    from robot.running.usererrorhandler import UserErrorHandler  # pyright: ignore[reportMissingImports]
    from robot.running.userkeyword import UserLibrary  # pyright: ignore[reportMissingImports]

    robot_notset = ArgInfo.NOTSET

if RF_VERSION >= (6, 1):
    from robot.libdocpkg.datatypes import (
        TypeDoc as RobotTypeDoc,
    )
    from robot.running.arguments.argumentspec import TypeInfo
    from robot.variables.filesetter import JsonImporter

if RF_VERSION >= (7, 0):
    from robot.running.invalidkeyword import InvalidKeyword
    from robot.running.invalidkeyword import (
        InvalidKeyword as UserErrorHandler,
    )
    from robot.running.resourcemodel import ResourceFile
    from robot.utils import NOT_SET as robot_notset  # type: ignore[no-redef] # noqa: N811

if RF_VERSION >= (7, 4):
    from robot.api.types import KeywordArgument as _KeywordArgument
    from robot.api.types import KeywordName as _KeywordName

if RF_VERSION >= (7, 5):
    from robot.running.docstringparser import parse_docstring

patch_variable_not_found()

RUN_KEYWORD_NAMES = [
    "Run Keyword",
    "Run Keyword And Continue On Failure",
    "Run Keyword And Ignore Error",
    "Run Keyword And Return",
    "Run Keyword And Return Status",
    "Run Keyword If All Critical Tests Passed",
    "Run Keyword If All Tests Passed",
    "Run Keyword If Any Critical Tests Failed",
    "Run Keyword If Any Tests Failed",
    "Run Keyword If Test Failed",
    "Run Keyword If Test Passed",
    "Run Keyword If Timeout Occurred",
    "Run Keyword And Warn On Failure",
]

RUN_KEYWORD_WITH_CONDITION_NAMES: Dict[str, int] = {
    "Run Keyword And Expect Error": 1,
    "Run Keyword And Return If": 1,
    "Run Keyword Unless": 1,
    "Repeat Keyword": 1,
    "Wait Until Keyword Succeeds": 2,
}

RUN_KEYWORD_IF_NAME = "Run Keyword If"

RUN_KEYWORDS_NAME = "Run Keywords"

ALL_RUN_KEYWORDS = [
    *RUN_KEYWORD_NAMES,
    *RUN_KEYWORD_WITH_CONDITION_NAMES.keys(),
    RUN_KEYWORDS_NAME,
    RUN_KEYWORD_IF_NAME,
]

BUILTIN_LIBRARY_NAME = "BuiltIn"
RESERVED_LIBRARY_NAME = "Reserved"

if RF_VERSION < (7, 0):
    DEFAULT_LIBRARIES = {BUILTIN_LIBRARY_NAME, RESERVED_LIBRARY_NAME, "Easter"}
else:
    DEFAULT_LIBRARIES = {BUILTIN_LIBRARY_NAME, "Easter"}

ROBOT_LIBRARY_PACKAGE = "robot.libraries"

ALLOWED_LIBRARY_FILE_EXTENSIONS = [".py"]

ROBOT_FILE_EXTENSION = ".robot"
RESOURCE_FILE_EXTENSION = ".resource"
REST_EXTENSIONS = {".rst", ".rest"}
JSON_EXTENSIONS = {".json", ".rsrc"}
MARKDOWN_EXTENSIONS = {".md", ".markdown"}

ALLOWED_RESOURCE_FILE_EXTENSIONS = (
    {
        ROBOT_FILE_EXTENSION,
        RESOURCE_FILE_EXTENSION,
        *REST_EXTENSIONS,
        *JSON_EXTENSIONS,
    }
    if RF_VERSION >= (6, 1)
    else {ROBOT_FILE_EXTENSION, RESOURCE_FILE_EXTENSION, *REST_EXTENSIONS}
)
if RF_VERSION >= (7, 5):
    ALLOWED_RESOURCE_FILE_EXTENSIONS |= MARKDOWN_EXTENSIONS

ALLOWED_VARIABLES_FILE_EXTENSIONS = (
    {".py", ".yml", ".yaml", ".json"} if RF_VERSION >= (6, 1) else {".py", ".yml", ".yaml"}
)
ROBOT_DOC_FORMAT = "ROBOT"
REST_DOC_FORMAT = "REST"
MARKDOWN_DOC_FORMAT = "MARKDOWN"
HTML_DOC_FORMAT = "HTML"

_F = TypeVar("_F", bound=Callable[..., Any])


def _page_heading_shift(doc_format: str, levels: int) -> Optional[Callable[[str], str]]:
    """Moves the Markdown headings of documentation on the full page `levels` down.

    Robot Framework's format and Markdown already start at level 2, plain text at
    level 1. HTML and reStructuredText keep their HTML headings.
    """
    if doc_format in (REST_DOC_FORMAT, HTML_DOC_FORMAT):
        return None
    if doc_format not in (ROBOT_DOC_FORMAT, MARKDOWN_DOC_FORMAT):
        levels += 1
    return lambda doc: shift_headings(doc, levels)


# A run of `#` after a space at the end of a keyword name would close its ATX heading: `### Use C #` shows "Use C".


def _heading_name(name: str) -> str:
    """A keyword name as the title of its heading: what Markdown would read as markup escaped,
    also a closing run of `#`."""
    return escape_text(name)


def _heading_title_name(title: str) -> str:
    """The keyword name of a heading title that `_heading_name` wrote."""
    return unescape_text(title)


def _match_heading_anchors(headings: List[Tuple[str, str]], titles: List[Set[str]]) -> List[str]:
    """For each set of titles, in order, the anchor of the next heading that has one
    of them, or an empty anchor. A missing heading leaves the following ones alone."""
    anchors: List[str] = []
    position = 0
    for entry_titles in titles:
        index = next((i for i in range(position, len(headings)) if headings[i][0] in entry_titles), None)
        if index is None:
            anchors.append("")
        else:
            anchors.append(headings[index][1])
            position = index + 1
    return anchors


_TYPE_NAME = "name"
_TYPE_UNION = "union"
_TYPE_OTHER = "other"
_RE_TYPE_TOKEN = re.compile(
    r"""(?P<union>\s*\|\s*)|(?P<quoted>'(?:[^'\\]|\\.)*'|"(?:[^"\\]|\\.)*")|(?P<name>[^\s\[\],|'"]+)|(?P<other>.)""",
    re.DOTALL,
)


def _type_tokens(type_string: str) -> List[Tuple[str, str]]:
    """The parts of a type as names, union separators and other parts; the
    content of `Literal[...]` is one part, its values are no names."""
    tokens: List[Tuple[str, str]] = []
    position = 0
    while position < len(type_string):
        match = cast("re.Match[str]", _RE_TYPE_TOKEN.match(type_string, position))
        position = match.end()
        name = match.group("name")
        if match.group("union") is not None:
            tokens.append((_TYPE_UNION, match.group(0)))
        elif name is None:
            tokens.append((_TYPE_OTHER, match.group(0)))
        else:
            tokens.append((_TYPE_NAME, name))
            if name.rsplit(".", 1)[-1] == "Literal" and type_string.startswith("[", position):
                end = _literal_end(type_string, position)
                tokens.append((_TYPE_OTHER, type_string[position:end]))
                position = end
    return tokens


def _literal_end(type_string: str, start: int) -> int:
    """The end of the brackets of a `Literal` that start at `start`, after the closing bracket."""
    depth = 0
    quote: Optional[str] = None
    position = start
    while position < len(type_string):
        character = type_string[position]
        if quote is not None:
            if character == "\\":
                position += 1
            elif character == quote:
                quote = None
        elif character in "'\"":
            quote = character
        elif character == "[":
            depth += 1
        elif character == "]":
            depth -= 1
            if depth == 0:
                return position + 1
        position += 1
    return position


def _type_markdown(
    type_string: str,
    type_docs: Optional[Mapping[str, str]],
    link_resolver: Optional[LinkResolver],
    in_table: bool,
) -> str:
    """A type as inline code, in which each name that Libdoc maps to a documented
    type links to it, if `link_resolver` gives a link for that type.

    Union members stay separated by `|`. Without such a link, the type is written as before.
    """
    plain = type_string.replace("|", "\\|") if in_table else type_string
    if not type_docs or link_resolver is None:
        return f"`{plain}`"

    parts: List[str] = []
    code = ""
    linked = False

    def add_code() -> None:
        nonlocal code
        if code:
            parts.append(code_span(code.replace("|", "\\|") if in_table else code))
            code = ""

    for kind, token in _type_tokens(type_string):
        if kind == _TYPE_UNION:
            add_code()
            parts.append(" \\| " if in_table else " | ")
            continue
        link = link_resolver(REFERENCE_TYPE, type_docs[token]) if kind == _TYPE_NAME and token in type_docs else None
        if link is None:
            code += token
        else:
            add_code()
            parts.append(f"[{code_span(token)}]({link})")
            linked = True
    add_code()

    return "".join(parts) if linked else f"`{plain}`"


def _name_linker(
    targets: Optional[Mapping[str, ReferenceTarget]], link_resolver: Optional[LinkResolver]
) -> Optional[NameLinker]:
    """Links the names in single backticks of documentation in Robot Framework's
    format to the keyword, section or type they name, as Libdoc links them."""
    if not targets or link_resolver is None:
        return None

    def link(name: str) -> Optional[str]:
        target = targets.get(normalize_reference(name))
        if target is None or target.kind == REFERENCE_LINK:
            return None
        return link_resolver(target.kind, target.name)

    return link


def convert_from_rest(text: str) -> str:
    try:
        from docutils.core import publish_parts
        from docutils.writers.html5_polyglot import Writer

        parts = publish_parts(
            text,
            # an instance, which every Docutils version takes; Docutils deprecates `writer_name`
            writer=Writer(),
            settings_overrides={"syntax_highlight": "none"},
        )

        return str(parts["html_body"])

    except ImportError:
        pass

    return text


if RF_VERSION >= (6, 0):
    # monkey patch robot framework for performance reasons
    _old_from_name = EmbeddedArguments.from_name

    @functools.lru_cache(maxsize=1024)
    def _new_from_name(name: str) -> EmbeddedArguments:
        return _old_from_name(name)

    EmbeddedArguments.from_name = _new_from_name

    def _get_embedded_arguments(name: str) -> Any:
        try:
            return EmbeddedArguments.from_name(name)
        except (VariableError, DataError):
            return ()

    if RF_VERSION >= (7, 3):

        def _match_embedded(embedded_arguments: EmbeddedArguments, name: str) -> bool:
            return bool(embedded_arguments.matches(name))
    else:

        def _match_embedded(embedded_arguments: EmbeddedArguments, name: str) -> bool:
            return embedded_arguments.match(name) is not None

else:

    @functools.lru_cache(maxsize=1024)
    def _get_embedded_arguments(name: str) -> Any:
        try:
            return EmbeddedArguments(name)
        except (VariableError, DataError):
            return ()

    def _match_embedded(embedded_arguments: EmbeddedArguments, name: str) -> bool:
        return embedded_arguments.name.match(name) is not None


def is_embedded_keyword(name: str) -> bool:
    try:
        if _get_embedded_arguments(name):
            return True
    except (VariableError, DataError):
        return True

    return False


class KeywordMatcher:
    def __init__(
        self,
        name: str,
        can_have_embedded: bool = True,
        is_namespace: bool = False,
    ) -> None:
        self.name = name
        self._can_have_embedded = can_have_embedded and not is_namespace
        self._is_namespace = is_namespace
        self._normalized_name: Optional[str] = None

        self.embedded_arguments: Optional[EmbeddedArguments] = (
            _get_embedded_arguments(self.name) or None if self._can_have_embedded else None
        )

    @property
    def normalized_name(self) -> str:
        if self._normalized_name is None:
            self._normalized_name = normalize_namespace(self.name) if self._is_namespace else normalize(self.name)

        return self._normalized_name

    def __eq__(self, o: object) -> bool:
        if type(o) is KeywordMatcher:
            if self._is_namespace != o._is_namespace:
                return False

            if self.embedded_arguments is not None:
                return self.normalized_name == o.normalized_name

            o = o.name

        if type(o) is not str:
            return False

        return self.match_string(o)

    def match_string(self, o: str) -> bool:
        if self.embedded_arguments is not None:
            return _match_embedded(self.embedded_arguments, o)

        return self.normalized_name == (normalize_namespace(o) if self._is_namespace else normalize(o))

    def __hash__(self) -> int:
        return hash(
            (
                self.normalized_name,
                self._is_namespace,
                self._can_have_embedded,
                self.embedded_arguments.name if self.embedded_arguments else None,
                (
                    tuple(self.embedded_arguments.args)
                    if self.embedded_arguments and self.embedded_arguments.args
                    else None
                ),
            )
        )

    def __str__(self) -> str:
        return self.name

    def __repr__(self) -> str:
        return f"{type(self).__name__}(name={self.name!r})"


RUN_KEYWORD_WITH_CONDITION_MATCHERS = [KeywordMatcher(e) for e in RUN_KEYWORD_WITH_CONDITION_NAMES]

RUN_KEYWORD_IF_MATCHER = KeywordMatcher(RUN_KEYWORD_IF_NAME)

RUN_KEYWORDS_MATCHER = KeywordMatcher(RUN_KEYWORDS_NAME)

ALL_RUN_KEYWORDS_MATCHERS = [KeywordMatcher(e) for e in ALL_RUN_KEYWORDS]


class TypeDocType(Enum):
    ENUM = "Enum"
    TYPED_DICT = "TypedDict"
    CUSTOM = "Custom"
    STANDARD = "Standard"


@dataclass(slots=True)
class TypedDictItem:
    key: str
    type: str
    required: Optional[bool] = None


@dataclass(slots=True)
class EnumMember:
    name: str
    value: str


@dataclass(slots=True)
class TypeDoc:
    type: str
    name: str
    doc: Optional[str] = None
    accepts: List[str] = field(default_factory=list)
    usages: List[str] = field(default_factory=list)
    members: Optional[List[EnumMember]] = None
    items: Optional[List[TypedDictItem]] = None
    libname: Optional[str] = None
    libtype: Optional[str] = None

    doc_format: str = ROBOT_DOC_FORMAT

    def __hash__(self) -> int:
        return hash(
            (
                self.type,
                self.name,
                self.libname,
                self.libtype,
                tuple(self.accepts),
                tuple(self.usages),
            )
        )

    def to_markdown(
        self,
        header_level: int = 2,
        only_doc: bool = False,
        *,
        link_resolver: Optional[LinkResolver] = None,
        reference_targets: Optional[Mapping[str, ReferenceTarget]] = None,
        modify_doc_handler: Optional[Callable[[str], str]] = None,
    ) -> str:
        result = ""

        result += f"##{'#' * header_level} {self.name} ({self.type})\n\n"

        if self.doc:
            result += f"###{'#' * header_level} Documentation:\n\n"
            result += "\n\n"

            if self.doc_format == ROBOT_DOC_FORMAT:
                doc = MarkDownFormatter().format(self.doc)
            elif self.doc_format == REST_DOC_FORMAT:
                doc = convert_from_rest(self.doc)
            elif self.doc_format == MARKDOWN_DOC_FORMAT:
                doc = normalize_markdown_doc(self.doc, reference_targets, link_resolver)
            else:
                doc = self.doc

            result += modify_doc_handler(doc) if modify_doc_handler is not None else doc

        if not only_doc:
            if self.members:
                result += f"\n\n###{'#' * header_level} Allowed Values:\n\n"
                result += "- " + "\n- ".join(f"`{m.name}`" for m in self.members)

            if self.items:
                result += f"\n\n###{'#' * header_level} Dictionary Structure:\n\n"
                result += "```\n{"
                result += "\n ".join(
                    f"'{m.key}': <{m.type}> {'# optional' if not m.required else ''}" for m in self.items
                )
                result += "\n}\n```"

            if self.accepts:
                result += f"\n\n###{'#' * header_level} Converted Types:\n\n"
                result += "- " + "\n- ".join(self.accepts)

        return result


@dataclass(slots=True)
class SourceAndLineInfo:
    source: str
    line_no: int


@dataclass(slots=True)
class Error:
    message: str
    type_name: str
    source: Optional[str] = None
    line_no: Optional[int] = None
    message_traceback: Optional[List[SourceAndLineInfo]] = None
    traceback: Optional[List[SourceAndLineInfo]] = None


class KeywordArgumentKind(Enum):
    POSITIONAL_ONLY = "POSITIONAL_ONLY"
    POSITIONAL_ONLY_MARKER = "POSITIONAL_ONLY_MARKER"
    POSITIONAL_OR_NAMED = "POSITIONAL_OR_NAMED"
    VAR_POSITIONAL = "VAR_POSITIONAL"
    NAMED_ONLY_MARKER = "NAMED_ONLY_MARKER"
    NAMED_ONLY = "NAMED_ONLY"
    VAR_NAMED = "VAR_NAMED"


def robot_arg_repr(arg: Any) -> Optional[str]:
    robot_arg = cast(ArgInfo, arg)

    if robot_arg.default is robot_notset:
        return None

    if robot_arg.default is None:
        return "${None}"

    if isinstance(robot_arg.default, (int, float, bool)):
        return f"${{{robot_arg.default!r}}}"

    if isinstance(robot_arg.default, str) and robot_arg.default == "":
        return "${EMPTY}"

    if isinstance(robot_arg.default, str) and robot_arg.default == "\\ \\":
        return "${SPACE}"

    return str(robot_arg.default_repr)


@dataclass(slots=True)
class ArgumentInfo:
    name: str
    str_repr: str
    kind: KeywordArgumentKind
    required: bool
    default_value: Optional[Any] = None
    types: Optional[List[str]] = None
    literal_values: Optional[List[str]] = None
    is_keyword_name: bool = False
    is_keyword_argument: bool = False
    doc: str = field(default="", compare=False)
    # used type name -> name of the type documentation, as Libdoc computes it
    type_docs: Optional[Dict[str, str]] = field(default=None, compare=False)

    def __setstate__(self, state: Any) -> None:
        if isinstance(state, tuple):
            _, state = state
        if isinstance(state, dict):
            defaults = {f.name: f.default for f in fields(self) if f.default is not MISSING}
            for slot in self.__slots__:
                object.__setattr__(self, slot, state.get(slot, defaults.get(slot)))

    if RF_VERSION >= (7, 0):

        @staticmethod
        def _extract_literal_values(type_info: Any) -> Optional[List[str]]:
            if type_info is None:
                return None

            values: List[str] = []
            ArgumentInfo._collect_literal_values(type_info, values)
            return values or None

        # a static method rather than an inner function: an inner function that calls itself is a reference cycle
        @staticmethod
        def _collect_literal_values(type_info: Any, values: List[str]) -> None:
            if type_info.type is Literal and type_info.nested:
                for nested in type_info.nested:
                    values.append(nested.name.strip("'"))
            elif type_info.is_union and type_info.nested:
                for nested in type_info.nested:
                    ArgumentInfo._collect_literal_values(nested, values)

    else:

        @staticmethod
        def _extract_literal_values(type_info: Any) -> Optional[List[str]]:
            return None

    if RF_VERSION >= (7, 4):

        @staticmethod
        def _is_keyword_name_type(type_info: Any) -> bool:
            if type_info is None:
                return False
            if type_info.type is _KeywordName:
                return True
            if type_info.is_union and type_info.nested:
                return any(n.type is _KeywordName for n in type_info.nested)
            return False

        @staticmethod
        def _is_keyword_argument_type(type_info: Any) -> bool:
            if type_info is None:
                return False
            if type_info.type is _KeywordArgument:
                return True
            if type_info.is_union and type_info.nested:
                return any(n.type is _KeywordArgument for n in type_info.nested)
            return False

    else:

        @staticmethod
        def _is_keyword_name_type(type_info: Any) -> bool:
            return False

        @staticmethod
        def _is_keyword_argument_type(type_info: Any) -> bool:
            return False

    @staticmethod
    def from_robot(arg: Any) -> ArgumentInfo:
        robot_arg = cast(ArgInfo, arg)

        type_info = robot_arg.type if RF_VERSION >= (7, 0) else None

        return ArgumentInfo(
            name=robot_arg.name,
            default_value=robot_arg_repr(robot_arg),
            str_repr=str(arg),
            types=(
                robot_arg.types_reprs
                if RF_VERSION < (7, 0)
                else (
                    ([str(robot_arg.type)] if not robot_arg.type.is_union else [str(t) for t in robot_arg.type.nested])
                    if robot_arg.type
                    else None
                )
            ),
            kind=KeywordArgumentKind[robot_arg.kind],
            required=robot_arg.required,
            literal_values=ArgumentInfo._extract_literal_values(type_info),
            is_keyword_name=ArgumentInfo._is_keyword_name_type(type_info),
            is_keyword_argument=ArgumentInfo._is_keyword_argument_type(type_info),
        )

    def __str__(self) -> str:
        return self.signature()

    def signature(self, add_types: bool = True) -> str:
        prefix = ""
        if self.kind == KeywordArgumentKind.POSITIONAL_ONLY_MARKER:
            prefix = "*\u200d"
        elif self.kind == KeywordArgumentKind.NAMED_ONLY_MARKER:
            prefix = "/\u200d"
        elif self.kind == KeywordArgumentKind.VAR_NAMED:
            prefix = "*\u200d*\u200d"
        elif self.kind == KeywordArgumentKind.VAR_POSITIONAL:
            prefix = "*\u200d"
        elif self.kind == KeywordArgumentKind.NAMED_ONLY:
            prefix = "🏷\u200d"
        elif self.kind == KeywordArgumentKind.POSITIONAL_ONLY:
            prefix = "⟶\u200d"
        result = f"{prefix}{self.name!s}"
        if add_types:
            result += (
                f"{(': ' + (' | '.join(f'{s}' for s in self.types))) if self.types else ''}"
                f"{' =' if self.default_value is not None else ''}"
                f"{f' {self.default_value!s}' if self.default_value else ''}"
                if add_types
                else ""
            )
        return result

    def __hash__(self) -> int:
        return id(self)


DEPRECATED_PATTERN = re.compile(r"^\*DEPRECATED(?P<message>.*)\*(?P<doc>.*)")


@dataclass(slots=True)
class ArgumentSpec:
    name: Optional[str]
    type: str
    positional_only: List[str]
    positional_or_named: List[str]
    var_positional: Any
    named_only: Any
    var_named: Any
    embedded: Any
    defaults: Any
    types: Optional[Dict[str, str]] = None
    return_type: Optional[str] = None
    _robot_arguments: Any = field(init=False, default=None, repr=False, compare=False)

    def __getstate__(self) -> Dict[str, Any]:
        return {k: getattr(self, k) for k in self.__slots__ if k != "_robot_arguments"}

    def __setstate__(self, state: Any) -> None:
        if isinstance(state, dict):
            for k, v in state.items():
                object.__setattr__(self, k, v)
        else:
            # Legacy pickle format: tuple of (dict_or_none, slot_dict)
            _, slot_state = state
            for k, v in slot_state.items():
                object.__setattr__(self, k, v)
        object.__setattr__(self, "_robot_arguments", None)

    @staticmethod
    def from_robot_argument_spec(spec: Any) -> ArgumentSpec:
        return ArgumentSpec(
            name=spec.name,
            type=str(spec.type),
            positional_only=spec.positional_only,
            positional_or_named=spec.positional_or_named,
            var_positional=spec.var_positional,
            named_only=spec.named_only,
            var_named=spec.var_named,
            embedded=spec.embedded if RF_VERSION >= (7, 0) else None,
            defaults={k: str(v) for k, v in spec.defaults.items()} if spec.defaults else {},
            types={k: str(v) for k, v in spec.types.items()} if RF_VERSION > (7, 0) and spec.types else None,
            return_type=str(spec.return_type) if RF_VERSION > (7, 0) and spec.return_type else None,
        )

    def resolve(
        self,
        arguments: Any,
        variables: Any,
        resolve_named: bool = True,
        resolve_variables_until: Any = None,
        dict_to_kwargs: bool = False,
        validate: bool = True,
    ) -> Tuple[List[Any], List[Tuple[str, Any]]]:
        if self._robot_arguments is None:
            if RF_VERSION < (7, 0):
                self._robot_arguments = RobotArgumentSpec(
                    self.name,
                    self.type,
                    self.positional_only,
                    self.positional_or_named,
                    self.var_positional,
                    self.named_only,
                    self.var_named,
                    self.defaults,
                    None,
                )
            else:
                self._robot_arguments = RobotArgumentSpec(
                    self.name,
                    self.type,
                    self.positional_only,
                    self.positional_or_named,
                    self.var_positional,
                    self.named_only,
                    self.var_named,
                    self.defaults,
                    self.embedded,
                    None,
                )
        self._robot_arguments.name = self.name
        if validate:
            if RF_VERSION < (7, 0):
                resolver = ArgumentResolver(
                    self._robot_arguments,
                    resolve_named=resolve_named,
                    resolve_variables_until=resolve_variables_until,
                    dict_to_kwargs=dict_to_kwargs,
                )
            else:
                resolver = ArgumentResolver(
                    self._robot_arguments,
                    resolve_named=resolve_named,
                    resolve_args_until=resolve_variables_until,
                    dict_to_kwargs=dict_to_kwargs,
                )
            return cast(
                Tuple[List[Any], List[Tuple[str, Any]]],
                resolver.resolve(arguments, variables),
            )

        class MyNamedArgumentResolver(NamedArgumentResolver):
            def _raise_positional_after_named(self) -> None:
                pass

        positional, named = MyNamedArgumentResolver(self._robot_arguments).resolve(arguments, variables)
        if RF_VERSION < (7, 0):
            positional, named = ArgumentsVariableReplacer(resolve_variables_until).replace(positional, named, variables)
        else:
            positional, named = ArgumentsVariableReplacer(self._robot_arguments, resolve_variables_until).replace(
                positional, named, variables
            )
        positional, named = DictToKwargs(self._robot_arguments, dict_to_kwargs).handle(positional, named)
        return positional, named


@dataclass(slots=True, eq=False)
class KeywordDoc(SourceEntity):
    name: str = ""
    name_token: Optional[Token] = field(default=None, compare=False)
    arguments: List[ArgumentInfo] = field(default_factory=list, compare=False)
    arguments_spec: Optional[ArgumentSpec] = field(default=None, compare=False)
    argument_definitions: Optional[List[ArgumentDefinition]] = field(default=None, compare=False)
    doc: str = field(default="", compare=False)
    tags: List[str] = field(default_factory=list)
    type: str = "keyword"
    libname: Optional[str] = None
    libtype: Optional[str] = None
    longname: Optional[str] = None
    errors: Optional[List[Error]] = field(default=None, compare=False)
    doc_format: str = ROBOT_DOC_FORMAT
    is_error_handler: bool = False
    error_handler_message: Optional[str] = field(default=None, compare=False)
    is_initializer: bool = False
    is_registered_run_keyword: bool = field(default=False, compare=False)
    args_to_process: Optional[int] = field(default=None, compare=False)
    deprecated: bool = field(default=False, compare=False)
    return_type: Optional[str] = field(default=None, compare=False)
    return_doc: str = field(default="", compare=False)
    raises: Optional[List[Tuple[str, str]]] = field(default=None, compare=False)
    return_type_docs: Optional[Dict[str, str]] = field(default=None, compare=False)
    # documentation of arguments the keyword does not have, e.g. names accepted via `**kwargs`
    extra_argument_docs: Optional[List[Tuple[str, str]]] = field(default=None, compare=False)

    parent: Optional[LibraryDoc] = field(default=None, init=False)
    _hash_value: int = field(default=0, init=False, compare=False, hash=False, repr=False)
    _stable_id: str = field(default="", init=False, compare=False, hash=False, repr=False)
    _parent_stable_id: str = field(default="", init=False, compare=False, hash=False, repr=False)
    _matcher: Optional[KeywordMatcher] = field(default=None, init=False, compare=False, hash=False, repr=False)

    def _get_argument_definitions(self) -> Optional[List[ArgumentDefinition]]:
        return (
            [
                LibraryArgumentDefinition(
                    self.line_no if self.line_no is not None else -1,
                    col_offset=-1,
                    end_line_no=-1,
                    end_col_offset=-1,
                    source=self.source,
                    name="${" + a.name + "}",
                    name_token=None,
                    keyword_doc=self,
                )
                for a in self.arguments
            ]
            if self.arguments_spec is not None and not self.is_error_handler and self.arguments
            else []
        )

    def _compute_stable_id(self) -> str:
        h = hashlib.sha256()
        h.update(
            "\0".join(
                (
                    self.name,
                    self.longname or "",
                    self.source or "",
                    str(self.line_no),
                    str(self.col_offset),
                    str(self.end_line_no),
                    str(self.end_col_offset),
                    self.type,
                    self.libname or "",
                    self.libtype or "",
                    str(self.is_initializer),
                    str(self.is_error_handler),
                    self.doc_format,
                    "|".join(self.tags),
                )
            ).encode()
        )
        return h.hexdigest()

    def __post_init__(self) -> None:
        if self.argument_definitions is None:
            self.argument_definitions = self._get_argument_definitions()
        self._hash_value = hash(
            (
                self.name,
                self.longname,
                self.source,
                self.line_no,
                self.col_offset,
                self.end_line_no,
                self.end_col_offset,
                self.type,
                self.libname,
                self.libtype,
                self.is_initializer,
                self.is_error_handler,
                self.doc_format,
                tuple(self.tags),
            )
        )

    def _all_slots(self) -> Iterator[str]:
        for cls in type(self).__mro__:
            yield from getattr(cls, "__slots__", ())

    _EXCLUDED_FROM_STATE = frozenset({"_matcher", "parent", "_hash_value", "_stable_id"})

    def __getstate__(self) -> Dict[str, Any]:
        return {slot: getattr(self, slot) for slot in self._all_slots() if slot not in self._EXCLUDED_FROM_STATE}

    @classmethod
    def _field_default(cls, name: str) -> Any:
        f = cls.__dataclass_fields__.get(name)
        if f is None:
            return None
        if f.default is not MISSING:
            return f.default
        if f.default_factory is not MISSING:
            return f.default_factory()
        return None

    def __setstate__(self, state: Dict[str, Any]) -> None:
        for slot in self._all_slots():
            # a state written before a field existed gets the default of that field
            setattr(self, slot, state[slot] if slot in state else self._field_default(slot))
        self._matcher = None
        self.parent = None
        self._stable_id = ""
        self._hash_value = hash(
            (
                self.name,
                self.longname,
                self.source,
                self.line_no,
                self.col_offset,
                self.end_line_no,
                self.end_col_offset,
                self.type,
                self.libname,
                self.libtype,
                self.is_initializer,
                self.is_error_handler,
                self.doc_format,
                tuple(self.tags) if self.tags else (),
            )
        )

    @property
    def stable_id(self) -> str:
        if not self._stable_id:
            self._stable_id = self._compute_stable_id()
        return self._stable_id

    @property
    def parent_stable_id(self) -> str:
        return self._parent_stable_id

    def __str__(self) -> str:
        return f"{self.name}({', '.join(str(arg) for arg in self.arguments)})"

    @property
    def is_embedded(self) -> bool:
        return self.matcher.embedded_arguments is not None

    @property
    def matcher(self) -> KeywordMatcher:
        if self._matcher is None:
            self._matcher = KeywordMatcher(self.name)
        return self._matcher

    @property
    def is_deprecated(self) -> bool:
        return self.deprecated or DEPRECATED_PATTERN.match(self.doc) is not None

    @property
    def is_resource_keyword(self) -> bool:
        return self.libtype == "RESOURCE"

    @property
    def is_library_keyword(self) -> bool:
        return self.libtype == "LIBRARY"

    @property
    def deprecated_message(self) -> str:
        # Robot Framework's run-time warning takes the text after the closing `*` of the short doc;
        # BuiltIn writes its reason between the asterisks, so that is the fallback.
        short_doc: str = getshortdoc(self.doc)
        if not short_doc.startswith("*DEPRECATED") or "*" not in short_doc[1:]:
            return ""
        _, marker, after = short_doc.split("*", 2)
        return after.strip() or marker[len("DEPRECATED") :].strip()

    @property
    def name_range(self) -> Range:
        if self.name_token is not None:
            return range_from_token(self.name_token)

        return Range.invalid()

    @property
    def normalized_tags(self) -> List[str]:
        return [normalize(tag) for tag in self.tags]

    if RF_VERSION >= (6, 0):

        @property
        def is_private(self) -> bool:
            return "robot:private" in self.normalized_tags

    else:

        @property
        def is_private(self) -> bool:
            return False

    @property
    def range(self) -> Range:
        if self.name_token is not None:
            return range_from_token(self.name_token)

        return Range(
            start=Position(
                line=self.line_no - 1 if self.line_no > 0 else 0,
                character=max(self.col_offset, 0),
            ),
            end=Position(
                line=self.end_line_no - 1 if self.end_line_no >= 0 else max(0, self.line_no),
                character=self.end_col_offset if self.end_col_offset >= 0 else max(self.col_offset, 0),
            ),
        )

    def to_markdown(
        self,
        add_signature: bool = True,
        header_level: int = 2,
        add_type: bool = True,
        modify_doc_handler: Optional[Callable[[str], str]] = None,
        *,
        link_resolver: Optional[LinkResolver] = None,
        reference_targets: Optional[Mapping[str, ReferenceTarget]] = None,
        ascii_only: bool = False,
    ) -> str:
        """`ascii_only` marks the kinds of arguments as Libdoc does, for text written to a console."""
        result = ""

        # a library that renders all of its keywords builds the targets once
        targets = reference_targets if reference_targets is not None else self.get_reference_targets()

        if add_signature:
            result += self._get_signature(header_level, add_type, link_resolver, targets, ascii_only=ascii_only)

        if self.doc:
            if result:
                result += "\n\n"

            result += f"##{'#' * header_level} Documentation:\n"

            doc = self.format_text(self.doc, link_resolver=link_resolver, reference_targets=targets)
            if modify_doc_handler is not None:
                doc = modify_doc_handler(doc)
            result += doc

        return result

    def format_text(
        self,
        text: str,
        *,
        link_resolver: Optional[LinkResolver] = None,
        reference_targets: Optional[Mapping[str, ReferenceTarget]] = None,
    ) -> str:
        """Convert documentation text of this keyword to Markdown.

        Without a `link_resolver`, references become inline code, as in the hover.
        """
        targets = reference_targets if reference_targets is not None else self.get_reference_targets()

        if self.doc_format == ROBOT_DOC_FORMAT:
            return MarkDownFormatter(_name_linker(targets, link_resolver)).format(text)
        if self.doc_format == REST_DOC_FORMAT:
            return convert_from_rest(text)
        if self.doc_format == MARKDOWN_DOC_FORMAT:
            return normalize_markdown_doc(text, targets, link_resolver)
        return text

    def get_reference_targets(self) -> Optional[Mapping[str, ReferenceTarget]]:
        """What reference links can point to, only documentation written in Markdown has them."""
        if self.parent is None or not self.doc_format == MARKDOWN_DOC_FORMAT:
            return None
        return self.parent.get_reference_targets()

    def _format_doc_fragment(
        self,
        text: str,
        link_resolver: Optional[LinkResolver],
        targets: Optional[Mapping[str, ReferenceTarget]],
    ) -> str:
        if self.doc_format == ROBOT_DOC_FORMAT:
            text = MarkDownFormatter(_name_linker(targets, link_resolver)).format(text)
        elif self.doc_format == MARKDOWN_DOC_FORMAT:
            text = normalize_markdown_doc(text, targets, link_resolver)
        return re.sub(r"\n{3,}", "\n\n", text.strip())

    def argument_to_markdown(
        self,
        argument: ArgumentInfo,
        *,
        link_resolver: Optional[LinkResolver] = None,
        reference_targets: Optional[Mapping[str, ReferenceTarget]] = None,
    ) -> Optional[str]:
        """The description of an argument followed by the documentation of its types."""
        # a caller that renders several arguments of a keyword builds the targets once
        targets = reference_targets if reference_targets is not None else self.get_reference_targets()
        parts: List[str] = []
        if argument.doc:
            parts.append(self._format_doc_fragment(argument.doc, link_resolver, targets))
        if self.parent is not None:
            parts.extend(
                t.to_markdown(link_resolver=link_resolver, reference_targets=targets)
                for t in self.parent.get_types_for_argument(argument)
            )
        return "\n\n---\n\n".join(parts) or None

    def _format_description(
        self,
        text: str,
        link_resolver: Optional[LinkResolver],
        targets: Optional[Mapping[str, ReferenceTarget]],
    ) -> str:
        """A description of an argument, the return value or an exception as part of a list item."""
        lines = self._format_doc_fragment(text, link_resolver, targets).splitlines()
        if not lines:
            return ""
        # a description that starts with a list or a block quote needs its own block
        first = "\n\n  " if re.match(r"([-+*>]|\d+[.)])\s", lines[0]) else ""
        return first + "\n".join([lines[0], *(f"  {line}" if line else "" for line in lines[1:])])

    @staticmethod
    def _get_argument_prefix(argument: ArgumentInfo, ascii_only: bool = False) -> str:
        if argument.kind == KeywordArgumentKind.VAR_POSITIONAL:
            return "*"
        if argument.kind == KeywordArgumentKind.VAR_NAMED:
            return "**"
        if ascii_only:
            # the `/` and `*` marker entries of the argument list show these kinds
            return ""
        if argument.kind == KeywordArgumentKind.NAMED_ONLY:
            return "🏷"
        if argument.kind == KeywordArgumentKind.POSITIONAL_ONLY:
            return "⟶"
        return ""

    def _description_cell(
        self,
        text: str,
        link_resolver: Optional[LinkResolver],
        targets: Optional[Mapping[str, ReferenceTarget]],
    ) -> str:
        """A description as the single line of a table cell.

        The lines of a paragraph are joined with a space; a further paragraph,
        a list item and each line of a code block start a new line in the cell.
        """
        cell_lines: List[str] = []
        new_line = True
        in_code = False
        for raw_line in self._format_doc_fragment(text, link_resolver, targets).splitlines():
            line = raw_line.strip()
            if re.match(r"(`{3,}(?!.*`)|~{3,})", line):
                in_code = not in_code
                new_line = True
            elif not line:
                new_line = True
            elif in_code or new_line or re.match(r"([-+*]|\d+[.)])\s", line):
                cell_lines.append(line)
                new_line = False
            else:
                cell_lines[-1] += f" {line}"
        # an unescaped `|` would end the cell, also inside a code span
        return re.sub(r"(?<!\\)\|", r"\\|", "<br>".join(cell_lines))

    def _get_argument_table(
        self,
        arguments: List[ArgumentInfo],
        link_resolver: Optional[LinkResolver] = None,
        targets: Optional[Mapping[str, ReferenceTarget]] = None,
        with_descriptions: bool = False,
        ascii_only: bool = False,
    ) -> str:
        """The arguments as a table; with descriptions, they get a fifth column."""
        result = "\n| | | | | |" if with_descriptions else "\n| | | | |"
        result += "\n|:--|:--|:--|:--|:--|" if with_descriptions else "\n|:--|:--|:--|:--|"

        escaped_pipe = " \\| "

        def row(
            name: str,
            types: Sequence[str],
            type_docs: Optional[Mapping[str, str]],
            default_value: Optional[Any],
            description: str,
        ) -> str:
            type_cell = escaped_pipe.join(_type_markdown(s, type_docs, link_resolver, True) for s in types)
            cells = (
                f"\n| `{name}`"
                f"| {': ' if types else ' '}"
                f"{type_cell} "
                f"| {'=' if default_value is not None else ''} "
                f"| {f'`{default_value!s}`' if default_value else ''} |"
            )
            return f"{cells} {description} |" if with_descriptions else cells

        for a in arguments:
            if a.kind in [KeywordArgumentKind.NAMED_ONLY_MARKER, KeywordArgumentKind.POSITIONAL_ONLY_MARKER]:
                result += row(a.str_repr, (), None, None, "")
                continue
            description = self._description_cell(a.doc, link_resolver, targets) if with_descriptions and a.doc else ""
            result += row(
                f"{self._get_argument_prefix(a, ascii_only)}{a.name!s}",
                a.types or (),
                a.type_docs,
                a.default_value,
                description,
            )
        if with_descriptions:
            # names the documentation describes without being arguments, like ones taken by `**kwargs`
            for name, doc in self.extra_argument_docs or []:
                result += row(name, (), None, None, self._description_cell(doc, link_resolver, targets))
        return result

    def _get_signature(
        self,
        header_level: int,
        add_type: bool = True,
        link_resolver: Optional[LinkResolver] = None,
        targets: Optional[Mapping[str, ReferenceTarget]] = None,
        *,
        ascii_only: bool = False,
    ) -> str:
        if add_type:
            result = (
                f"#{'#' * header_level} "
                f"{(self.libtype or 'Library').capitalize() if self.is_initializer else 'Keyword'} "
                f"*{_heading_name(self.name)}*\n"
            )
        else:
            if not self.is_initializer:
                result = f"\n\n#{'#' * header_level} {_heading_name(self.name)}\n"
            else:
                result = ""

        # on the console, the `/` and `*` markers stand in the table as in Libdoc's signature
        arguments = [
            a
            for a in self.arguments
            if ascii_only
            or a.kind not in [KeywordArgumentKind.NAMED_ONLY_MARKER, KeywordArgumentKind.POSITIONAL_ONLY_MARKER]
        ]
        has_descriptions = any(a.doc for a in arguments) or bool(self.extra_argument_docs)

        if self.arguments or has_descriptions:
            result += f"\n##{'#' * header_level} Arguments: \n"

            result += self._get_argument_table(
                arguments, link_resolver, targets, with_descriptions=has_descriptions, ascii_only=ascii_only
            )

        if self.return_type:
            if result:
                result += "\n\n"

            result += (
                f"**Return Type**: {_type_markdown(self.return_type, self.return_type_docs, link_resolver, False)}"
            )
            if self.return_doc:
                dash = " - " if ascii_only else " — "
                result += f"{dash}{self._format_description(self.return_doc, link_resolver, targets)}"
            result += "\n"
        elif self.return_doc:
            if result:
                result += "\n\n"

            result += f"**Returns**: {self._format_description(self.return_doc, link_resolver, targets)}\n"

        if self.raises:
            if result:
                result += "\n\n"

            result += "**Raises**: "
            for name, description in self.raises:
                result += f"\n- `{name}`: {self._format_description(description, link_resolver, targets)}"
            result += "\n"

        if self.tags:
            if result:
                result += "\n\n"

            result += "**Tags**: \n- "
            result += "\n- ".join(self.tags)

        return result

    @property
    def signature(self) -> str:
        return (
            f'({self.type}) "{self.name}": ('
            + ", ".join(
                str(a)
                for a in self.arguments
                if a.kind
                not in [
                    KeywordArgumentKind.POSITIONAL_ONLY_MARKER,
                    KeywordArgumentKind.NAMED_ONLY_MARKER,
                ]
            )
            + ")"
        )

    def parameter_signature(self, full_signatures: Optional[Sequence[int]] = None, *, ascii_only: bool = False) -> str:
        if ascii_only:
            # Libdoc's signature: `table, /, column, *names, limit: int = 10, **options`
            return "(" + ", ".join(a.str_repr for a in self.arguments) + ")"
        return (
            "("
            + ", ".join(
                a.signature(full_signatures is None or i in full_signatures)
                for i, a in enumerate(self.arguments)
                if a.kind
                not in [
                    KeywordArgumentKind.POSITIONAL_ONLY_MARKER,
                    KeywordArgumentKind.NAMED_ONLY_MARKER,
                ]
            )
            + ")"
        )

    if RF_VERSION < (7, 0):

        def is_reserved(self) -> bool:
            return self.libname == RESERVED_LIBRARY_NAME

    else:

        def is_reserved(self) -> bool:
            return False

    def is_any_run_keyword(self) -> bool:
        return self.libname == BUILTIN_LIBRARY_NAME and self.name in ALL_RUN_KEYWORDS

    def is_run_keyword(self) -> bool:
        return self.libname == BUILTIN_LIBRARY_NAME and self.name in RUN_KEYWORD_NAMES

    def is_run_keyword_with_condition(self) -> bool:
        return self.libname == BUILTIN_LIBRARY_NAME and self.name in RUN_KEYWORD_WITH_CONDITION_NAMES

    def run_keyword_condition_count(self) -> int:
        return (
            RUN_KEYWORD_WITH_CONDITION_NAMES[self.name]
            if self.libname == BUILTIN_LIBRARY_NAME and self.name in RUN_KEYWORD_WITH_CONDITION_NAMES
            else 0
        )

    def is_run_keyword_if(self) -> bool:
        return self.libname == BUILTIN_LIBRARY_NAME and self.name == RUN_KEYWORD_IF_NAME

    def is_run_keywords(self) -> bool:
        return self.libname == BUILTIN_LIBRARY_NAME and self.name == RUN_KEYWORDS_NAME

    def __eq__(self, other: object) -> bool:
        if not isinstance(other, KeywordDoc):
            return NotImplemented
        return (
            self.name == other.name
            and self.longname == other.longname
            and self.source == other.source
            and self.line_no == other.line_no
            and self.col_offset == other.col_offset
            and self.end_line_no == other.end_line_no
            and self.end_col_offset == other.end_col_offset
            and self.type == other.type
            and self.libname == other.libname
            and self.libtype == other.libtype
            and self.is_initializer == other.is_initializer
            and self.is_error_handler == other.is_error_handler
            and self.doc_format == other.doc_format
            and self.tags == other.tags
        )

    def __hash__(self) -> int:
        return self._hash_value


class KeywordError(Exception):
    def __init__(
        self,
        *args: Any,
        multiple_keywords: Optional[List[KeywordDoc]] = None,
        **kwargs: Any,
    ) -> None:
        super().__init__(*args, **kwargs)
        self.multiple_keywords = multiple_keywords


@dataclass(slots=True)
class KeywordStore:
    source: Optional[str] = None
    source_type: Optional[str] = None
    keywords: List[KeywordDoc] = field(default_factory=list)
    _index: Optional[Dict[str, List[KeywordDoc]]] = field(default=None, init=False, compare=False, repr=False)
    _embedded: Optional[List[KeywordDoc]] = field(default=None, init=False, compare=False, repr=False)

    def _ensure_index(self) -> Tuple[Dict[str, List[KeywordDoc]], List[KeywordDoc]]:
        if self._index is not None:
            return self._index, self._embedded  # type: ignore[return-value]
        index: Dict[str, List[KeywordDoc]] = {}
        embedded: List[KeywordDoc] = []
        for kw in self.keywords:
            if kw.matcher.embedded_arguments is not None:
                embedded.append(kw)
            else:
                key = kw.matcher.normalized_name
                bucket = index.get(key)
                if bucket is None:
                    index[key] = [kw]
                else:
                    bucket.append(kw)
        self._index = index
        self._embedded = embedded
        return index, embedded

    def __getstate__(self) -> Dict[str, Any]:
        return {
            "source": self.source,
            "source_type": self.source_type,
            "keywords": self.keywords,
        }

    def __setstate__(self, state: Dict[str, Any]) -> None:
        self.source = state.get("source")
        self.source_type = state.get("source_type")
        self.keywords = state.get("keywords", [])
        self._index = None
        self._embedded = None

    def __getitem__(self, key: str) -> KeywordDoc:
        items = list(self.iter_all(key))

        if not items:
            raise KeyError
        if len(items) == 1:
            return items[0]

        if self.source and self.source_type:
            file_info = ""
            if self.source_type == "RESOURCE":
                file_info += f"Resource file '{self.source}'"
            elif self.source_type == "LIBRARY":
                file_info += f"Test library '{self.source}'"
            elif self.source_type == "TESTCASE":
                file_info += "Test case file"
            else:
                file_info += f"File '{self.source}'"
        else:
            file_info = "File"
        error = [f"{file_info} contains multiple keywords matching name '{key}':"]
        names = sorted(v.name for v in items)
        raise KeywordError(
            "\n    ".join(error + names),
            multiple_keywords=[v for v in items],
        )

    def __contains__(self, _x: object) -> bool:
        if type(_x) is KeywordMatcher:
            _x = _x.name
        if type(_x) is not str:
            return False
        index, embedded = self._ensure_index()
        normalized = normalize(_x)
        if index.get(normalized):
            return True
        return any(kw.matcher.match_string(_x) for kw in embedded)

    def __len__(self) -> int:
        return len(self.keywords)

    def __bool__(self) -> bool:
        return len(self) > 0

    def items(self) -> AbstractSet[Tuple[str, KeywordDoc]]:
        return {(v.name, v) for v in self.keywords}

    def keys(self) -> AbstractSet[str]:
        return {v.name for v in self.keywords}

    def values(self) -> AbstractSet[KeywordDoc]:
        return set(self.keywords)

    def __iter__(self) -> Iterator[KeywordDoc]:
        return self.keywords.__iter__()

    def get(self, key: str, default: Optional[KeywordDoc] = None) -> Optional[KeywordDoc]:
        try:
            return self.__getitem__(key)
        except KeyError:
            return default

    def get_all(self, key: str) -> List[KeywordDoc]:
        return list(self.iter_all(key))

    def iter_all(self, key: str) -> Iterable[KeywordDoc]:
        index, embedded = self._ensure_index()
        normalized = normalize(key)
        matches = index.get(normalized, [])
        embedded_matches = [kw for kw in embedded if kw.matcher.match_string(key)]
        if embedded_matches:
            return [*embedded_matches, *matches]
        return matches


@dataclass(slots=True)
class ModuleSpec:
    name: str
    origin: Optional[str]
    submodule_search_locations: Optional[List[str]]
    member_name: Optional[str]


class LibraryType(Enum):
    CLASS = "CLASS"
    MODULE = "MODULE"
    HYBRID = "HYBRID"
    DYNAMIC = "DYNAMIC"


ROBOT_DEFAULT_SCOPE = "TEST"

RE_INLINE_LINK = re.compile(r"([\`])((?:\1|.)+?)\1", re.VERBOSE)
RE_HEADERS = re.compile(r"^(#{2,9})\s+(\S.*)$", re.MULTILINE)


@dataclass(slots=True, eq=False)
class LibraryDoc:
    name: str = ""
    doc: str = field(default="", compare=False)
    version: str = ""
    type: str = "LIBRARY"
    scope: str = ROBOT_DEFAULT_SCOPE
    named_args: bool = True
    doc_format: str = ROBOT_DOC_FORMAT
    source: Optional[str] = None
    line_no: int = -1
    end_line_no: int = -1
    _inits: KeywordStore = field(default_factory=KeywordStore, compare=False)
    _keywords: KeywordStore = field(default_factory=KeywordStore, compare=False)
    types: List[TypeDoc] = field(default_factory=list)
    module_spec: Optional[ModuleSpec] = None
    member_name: Optional[str] = None
    errors: Optional[List[Error]] = field(default=None, compare=False)
    python_path: Optional[List[str]] = None
    stdout: Optional[str] = field(default=None, compare=False)
    has_listener: Optional[bool] = None
    library_type: Optional[LibraryType] = None
    loaded_without_arguments: bool = False
    _source_id: Optional[FileId] = field(default=None, init=False, compare=False, hash=False, repr=False)
    _hash_value: int = field(default=0, init=False, compare=False, hash=False, repr=False)
    _stable_id: str = field(default="", init=False, compare=False, hash=False, repr=False)

    @property
    def source_id(self) -> Optional[FileId]:
        if self._source_id is None and self.source is not None:
            self._source_id = file_id(self.source)
        return self._source_id

    @property
    def inits(self) -> KeywordStore:
        return self._inits

    def _set_inits(self, value: KeywordStore) -> None:
        self._inits = value
        self._update_keywords(self._inits)

    @property
    def keywords(self) -> KeywordStore:
        return self._keywords

    def _set_keywords(self, value: KeywordStore) -> None:
        self._keywords = value
        self._update_keywords(self._keywords)

    def _update_keywords(self, keywords: Optional[Iterable[KeywordDoc]]) -> None:
        if not keywords:
            return

        for k in keywords:
            k.parent = self
            k._parent_stable_id = self._stable_id

    def _compute_stable_id(self) -> str:
        h = hashlib.sha256()
        h.update(
            "\0".join(
                (
                    self.name,
                    self.source or "",
                    str(self.line_no),
                    str(self.end_line_no),
                    self.version,
                    self.type,
                    self.scope,
                    self.doc_format,
                    self.member_name or "",
                )
            ).encode()
        )
        return h.hexdigest()

    def __post_init__(self) -> None:
        self._update_keywords(self._inits)
        self._update_keywords(self._keywords)
        self._hash_value = hash(
            (
                self.name,
                self.source,
                self.line_no,
                self.end_line_no,
                self.version,
                self.type,
                self.scope,
                self.doc_format,
                self.member_name,
            )
        )

    @property
    def stable_id(self) -> str:
        if not self._stable_id:
            self._stable_id = self._compute_stable_id()
        return self._stable_id

    def _all_slots(self) -> Iterator[str]:
        for cls in type(self).__mro__:
            yield from getattr(cls, "__slots__", ())

    _EXCLUDED_FROM_STATE = frozenset({"_source_id", "_hash_value", "_stable_id"})

    def __getstate__(self) -> Dict[str, Any]:
        return {slot: getattr(self, slot) for slot in self._all_slots() if slot not in self._EXCLUDED_FROM_STATE}

    def __setstate__(self, state: Dict[str, Any]) -> None:
        for slot in self._all_slots():
            setattr(self, slot, state.get(slot, None))
        self._hash_value = hash(
            (
                self.name,
                self.source,
                self.line_no,
                self.end_line_no,
                self.version,
                self.type,
                self.scope,
                self.doc_format,
                self.member_name,
            )
        )
        self._update_keywords(self._inits)
        self._update_keywords(self._keywords)

    def __eq__(self, other: object) -> bool:
        if not isinstance(other, LibraryDoc):
            return NotImplemented
        return (
            self.name == other.name
            and self.source == other.source
            and self.line_no == other.line_no
            and self.end_line_no == other.end_line_no
            and self.version == other.version
            and self.type == other.type
            and self.scope == other.scope
            and self.doc_format == other.doc_format
            and self.member_name == other.member_name
        )

    def __hash__(self) -> int:
        return self._hash_value

    def get_types(self, type_names: Optional[List[str]]) -> List[TypeDoc]:
        def alias(s: str) -> str:
            if s == "boolean":
                return "bool"
            return s

        if not type_names:
            return []

        return [t for t in self.types if alias(t.name) in type_names]

    def get_types_for_argument(self, argument: ArgumentInfo) -> List[TypeDoc]:
        """The type documentation of the types of an argument.

        The names of the used types and of their documentation differ for type
        aliases and for standard types such as `int` (`integer`), so the mapping
        Libdoc computed is used when it exists.
        """
        if argument.type_docs:
            names = set(argument.type_docs.values())
            return [t for t in self.types if t.name in names]

        return self.get_types(argument.types)

    def get_reference_targets(self) -> Dict[str, ReferenceTarget]:
        """What reference links (`[Name]`) in Markdown documentation and names in
        backticks in Robot Framework's format of this library can point to.

        The same targets in the same order of precedence as in Libdoc: the default
        sections, keywords and their types, then headings and reference
        definitions of the introduction.
        """
        targets: Dict[str, ReferenceTarget] = {}

        def add(reference: str, kind: str, name: str, url: Optional[str] = None) -> None:
            targets[normalize_reference(reference)] = ReferenceTarget(kind, name, url)

        for reference, section in (
            ("introduction", "Introduction"),
            ("library introduction", "Introduction"),
            ("importing", "Importing"),
            ("library importing", "Importing"),
            ("keywords", "Keywords"),
        ):
            add(reference, REFERENCE_SECTION, section)

        for type_doc in self.types:
            add(type_doc.name, REFERENCE_TYPE, type_doc.name)
        for kw in self.keywords.keywords:
            add(kw.name, REFERENCE_KEYWORD, kw.name)
            for type_docs in (*(a.type_docs for a in kw.arguments), kw.return_type_docs):
                for used_name, type_doc_name in (type_docs or {}).items():
                    add(used_name, REFERENCE_TYPE, type_doc_name)

        if self.doc and self.doc_format == MARKDOWN_DOC_FORMAT:
            for reference, url in extract_reference_definitions(self.doc).items():
                targets[reference] = ReferenceTarget(REFERENCE_LINK, reference, url)
        for title in self.get_introduction_headings():
            add(title, REFERENCE_SECTION, title)

        return targets

    def get_introduction_headings(self) -> List[str]:
        """The titles of the headings of the introduction that references can name."""
        if self.doc and self.doc_format == MARKDOWN_DOC_FORMAT:
            return [title for _, title in iter_headings(self.doc)]
        if self.doc and self.doc_format == ROBOT_DOC_FORMAT:
            headers = RobotHeaderFormatter()
            return [match.group(2) for line in self.doc.splitlines() if (match := headers.match(line.strip()))]
        return []

    @property
    def is_deprecated(self) -> bool:
        return DEPRECATED_PATTERN.match(self.doc) is not None

    @property
    def deprecated_message(self) -> str:
        if (m := DEPRECATED_PATTERN.match(self.doc)) is not None:
            return m.group("message").strip()
        return ""

    @property
    def range(self) -> Range:
        return Range(
            start=Position(line=self.line_no - 1 if self.line_no >= 0 else 0, character=0),
            end=Position(
                line=self.end_line_no - 1 if self.end_line_no >= 0 else max(self.line_no, 0),
                character=0,
            ),
        )

    def to_markdown(
        self,
        add_signature: bool = True,
        only_doc: bool = True,
        header_level: int = 2,
        *,
        link_resolver: Optional[LinkResolver] = None,
        ascii_only: bool = False,
    ) -> str:
        if not only_doc:
            return self._page_to_markdown(header_level, link_resolver, ascii_only=ascii_only)

        with io.StringIO(newline="\n") as result:

            def write_lines(*args: str) -> None:
                result.writelines(i + "\n" for i in args)

            # with a link resolver, the names of every format link, as on the full page
            targets = (
                self.get_reference_targets()
                if link_resolver is not None or self.doc_format == MARKDOWN_DOC_FORMAT
                else None
            )

            if add_signature and any(v for v in self.inits.values() if v.arguments):
                for i in self.inits.values():
                    init_markdown = i.to_markdown(
                        header_level=header_level,
                        link_resolver=link_resolver,
                        reference_targets=targets,
                        ascii_only=ascii_only,
                    )
                    write_lines(init_markdown, "", "---")

            result.write(self._get_title_markdown(header_level))

            if self.doc:
                write_lines(f"##{'#' * header_level} Introduction", "")

                if self.doc_format == ROBOT_DOC_FORMAT:
                    doc = MarkDownFormatter(_name_linker(targets, link_resolver)).format(self.doc)
                    result.write(replace_toc(doc, self._get_toc_sections(only_doc)))

                elif self.doc_format == REST_DOC_FORMAT:
                    result.write(convert_from_rest(self.doc))
                elif self.doc_format == MARKDOWN_DOC_FORMAT:
                    doc = normalize_markdown_doc(self.doc, targets, link_resolver)
                    result.write(replace_toc(doc, self._get_toc_sections(only_doc)))
                else:
                    result.write(self.doc)

            # linking `names` in backticks to headings belongs to the Robot format; with a link resolver,
            # the names are linked already, and this would link the code of type links once more
            if self.doc_format == MARKDOWN_DOC_FORMAT or link_resolver is not None:
                return result.getvalue()

            return self._link_inline_links(result.getvalue())

    def _get_title_markdown(self, header_level: int) -> str:
        result = f"#{'#' * header_level} {(self.type.capitalize()) if self.type else 'Unknown'} *{self.name}*\n\n"

        # resource and suite files show GLOBAL, as in Libdoc; variable files have no scope in Robot Framework
        scope = self.scope if self.type != "VARIABLES" else ""

        if self.version or scope:
            result += "|  |  |\n| :--- | :--- |\n"

            if self.version:
                result += f"| **Library Version:** | {self.version} |\n"
            if scope:
                result += f"| **Library Scope:** | {scope} |\n"

            result += "\n\n"

        return result

    def get_page_keywords(self) -> List[KeywordDoc]:
        """The keywords of the full page: ordered by name as Libdoc orders them, private keywords left out."""
        return sorted(
            (kw for kw in self.keywords.values() if not kw.is_private), key=lambda kw: (kw.name.lower(), kw.name)
        )

    def get_page_types(self) -> List[TypeDoc]:
        """The data types of the full page, ordered by name as Libdoc orders them."""
        return sorted(self.types, key=lambda t: (t.name.lower(), t.name))

    def get_page_anchors(self, page: str, header_level: int = 0) -> Tuple[List[str], Dict[str, str]]:
        """The anchors of the keyword headings of a full page, in the order of
        `get_page_keywords`, and of its type headings, by type name.

        Headings are matched by their title, so other headings in a section do
        not shift them; a keyword whose heading is missing gets an empty anchor.
        """
        keyword_anchors = _match_heading_anchors(
            section_anchors(page, "Keywords", header_level + 2),
            # the finished page writes the variables in a name as inline code
            [{name, code_span_variables(name)} for name in (_heading_name(kw.name) for kw in self.get_page_keywords())],
        )

        page_types = self.get_page_types()
        type_anchors = _match_heading_anchors(
            section_anchors(page, "Data types", header_level + 2),
            [{f"{type_doc.name} ({type_doc.type})"} for type_doc in page_types],
        )

        return keyword_anchors, {t.name: anchor for t, anchor in zip(page_types, type_anchors) if anchor}

    def _page_to_markdown(
        self, header_level: int, link_resolver: Optional[LinkResolver], *, ascii_only: bool = False
    ) -> str:
        """The full page of `robotcode doc lib`, the REPL's `.doc` and the documentation view."""
        head, keywords, tail = self._get_page_parts(header_level, link_resolver, ascii_only=ascii_only)

        # Only the assembled page knows its headings: an anchor can carry a number, and a
        # private keyword or a section the page leaves out has no heading at all.
        page = head + keywords + tail
        keyword_anchors: Dict[str, str] = {}
        for title, anchor in section_anchors(page, "Keywords", header_level + 2):
            keyword_anchors.setdefault(normalize_reference(_heading_title_name(title)), anchor)
        # the headings of the introduction win over the page's own sections, as the targets of Libdoc do
        section_anchors_by_title: Dict[str, str] = {}
        introduction: Dict[str, str] = {}
        in_introduction = False
        for level, title, anchor in heading_anchors(page):
            if level == header_level + 2:
                in_introduction = title == "Introduction"
                section_anchors_by_title.setdefault(normalize_reference(_heading_title_name(title)), anchor)
            elif level > header_level + 2 and in_introduction:
                introduction.setdefault(normalize_reference(_heading_title_name(title)), anchor)
        section_anchors_by_title.update(introduction)
        _, type_anchors = self.get_page_anchors(page, header_level)

        def resolver(kind: str, name: str) -> Optional[str]:
            if kind == REFERENCE_TYPE:
                anchor = type_anchors.get(name)
            else:
                link = link_resolver(kind, name) if link_resolver is not None else None
                if link is None or not link.startswith("#"):
                    return link
                anchors = keyword_anchors if kind == REFERENCE_KEYWORD else section_anchors_by_title
                anchor = anchors.get(normalize_reference(name))
            return f"#{anchor}" if anchor is not None else None

        head, keywords, tail = self._get_page_parts(header_level, resolver, ascii_only=ascii_only)

        page = head + keywords + tail
        if keywords:
            index_anchors, _ = self.get_page_anchors(page, header_level)
            index = "\n".join(
                f"- [{escape_link_text(kw.name)}](#{anchor})"
                for kw, anchor in zip(self.get_page_keywords(), index_anchors)
                if anchor
            )
            page = f"{head}{index}\n\n{keywords}{tail}"

        if self.doc_format not in (REST_DOC_FORMAT, HTML_DOC_FORMAT):
            page = code_span_variables(page)

        return f"{page.rstrip()}\n"

    def _get_page_parts(
        self, header_level: int, link_resolver: Optional[LinkResolver], *, ascii_only: bool = False
    ) -> Tuple[str, str, str]:
        """The page up to the keyword entries, the keyword entries, and the rest of the page."""
        targets = self.get_reference_targets()
        separator = "\n\n---\n\n"
        # each documentation on the page keeps the URLs of its own reference definitions
        labels: Dict[str, str] = {}

        head = self._get_title_markdown(header_level)
        if self.doc:
            head += f"##{'#' * header_level} Introduction\n\n"
            head += unique_reference_labels(
                self._get_page_introduction(header_level, link_resolver, targets).strip(), labels
            )

        if any(v for v in self.inits.values() if v.arguments):
            head = f"{head.rstrip()}{separator}##{'#' * header_level} Importing\n\n"
            head += separator.join(
                unique_reference_labels(
                    self._get_page_entry(kw, header_level, link_resolver, targets, ascii_only), labels
                )
                for kw in self.inits.values()
            )

        keywords = ""
        page_keywords = self.get_page_keywords()
        if page_keywords:
            head = f"{head.rstrip()}{separator}##{'#' * header_level} Keywords\n\n"
            keywords = separator.join(
                unique_reference_labels(
                    self._get_page_entry(kw, header_level, link_resolver, targets, ascii_only), labels
                )
                for kw in page_keywords
            )

        tail = ""
        if self.types:
            if not keywords:
                head = head.rstrip()
            tail += f"{separator}##{'#' * header_level} Data types\n\n"
            tail += separator.join(
                unique_reference_labels(
                    t.to_markdown(
                        header_level=header_level + 1,
                        link_resolver=link_resolver,
                        reference_targets=targets,
                        # headings in the documentation sit below the type's `Documentation:`
                        modify_doc_handler=_page_heading_shift(t.doc_format, header_level + 3),
                    ).strip(),
                    labels,
                )
                for t in self.get_page_types()
            )

        return head.lstrip(), keywords, tail

    def _get_page_introduction(
        self, header_level: int, link_resolver: Optional[LinkResolver], targets: Mapping[str, ReferenceTarget]
    ) -> str:
        if self.doc_format == ROBOT_DOC_FORMAT:
            doc = MarkDownFormatter(_name_linker(targets, link_resolver)).format(self.doc)
            doc = replace_toc(doc, self._get_toc_sections(only_doc=False))
        elif self.doc_format == REST_DOC_FORMAT:
            doc = convert_from_rest(self.doc)
        elif self.doc_format == MARKDOWN_DOC_FORMAT:
            doc = normalize_markdown_doc(self.doc, targets, link_resolver)
            doc = replace_toc(doc, self._get_toc_sections(only_doc=False))
        else:
            doc = self.doc

        # the headings of the introduction sit below `Introduction`, its table of contents is already built
        shift = _page_heading_shift(self.doc_format, header_level + 1)
        return shift(doc) if shift is not None else doc

    @staticmethod
    def _get_page_entry(
        kw: KeywordDoc,
        header_level: int,
        link_resolver: Optional[LinkResolver],
        targets: Mapping[str, ReferenceTarget],
        ascii_only: bool = False,
    ) -> str:
        return kw.to_markdown(
            header_level=header_level + 2,
            add_type=False,
            # headings in the documentation sit below the keyword's `Documentation:`
            modify_doc_handler=_page_heading_shift(kw.doc_format, header_level + 3),
            link_resolver=link_resolver,
            reference_targets=targets,
            ascii_only=ascii_only,
        ).strip()

    @property
    def source_or_origin(self) -> Optional[str]:
        if self.source is not None:
            return self.source
        if self.module_spec is not None:
            if self.module_spec.origin is not None:
                return self.module_spec.origin

            if self.module_spec.submodule_search_locations:
                for e in self.module_spec.submodule_search_locations:
                    p = Path(e, "__init__.py")
                    if p.exists():
                        return str(p)

        return None

    def _link_inline_links(self, text: str) -> str:
        headers = [v.group(2) for v in RE_HEADERS.finditer(text)]

        def repl(m: re.Match) -> str:  # type: ignore
            if m.group(2) in headers:
                return f"[{m.group(2)!s}](#{slugify(str(m.group(2)))})"
            return str(m.group(0))

        return str(RE_INLINE_LINK.sub(repl, text))

    def _get_toc_sections(self, only_doc: bool = True) -> List[str]:
        """The sections a full rendering has besides the ones of the introduction."""
        entries: List[str] = []
        if not only_doc:
            if any(v for v in self.inits.values() if v.arguments):
                entries.append("Importing")
            if self.get_page_keywords():
                entries.append("Keywords")
            if self.types:
                entries.append("Data types")
        return entries


def var_repr(value: Any) -> str:
    if value is None:
        return ""

    if isinstance(value, NativeValue):
        value = value.value

    if value is None:
        return "${None}"

    if isinstance(value, (int, float, bool)):
        return f"${{{value!r}}}"

    if isinstance(value, str) and value == "":
        return "${EMPTY}"

    if isinstance(value, str) and value == " ":
        return "${SPACE}"

    if isinstance(value, str):
        return value

    return "${{ " + repr(value) + " }}"


@dataclass(slots=True, eq=False)
class VariablesDoc(LibraryDoc):
    type: str = "VARIABLES"
    scope: str = "GLOBAL"

    variables: List[ImportedVariableDefinition] = field(default_factory=list)

    def to_markdown(
        self,
        add_signature: bool = True,
        only_doc: bool = True,
        header_level: int = 2,
        *,
        link_resolver: Optional[LinkResolver] = None,
        ascii_only: bool = False,
    ) -> str:
        result = super(VariablesDoc, self).to_markdown(
            add_signature, only_doc, header_level, link_resolver=link_resolver, ascii_only=ascii_only
        )

        if self.variables:
            result += "\n---\n\n"

            result += "\n```robotframework"
            result += "\n*** Variables ***"

            for var in self.variables:
                result += "\n" + var.name
                if var.has_value:
                    result += "    " + var_repr(var.value)
                else:
                    result += "    ..."
            result += "\n```"

        return result


@dataclass(slots=True, eq=False)
class ResourceDoc(LibraryDoc):
    type: str = "RESOURCE"
    scope: str = "GLOBAL"

    resource_imports: List[Import] = field(default_factory=list, compare=False)
    resource_variables: List[VariableDefinition] = field(default_factory=list, compare=False)
    # why Robot Framework refuses to import the file as a resource; not in `errors`, which the file reports itself
    import_error: Optional[Error] = field(default=None, compare=False)
    # the file's `allow` and `deny` comments
    capability_rules: CapabilityRules = field(default_factory=CapabilityRules, compare=False)


@functools.lru_cache(maxsize=1024)
def is_library_by_path(path: str) -> bool:
    return path.lower().endswith((".py", "/", os.sep))


@functools.lru_cache(maxsize=1024)
def is_variables_by_path(path: str) -> bool:
    if RF_VERSION >= (6, 1):
        return path.lower().endswith((".py", ".yml", ".yaml", ".json", "/", os.sep))
    return path.lower().endswith((".py", ".yml", ".yaml", "/", os.sep))


def _update_env(working_dir: str = ".") -> None:
    os.chdir(Path(working_dir))


def get_module_spec(module_name: str) -> Optional[ModuleSpec]:
    import importlib.util

    result = None
    member_name: Optional[str] = None
    while result is None:
        try:
            result = importlib.util.find_spec(module_name)
        except (SystemExit, KeyboardInterrupt):
            raise
        except BaseException:
            pass
        if result is None:
            splitted = module_name.rsplit(".", 1)
            if len(splitted) <= 1:
                break
            module_name, m = splitted
            if m:
                member_name = m + "." + member_name if m and member_name is not None else m

    if result is not None:
        return ModuleSpec(
            name=result.name,
            origin=result.origin,
            submodule_search_locations=(
                list(result.submodule_search_locations) if result.submodule_search_locations else None
            ),
            member_name=member_name,
        )
    return None


class KeywordWrapper:
    def __init__(self, kw: Any, source: str) -> None:
        self.kw = kw
        self.lib_source = source

    @property
    def name(self) -> Any:
        return self.kw.name

    @property
    def arguments(self) -> Any:
        return self.kw.arguments

    @property
    def doc(self) -> Any:
        try:
            return self.kw.doc
        except (SystemExit, KeyboardInterrupt):
            raise
        except BaseException:
            return ""

    @property
    def tags(self) -> Any:
        try:
            return self.kw.tags
        except (SystemExit, KeyboardInterrupt):
            raise
        except BaseException:
            return []

    @property
    def source(self) -> Any:
        try:
            return str(self.kw.source) if self.kw.source is not None else self.source
        except (SystemExit, KeyboardInterrupt):
            raise
        except BaseException:
            return str(self.lib_source) if self.lib_source is not None else self.lib_source

    @property
    def lineno(self) -> Any:
        try:
            return self.kw.lineno
        except (SystemExit, KeyboardInterrupt):
            raise
        except BaseException:
            return 0

    @property
    def libname(self) -> Any:
        try:
            return self.kw.libname
        except (SystemExit, KeyboardInterrupt):
            raise
        except BaseException:
            return ""

    @property
    def longname(self) -> Any:
        try:
            return self.kw.longname
        except (SystemExit, KeyboardInterrupt):
            raise
        except BaseException:
            return ""

    if RF_VERSION < (7, 0):

        @property
        def is_error_handler(self) -> bool:
            return isinstance(self.kw, UserErrorHandler)

    else:

        @property
        def is_error_handler(self) -> bool:
            return isinstance(self.kw, InvalidKeyword)

    @property
    def error_handler_message(self) -> Optional[str]:
        if self.is_error_handler:
            return str(self.kw.error)

        return None

    @property
    def error(self) -> Any:
        return self.kw.error

    @property
    def args(self) -> Any:
        try:
            return self.kw.args
        except (SystemExit, KeyboardInterrupt):
            raise
        except BaseException:
            return None


class DocstringInfo(NamedTuple):
    """What a keyword documentation consists of.

    The Google-style sections (`Args:`, `Returns:`, `Raises:`) only exist with
    Robot Framework 7.5 or newer, older versions leave them in the text.
    """

    doc: str
    tags: List[str]
    argument_docs: Optional[Dict[str, str]] = None
    return_doc: str = ""
    raises: Optional[List[Tuple[str, str]]] = None


if RF_VERSION >= (7, 5):

    def get_docstring_info(kw_doc: Any, kw: Any, is_resource: bool) -> DocstringInfo:
        """Return documentation text, tags and documentation sections of a keyword.

        Robot Framework 7.5 no longer splits the `Tags:` section off and no
        longer unescapes resource keyword documentation in `KeywordDocBuilder`;
        `update_docs()` does it, but it mutates the keyword, which may belong to
        a running session. So the documentation is parsed here instead.
        """
        text = kw.doc or ""
        if is_resource:
            text = unescape(text)

        # a `Tags:` line without a preceding empty row is reported as a warning
        with LOGGER.cache_only:
            info = parse_docstring(text, kw_doc.name)

        tags = RobotTags(kw_doc.tags)
        tags.add(info.tags, remove_negated=is_resource)

        return DocstringInfo(
            doc=kw_doc.doc if kw.error else info.doc,
            tags=list(tags),
            argument_docs=dict(info.args) or None,
            return_doc=info.returns,
            raises=list(info.raises.items()) or None,
        )

else:

    def get_docstring_info(kw_doc: Any, kw: Any, is_resource: bool) -> DocstringInfo:
        return DocstringInfo(doc=kw_doc.doc, tags=list(kw_doc.tags))


def _get_arguments(kw_doc: Any, info: Optional[DocstringInfo]) -> List[ArgumentInfo]:
    arguments = [ArgumentInfo.from_robot(a) for a in kw_doc.args]
    if info is not None and info.argument_docs:
        for argument in arguments:
            argument.doc = info.argument_docs.get(argument.name, "")
    return arguments


def _get_extra_argument_docs(kw_doc: Any, info: Optional[DocstringInfo]) -> Optional[List[Tuple[str, str]]]:
    # Libdoc fails a keyword that documents an argument it does not have, the documentation is kept here
    if info is None or not info.argument_docs:
        return None
    names = {a.name for a in kw_doc.args}
    return [(name, doc) for name, doc in info.argument_docs.items() if name not in names] or None


class MessageAndTraceback(NamedTuple):
    message: str
    traceback: List[SourceAndLineInfo]


__RE_MESSAGE = re.compile(r"^Traceback.*$", re.MULTILINE)
__RE_TRACEBACK = re.compile(r'^ +File +"(.*)", +line +(\d+).*$', re.MULTILINE)


def get_message_and_traceback_from_exception_text(
    text: str,
) -> MessageAndTraceback:
    splitted = __RE_MESSAGE.split(text, 1)

    return MessageAndTraceback(
        message=splitted[0].strip(),
        traceback=(
            [SourceAndLineInfo(t.group(1), int(t.group(2))) for t in __RE_TRACEBACK.finditer(splitted[1])]
            if len(splitted) > 1
            else []
        ),
    )


def error_from_exception(
    ex: BaseException,
    default_source: Optional[str],
    default_line_no: Optional[int],
) -> Error:
    message_and_traceback = get_message_and_traceback_from_exception_text(str(ex))
    if message_and_traceback.traceback:
        tr = message_and_traceback.traceback[-1]
        return Error(
            message=str(ex),
            type_name=type(ex).__qualname__,
            source=tr.source,
            line_no=tr.line_no,
            message_traceback=message_and_traceback.traceback,
        )

    exc_type, exc_value, tb_type = sys.exc_info()
    txt = "".join(traceback.format_exception(exc_type, exc_value, tb_type))
    message_and_traceback = get_message_and_traceback_from_exception_text(txt)

    return Error(
        message=str(ex),
        type_name=type(ex).__qualname__,
        source=default_source,
        line_no=default_line_no,
        traceback=message_and_traceback.traceback if message_and_traceback else None,
    )


@dataclass(slots=True)
class _Variable:
    name: str
    value: Iterable[str]
    source: Optional[str] = None
    lineno: Optional[int] = None
    error: Optional[str] = None
    separator: Optional[str] = None
    # Robot Framework keeps a bound `report_invalid_syntax` (before 7.0) or `report_error` with each delayed
    # value, which leads from the value back to its definition
    definition: Optional[DefinedValue] = None

    def report_invalid_syntax(self, message: str, level: str = "ERROR") -> None:
        pass

    def report_error(self, message: str, level: str = "ERROR") -> None:
        pass


# the class names are the codes of the diagnostics
class VariableNeedsPythonEvaluation(DataError):  # noqa: N818
    """Resolving needs inline Python or the extended variable syntax where the analysis doesn't evaluate them."""


class VariableValueUnknown(DataError):  # noqa: N818
    """Resolving needs a value the analysis doesn't know, like a list, a dictionary or an object from a variable
    file."""


@dataclass(frozen=True, slots=True)
class _Denial:
    expression: str
    # the definition whose value holds the expression, `None` when it is in the resolved name or argument
    definition: Optional[DefinedValue]

    @property
    def message(self) -> str:
        allow = f"'# robotcode: allow[{Capability.PYTHON_EVALUATION.value}]'"
        setting = "'[tool.robotcode-analyze.capabilities]'"
        if self.definition is None:
            return (
                f"Variable '{self.expression}' needs Python to be evaluated, which the analysis doesn't do here; "
                f"allow it with {allow} or in {setting}."
            )
        line = next(
            (
                line
                for item, line in zip(_items(self.definition.value), self.definition.value_lines)
                if self.expression in python_expressions(item)
            ),
            self.definition.line_no,
        )
        where = f" ({self.definition.source}:{line})" if self.definition.source else ""
        return (
            f"Variable '{self.definition.name}'{where} needs Python to be evaluated for '{self.expression}' in its "
            f"value, which the analysis doesn't do there; allow it with {allow} on that line or in {setting}."
        )


@dataclass(frozen=True, slots=True)
class _UnknownValueUse:
    name: str

    @property
    def message(self) -> str:
        return (
            f"Variable '{self.name}' has a value the analysis doesn't know, like a list, a dictionary or an object "
            "from a variable file."
        )


# what resolving reports instead of the "not found" Robot Framework makes of any failure of a stored value
_Reported = Union[_Denial, _UnknownValueUse]


def _error_of(reported: _Reported, prefix: str = "") -> DataError:
    error_type = VariableValueUnknown if isinstance(reported, _UnknownValueUse) else VariableNeedsPythonEvaluation
    return error_type(f"{prefix}{reported.message}")


def _items(value: Any) -> Tuple[str, ...]:
    return tuple(value) if isinstance(value, (tuple, list)) else (value,) if isinstance(value, str) else ()


@functools.lru_cache(maxsize=4096)
def python_expressions(text: str) -> FrozenSet[str]:
    """The variables in `text`, nested ones too, as the finders of Robot Framework get them."""
    result: Set[str] = set()
    while True:
        match = robot_search_variable(text, ignore_errors=True)
        if match.start < 0:
            return frozenset(result)
        result.add(match.name)
        result |= python_expressions(match.base or "")
        for item in match.items:
            result |= python_expressions(item)
        text = text[match.end :]


def python_evaluation_for(
    python_evaluation: PythonEvaluation, parts: Iterable[Tuple[str, Optional[bool]]]
) -> PythonEvaluation:
    """`python_evaluation` with the expressions of `parts`, texts whose line a comment decides for; a denial wins."""
    allowed: Set[str] = set(python_evaluation.allowed_names)
    denied: Set[str] = set(python_evaluation.denied_names)
    for text, decision in parts:
        if decision is not None and isinstance(text, str):
            (allowed if decision else denied).update(python_expressions(text))
    return replace(python_evaluation, allowed_names=frozenset(allowed - denied), denied_names=frozenset(denied))


class _PythonEvaluationState:
    """The permission while one `Variables` resolves, and the evaluations it denied and the unknown values it used."""

    __slots__ = ("base", "decided", "permission", "reported", "resolvable")

    def __init__(self, python_evaluation: PythonEvaluation) -> None:
        self.permission = python_evaluation
        # for the values of definitions without an `allow` or `deny` comment
        self.base = PythonEvaluation(python_evaluation.setting, python_evaluation.setting)
        # whether a comment decides for a value of any definition; without one, each value resolves under `base`
        self.decided = False
        # the delayed value being resolved, `None` for the resolved name or argument
        self.resolvable: Any = None
        self.reported: List[_Reported] = []

    def permission_of(self, resolvable: Any) -> PythonEvaluation:
        """The permission while `resolvable` resolves: the setting, and per line of the value the decision of a
        comment there."""
        definition = _definition_of(resolvable) if self.decided else None
        if definition is None or not definition.decided:
            return self.base
        return python_evaluation_for(self.base, zip(_items(definition.value), definition.python_evaluation))

    def permits(self, name: str) -> bool:
        if name in self.permission.denied_names:
            return False
        return name in self.permission.allowed_names or self.permission.allowed

    def deny(self, expression: str) -> VariableNeedsPythonEvaluation:
        denial = _Denial(expression, _definition_of(self.resolvable) if self.resolvable is not None else None)
        self.reported.append(denial)
        return VariableNeedsPythonEvaluation(denial.message)


class _FailedValue:
    """The value of a variable that needs Python where it isn't allowed or that the analysis doesn't know; using it
    reports that again. `definition` is the variable's own definition, `None` for a value the analysis doesn't
    know."""

    __slots__ = ("definition", "reported")

    def __init__(self, reported: _Reported, definition: Optional[DefinedValue]) -> None:
        self.reported = reported
        self.definition = definition

    def __repr__(self) -> str:
        return "<value unknown to the analysis>"


def _name_and_base(variable: Any) -> Tuple[str, str]:
    # Robot Framework 7.5 passes a `VariableMatch`, earlier versions the name
    if isinstance(variable, str):
        return variable, variable[2:-1]
    return str(variable.name), str(variable.base)


class _GuardedStore(VariableStore):
    """A store that resolves a delayed value under the permission of its definition, and that reports reading a value
    whose definition needs Python where it isn't allowed or that the analysis doesn't know, for the finders as for
    `$name` in inline Python."""

    _python_evaluation_state: _PythonEvaluationState

    def _resolve_delayed(self, name: Any, value: Any) -> Any:
        state = self._python_evaluation_state
        if isinstance(value, _FailedValue):
            state.reported.append(value.reported)
            raise _error_of(value.reported)
        if not isinstance(value, Resolvable):
            return value

        previous = (state.permission, state.resolvable)
        state.permission = state.permission_of(value)
        state.resolvable = value
        count = len(state.reported)
        try:
            return super()._resolve_delayed(name, value)
        except DataError:
            if len(state.reported) > count:
                # Robot Framework has removed the variable; it stays, and each use of it reports the same
                reported = state.reported[count]
                self.data[name] = _FailedValue(reported, _definition_of(value))
                raise _error_of(reported)
            raise
        finally:
            state.permission, state.resolvable = previous


class _FinderStandIn:
    def __init__(self, original: Any, state: _PythonEvaluationState) -> None:
        self.identifiers = original.identifiers
        self._original = original
        self._state = state


class _InlinePythonFinderStandIn(_FinderStandIn):
    def find(self, variable: Any) -> Any:
        name, base = _name_and_base(variable)
        if self._state.permits(name):
            return self._original.find(variable)
        if not base or base[0] != "{" or base[-1] != "}":
            return NOT_FOUND
        raise self._state.deny(name)


class _ExtendedFinderStandIn(_FinderStandIn):
    def find(self, variable: Any) -> Any:
        name, base = _name_and_base(variable)
        if self._state.permits(name):
            return self._original.find(variable)
        match = self._original._match_extended(base)
        if match is None:
            return NOT_FOUND
        try:
            self._original._find_variable(f"${{{match.group(1)}}}")
        except DataError:
            # the base is missing: fail as Robot Framework does, which happens before anything is evaluated
            return self._original.find(variable)
        raise self._state.deny(name)


_STAND_INS = (
    (InlinePythonFinder, _InlinePythonFinderStandIn),
    (ExtendedFinder, _ExtendedFinderStandIn),
)


def _install_stand_ins(finder: Any, state: _PythonEvaluationState) -> None:
    finders = []
    replaced = 0
    for f in finder._finders:
        for finder_type, stand_in in _STAND_INS:
            if isinstance(f, finder_type):
                f = stand_in(f, state)
                replaced += 1
                break
        finders.append(f)
    if replaced != len(_STAND_INS):
        raise RuntimeError("Unknown variable finders in Robot Framework, Python in variables can't be guarded.")
    finder._finders = tuple(finders)


def _definition_of(resolvable: Any) -> Optional[DefinedValue]:
    reporter = getattr(resolvable, "error_reporter", None) or getattr(resolvable, "_error_reporter", None)
    variable = getattr(reporter, "__self__", None)
    return variable.definition if isinstance(variable, _Variable) else None


__default_variables: Any = None


def _get_default_variables() -> Any:
    global __default_variables
    if __default_variables is None:
        __default_variables = Variables()
        for k, v in {
            "${TEMPDIR}": str(normalized_path(Path(tempfile.gettempdir()))),
            "${/}": os.sep,
            "${:}": os.pathsep,
            "${\\n}": os.linesep,
            "${EMPTY}": "",
            "${SPACE}": " ",
            "${True}": True,
            "${False}": False,
            "${None}": None,
            "${null}": None,
            "${TEST NAME}": "",
            "@{TEST TAGS}": [],
            "${TEST DOCUMENTATION}": "",
            "${TEST STATUS}": "",
            "${TEST MESSAGE}": "",
            "${PREV TEST NAME}": "",
            "${PREV TEST STATUS}": "",
            "${PREV TEST MESSAGE}": "",
            "${SUITE NAME}": "",
            "${SUITE SOURCE}": "",
            "${SUITE DOCUMENTATION}": "",
            "&{SUITE METADATA}": {},
            "${SUITE STATUS}": "",
            "${SUITE MESSAGE}": "",
            "${KEYWORD STATUS}": "",
            "${KEYWORD MESSAGE}": "",
            "${LOG LEVEL}": "",
            "${OUTPUT FILE}": "",
            "${LOG FILE}": "",
            "${REPORT FILE}": "",
            "${DEBUG FILE}": "",
            "${OUTPUT DIR}": "",
            "${OPTIONS}": "",
        }.items():
            __default_variables[k] = v
        # all built-in variables have values, so that none counts as a value the analysis doesn't know
        if RF_VERSION >= (7, 5):
            __default_variables["&{TEST METADATA}"] = {}

    return __default_variables


def _new_robot_variables(
    working_dir: str,
    command_line_variables: Optional[Dict[str, Optional[Any]]],
    python_evaluation: PythonEvaluation,
) -> Tuple[Any, _PythonEvaluationState]:
    """A store with the variables every resolution starts with, the default ones, `${EXECDIR}` and those of the
    command line, that evaluates Python in variables only where `python_evaluation` and the comments permit it."""
    result: Variables = _get_default_variables().copy()
    state = _PythonEvaluationState(python_evaluation)
    result.store.__class__ = _GuardedStore
    result.store._python_evaluation_state = state
    _install_stand_ins(result._replacer._finder, state)

    result["${EXECDIR}"] = str(Path(working_dir).absolute())
    if command_line_variables:
        for name, value in command_line_variables.items():
            result[name] = value.value if cached_isinstance(value, NativeValue) else value

    return result, state


def _add_robot_variables(
    robot_variables: Any, state: _PythonEvaluationState, variables: Iterable[Tuple[str, Any]]
) -> None:
    """Add `variables` in their order as Robot Framework adds those of a variable section or file: a defined value
    delayed, and none replaces a variable that is already there. A variable whose value the analysis doesn't know
    gets a placeholder."""
    definitions: List[_Variable] = []

    def add_definitions() -> None:
        if definitions:
            if RF_VERSION < (7, 0):
                robot_variables.set_from_variable_table(definitions, overwrite=False)
            else:
                robot_variables.set_from_variable_section(definitions, overwrite=False)
            definitions.clear()

    for name, value in variables:
        if value is None or cached_isinstance(value, NativeValue):
            add_definitions()
            robot_variables.store.add(
                name[2:-1],
                _FailedValue(_UnknownValueUse(name), None) if value is None else value.value,
                overwrite=False,
                decorated=False,
            )
        elif isinstance(value, DefinedValue):
            definitions.append(_Variable(name, value.value, definition=value))
            state.decided = state.decided or value.decided
        else:
            definitions.append(_Variable(name, value, definition=DefinedValue(name, value, None, -1, (), ())))
    add_definitions()


def _resolve_robot_variables(
    working_dir: str,
    base_dir: str,
    command_line_variables: Optional[Dict[str, Optional[Any]]],
    variables: Optional[Dict[str, Optional[Any]]],
    python_evaluation: PythonEvaluation,
) -> Tuple[Any, _PythonEvaluationState]:
    result, state = _new_robot_variables(working_dir, command_line_variables, python_evaluation)
    result["${CURDIR}"] = str(Path(base_dir).absolute())

    if variables is not None:
        _add_robot_variables(result, state, variables.items())
        result.resolve_delayed()
        # what the variables nobody has asked for yet would report is reported when one is used
        state.reported.clear()

    return result, state


def resolve_robot_variables(
    working_dir: str = ".",
    base_dir: str = ".",
    command_line_variables: Optional[Dict[str, Optional[Any]]] = None,
    variables: Optional[Dict[str, Optional[Any]]] = None,
    python_evaluation: PythonEvaluation = PythonEvaluation(),
) -> Any:
    return _resolve_robot_variables(working_dir, base_dir, command_line_variables, variables, python_evaluation)[0]


def _reported_error(state: _PythonEvaluationState, prefix: str = "") -> Optional[DataError]:
    """The error for the first evaluation denied or unknown value used since the variables were resolved, if there
    was one."""
    if not state.reported:
        return None
    return _error_of(state.reported[0], prefix)


def resolve_variable(
    name: str,
    working_dir: str = ".",
    base_dir: str = ".",
    command_line_variables: Optional[Dict[str, Optional[Any]]] = None,
    variables: Optional[Dict[str, Optional[Any]]] = None,
    python_evaluation: PythonEvaluation = PythonEvaluation(),
) -> Any:
    _update_env(working_dir)

    if contains_variable(name, "$@&%"):
        robot_variables, state = _resolve_robot_variables(
            working_dir, base_dir, command_line_variables, variables, python_evaluation
        )
        finder = VariableFinder(robot_variables if RF_VERSION >= (6, 1) else robot_variables.store)
        _install_stand_ins(finder, state)
        try:
            return finder.find(name.replace("\\", "\\\\"))
        except DataError:
            denied = _reported_error(state)
            if denied is not None:
                raise denied
            raise

    return name.replace("\\", "\\\\")


def replace_variables_scalar(
    scalar: str,
    working_dir: str = ".",
    base_dir: str = ".",
    command_line_variables: Optional[Dict[str, Optional[Any]]] = None,
    variables: Optional[Dict[str, Optional[Any]]] = None,
    ignore_errors: bool = False,
    python_evaluation: PythonEvaluation = PythonEvaluation(),
) -> Any:
    _update_env(working_dir)

    if contains_variable(scalar, "$@&%"):
        robot_variables, state = _resolve_robot_variables(
            working_dir, base_dir, command_line_variables, variables, python_evaluation
        )
        replacer = VariableReplacer(robot_variables if RF_VERSION >= (6, 1) else robot_variables.store)
        _install_stand_ins(replacer._finder, state)
        try:
            return replacer.replace_scalar(scalar.replace("\\", "\\\\"), ignore_errors=ignore_errors)
        except DataError:
            denied = _reported_error(state)
            if denied is not None:
                raise denied
            raise

    return scalar.replace("\\", "\\\\")


@contextmanager
def _std_capture() -> Iterator[io.StringIO]:
    old__stdout__ = sys.__stdout__
    old__stderr__ = sys.__stderr__
    old_stdout = sys.stdout
    old_stderr = sys.stderr

    capturer = sys.stdout = sys.__stdout__ = sys.stderr = sys.__stderr__ = io.StringIO()  # type: ignore

    try:
        yield capturer
    finally:
        sys.stderr = old_stderr
        sys.stdout = old_stdout
        sys.__stderr__ = old__stderr__  # type: ignore
        sys.__stdout__ = old__stdout__  # type: ignore


class IgnoreEasterEggLibraryWarning(Exception):  # noqa: N818
    pass


def _replace_import_name(
    name: str,
    setting: str,
    working_dir: str,
    base_dir: str,
    command_line_variables: Optional[Dict[str, Optional[Any]]],
    variables: Optional[Dict[str, Optional[Any]]],
    python_evaluation: PythonEvaluation,
) -> Tuple[str, Any, _PythonEvaluationState]:
    robot_variables, state = _resolve_robot_variables(
        working_dir, base_dir, command_line_variables, variables, python_evaluation
    )
    return _replace_name(robot_variables, state, name, setting), robot_variables, state


def _replace_name(robot_variables: Any, state: _PythonEvaluationState, name: str, setting: str) -> str:
    try:
        return cast(str, robot_variables.replace_string(name, ignore_errors=False))
    except DataError as error:
        prefix = f"Replacing variables from setting '{setting}' failed: "
        denied = _reported_error(state, prefix)
        if denied is not None:
            raise denied
        raise DataError(f"{prefix}{error}")


class ImportVariables:
    """The variables of the import resolution of a file, kept as Robot Framework keeps them while it imports.

    Each import adds the variables it brings, and none replaces a variable that is already there. A delayed value
    is resolved when a name or an argument uses it; a value that fails is gone for the later ones. The store is made
    when the first name or argument needs it, so a file whose imports have no variables doesn't make one.
    """

    __slots__ = ("_command_line_variables", "_pending", "_python_evaluation", "_store", "_working_dir")

    def __init__(
        self,
        working_dir: str,
        command_line_variables: Optional[Dict[str, Optional[Any]]],
        python_evaluation: PythonEvaluation,
    ) -> None:
        self._working_dir = working_dir
        self._command_line_variables = command_line_variables
        self._python_evaluation = python_evaluation
        self._store: Optional[Tuple[Any, _PythonEvaluationState]] = None
        # the variables added before the store was made, in the order they came
        self._pending: List[List[Tuple[str, Any]]] = []

    def add(self, variables: Iterable[Tuple[str, Any]]) -> None:
        """Add `variables`, names with their values as `VariableDefinition.resolvable_value` gives them."""
        if self._store is None:
            self._pending.append(list(variables))
        else:
            _add_robot_variables(*self._store, variables)

    def as_dict(self) -> Optional[Dict[str, Any]]:
        """The variables as a loading process gets them, `None` while the store isn't made: a resolved value as it is,
        a delayed one with its definition; a variable whose value failed is gone."""
        if self._store is None:
            return None

        result: Dict[str, Any] = {}
        for base, value in self._store[0].store.data.items():
            name = f"${{{base}}}"
            if isinstance(value, Resolvable):
                result[name] = _definition_of(value)
            elif isinstance(value, _FailedValue):
                result[name] = value.definition
            else:
                result[name] = NativeValue(value)
        return result

    def replace_import_name(self, name: str, setting: str, base_dir: str, python_evaluation: PythonEvaluation) -> str:
        """`name` of a `setting` import in `base_dir` with its variables replaced."""
        robot_variables, state = self._prepare(base_dir, python_evaluation)
        return _replace_name(robot_variables, state, name, setting)

    def replace_args(
        self, args: Tuple[Any, ...], base_dir: str, python_evaluation: PythonEvaluation
    ) -> Tuple[Any, ...]:
        """`args` of an import in `base_dir` with their variables replaced; one that can't be replaced stays as
        written."""
        robot_variables, _ = self._prepare(base_dir, python_evaluation)
        return tuple(
            (
                robot_variables.replace_string(arg, ignore_errors=True)
                if isinstance(arg, str) and contains_variable(arg, "$@&%")
                else arg
            )
            for arg in args
        )

    def check_args(
        self, args: Tuple[Any, ...], setting: str, base_dir: str, python_evaluation: PythonEvaluation
    ) -> None:
        """Raise the error of Robot Framework when the variables of `args` of a `setting` import can't be replaced,
        as it replaces them before it imports a variable file. Python the analysis doesn't evaluate and a value it
        doesn't know are reported by the loading process instead."""
        robot_variables, state = self._prepare(base_dir, python_evaluation)
        try:
            robot_variables.replace_list(list(args))
        except DataError as error:
            if not state.reported:
                raise DataError(f"Replacing variables from setting '{setting}' failed: {error}") from None

    def _prepare(self, base_dir: str, python_evaluation: PythonEvaluation) -> Tuple[Any, _PythonEvaluationState]:
        if self._store is None:
            self._store = _new_robot_variables(self._working_dir, self._command_line_variables, self._python_evaluation)
            for variables in self._pending:
                _add_robot_variables(*self._store, variables)
            self._pending = []

        robot_variables, state = self._store
        _update_env(self._working_dir)
        robot_variables["${CURDIR}"] = str(Path(base_dir).absolute())
        state.permission = python_evaluation
        state.reported.clear()
        return robot_variables, state


def _find_import_file(name: str, base_dir: str, file_type: str) -> str:
    try:
        return cast(str, robot_find_file(name, base_dir or ".", file_type))
    except DataError as e:
        raise ImportNotFoundError(str(e)) from e


def _mark_not_found(error: Error, exception: BaseException, import_name: str, code: str) -> Error:
    """Give `error` the code `code` when the import's file, or the module imported by name, was not found.

    `ImportNotFoundError` comes from the lookup of a variable file; a library's file is looked up before the
    load. Robot Framework's `Importer` raises its `DataError` while handling the original exception, so that
    exception is the first link of the `__context__` chain that isn't a `DataError`. A missing module of
    another name is a dependency of the imported file and keeps the error as it is. For `module.Name`, the
    `Importer` takes `Name` from the module with `getattr`, so a name the module doesn't contain is an
    `AttributeError` on that module.
    """
    cause: Optional[BaseException] = exception
    seen: Set[int] = set()
    while isinstance(cause, DataError) and id(cause) not in seen:
        seen.add(id(cause))
        cause = cause.__context__
    module_name, _, member_name = import_name.rpartition(".")
    if (
        isinstance(exception, ImportNotFoundError)
        or (
            isinstance(cause, ModuleNotFoundError)
            and cause.name is not None
            and (import_name == cause.name or import_name.startswith(cause.name + "."))
        )
        or (
            isinstance(cause, AttributeError)
            and isinstance(cause.obj, ModuleType)
            and cause.obj.__name__ == module_name
            and cause.name == member_name
        )
    ):
        error.type_name = code
        # the import's name is wrong, not the file of the module the error would otherwise point to
        error.source = None
        error.line_no = None
    return error


def _find_library_internal(
    name: str,
    working_dir: str = ".",
    base_dir: str = ".",
    command_line_variables: Optional[Dict[str, Optional[Any]]] = None,
    variables: Optional[Dict[str, Optional[Any]]] = None,
    python_evaluation: PythonEvaluation = PythonEvaluation(),
) -> Tuple[str, Any, Optional[_PythonEvaluationState]]:
    _update_env(working_dir)

    robot_variables = None
    state = None

    if contains_variable(name, "$@&%"):
        name, robot_variables, state = _replace_import_name(
            name, "Library", working_dir, base_dir, command_line_variables, variables, python_evaluation
        )

    if name in STDLIBS:
        result = ROBOT_LIBRARY_PACKAGE + "." + name
    else:
        result = name

    if is_library_by_path(result):
        result = _find_import_file(result, base_dir, "Library")

    return (result, robot_variables, state)


def find_library(
    name: str,
    working_dir: str = ".",
    base_dir: str = ".",
    command_line_variables: Optional[Dict[str, Optional[Any]]] = None,
    variables: Optional[Dict[str, Optional[Any]]] = None,
    python_evaluation: PythonEvaluation = PythonEvaluation(),
) -> str:
    return _find_library_internal(name, working_dir, base_dir, command_line_variables, variables, python_evaluation)[0]


def get_robot_library_html_doc_str(
    name: str,
    args: Optional[str],
    working_dir: str = ".",
    base_dir: str = ".",
    theme: Optional[str] = None,
) -> str:
    _update_env(working_dir)

    if Path(name).suffix.lower() in MARKDOWN_EXTENSIONS:
        # Robot Framework imports Markdown resource files since 7.5, but its Libdoc rejects them
        raise DataError("Libdoc does not support Markdown resource files.")

    if Path(name).suffix.lower() in ALLOWED_RESOURCE_FILE_EXTENSIONS:
        name = find_file(name, working_dir, base_dir)
    elif Path(name).suffix.lower() in ALLOWED_LIBRARY_FILE_EXTENSIONS:
        name = find_file(name, working_dir, base_dir, file_type="Library")

    robot_libdoc = LibraryDocumentation(name + ("::" + args if args else ""))
    robot_libdoc.convert_docs_to_html()
    with io.StringIO() as output:
        if RF_VERSION > (6, 0):
            writer = LibdocHtmlWriter(theme=theme)
        else:
            writer = LibdocHtmlWriter()
        writer.write(robot_libdoc, output)

        return output.getvalue()


class _Logger(AbstractLogger):
    def __init__(self) -> None:
        super().__init__()
        self.messages: List[Tuple[str, str, bool]] = []

    def write(self, message: str, level: str, html: bool = False) -> None:
        self.messages.append((message, level, html))


def _import_test_library(name: str) -> Union[Any, Tuple[Any, str]]:
    with OutputCapturer(library_import=True):
        importer = Importer("library", LOGGER)
        return importer.import_class_or_module(name, return_source=True)


def _get_test_library(
    libcode: Any,
    source: str,
    name: str,
    args: Optional[Tuple[Any, ...]] = None,
    variables: Optional[Dict[str, Optional[Any]]] = None,
    create_handlers: bool = True,
    logger: Any = LOGGER,
) -> Any:
    if RF_VERSION < (7, 0):
        libclass = robot.running.testlibraries._get_lib_class(libcode)
        lib = libclass(libcode, name, args or [], source, logger, variables)
        if create_handlers:
            lib.create_handlers()
    else:
        lib = robot.running.testlibraries.TestLibrary.from_code(
            libcode,
            name,
            source=Path(source),
            args=args or [],
            variables=variables,
            create_keywords=create_handlers,
            logger=logger,
        )

    return lib


_T = TypeVar("_T")


def get_library_doc(
    name: str,
    args: Optional[Tuple[Any, ...]] = None,
    working_dir: str = ".",
    base_dir: str = ".",
    command_line_variables: Optional[Dict[str, Optional[Any]]] = None,
    variables: Optional[Dict[str, Optional[Any]]] = None,
    python_evaluation: PythonEvaluation = PythonEvaluation(),
    import_name: Optional[str] = None,
) -> LibraryDoc:
    """The documentation of a library; `import_name`, when given, is the module or file `name` was found as, which
    isn't looked up again."""
    with _std_capture() as std_capturer:
        robot_variables: Any = None
        state: Optional[_PythonEvaluationState] = None
        if import_name is None:
            import_name, robot_variables, state = _find_library_internal(
                name,
                working_dir=working_dir,
                base_dir=base_dir,
                command_line_variables=command_line_variables,
                variables=variables,
                python_evaluation=python_evaluation,
            )
        else:
            _update_env(working_dir)

        module_spec: Optional[ModuleSpec] = None
        if not is_library_by_path(import_name):
            module_spec = get_module_spec(import_name)

        # skip antigravity easter egg
        # see https://python-history.blogspot.com/2010/06/import-antigravity.html
        if import_name.lower() == "antigravity" or import_name.lower().endswith("antigravity.py"):
            raise IgnoreEasterEggLibraryWarning(f"Ignoring import for python easter egg '{import_name}'.")

        errors: List[Error] = []

        source = None
        try:
            libcode, source = _import_test_library(import_name)
        except (SystemExit, KeyboardInterrupt):
            raise
        except BaseException as e:
            return LibraryDoc(
                name=name,
                source=(
                    source or module_spec.origin
                    if module_spec is not None and module_spec.origin
                    else import_name
                    if is_library_by_path(import_name)
                    else None
                ),
                module_spec=module_spec,
                errors=[
                    _mark_not_found(
                        error_from_exception(
                            e,
                            (
                                source or module_spec.origin
                                if module_spec is not None and module_spec.origin
                                else import_name
                                if is_library_by_path(import_name)
                                else None
                            ),
                            (
                                1
                                if source is not None or (module_spec is not None and module_spec.origin is not None)
                                else None
                            ),
                        ),
                        e,
                        import_name,
                        DiagnosticError.LIBRARY_NOT_FOUND,
                    )
                ],
                python_path=sys.path,
            )

        if name in STDLIBS and import_name.startswith(ROBOT_LIBRARY_PACKAGE + "."):
            library_name = name
        else:
            if import_name.startswith(ROBOT_LIBRARY_PACKAGE + "."):
                library_name = import_name[len(ROBOT_LIBRARY_PACKAGE + ".") :]
            else:
                library_name = import_name

        library_name_path = Path(import_name)
        if library_name_path.exists():
            library_name = library_name_path.stem

        lib = None
        loaded_without_arguments = False
        try:
            if robot_variables is None or state is None:
                robot_variables, state = _resolve_robot_variables(
                    working_dir, base_dir, command_line_variables, variables, python_evaluation
                )
            lib = _get_test_library(
                libcode,
                source,
                library_name,
                args,
                create_handlers=False,
                variables=robot_variables,
            )
            if RF_VERSION < (7, 0):
                _ = lib.get_instance()
            else:
                _ = lib.instance
        except (SystemExit, KeyboardInterrupt):
            raise
        except BaseException as e:
            lib = None
            denied = _reported_error(state) if state is not None else None
            if denied is not None:
                # an argument needs Python, which the analysis doesn't evaluate there
                errors.append(Error(message=str(denied), type_name=type(denied).__qualname__))
            else:
                # no default source: only a traceback makes it an error inside the library's file, wrong
                # arguments or a `DataError` from `__init__` are errors of the import, by name and by path alike
                errors.append(error_from_exception(e, None, None))

            if args:
                try:
                    lib = _get_test_library(libcode, source, library_name, (), create_handlers=False)
                    if RF_VERSION < (7, 0):
                        _ = lib.get_instance()
                    else:
                        _ = lib.instance
                    loaded_without_arguments = True
                except (SystemExit, KeyboardInterrupt):
                    raise
                except BaseException:
                    lib = None

        libdoc = get_library_doc_from_library(
            lib,
            name=library_name,
            source=source,
            module_spec=module_spec,
            create_keywords=True,
            errors=errors,
        )
        libdoc.loaded_without_arguments = loaded_without_arguments

    libdoc.stdout = std_capturer.getvalue()

    return libdoc


if RF_VERSION >= (7, 0):

    def _get_scope_name(lib: Any) -> str:
        # the scope is an enum since RF 7.0, Libdoc shows its name
        return str(lib.scope.name)

else:

    def _get_scope_name(lib: Any) -> str:
        return str(lib.scope)


def get_library_doc_from_library(
    lib: Any,
    name: str,
    source: Optional[str] = None,
    module_spec: Optional[ModuleSpec] = None,
    *,
    create_keywords: bool = False,
    errors: Optional[List[Error]] = None,
) -> LibraryDoc:
    """Build a `LibraryDoc` from an already-instantiated Robot library.

    `lib` is a Robot `TestLibrary` (RF >= 7) / `_BaseTestLibrary`
    (RF < 7) — the same object `get_library_doc` creates internally and
    the kind the running namespace's keyword store holds. Passing a
    store instance lets callers render docs for a library that was
    already imported (possibly with import arguments) without reloading
    it from disk.

    When `create_keywords` is ``True`` the library's keywords are
    (re)built with a capturing logger so creation errors surface in
    `LibraryDoc.errors` — this is the fresh-import path used by
    `get_library_doc`. Pass ``False`` to reuse the keywords the library
    already has (the runtime-store case), which leaves `lib` untouched.

    `lib` may be ``None`` to mirror `get_library_doc`'s behaviour of
    still returning a `LibraryDoc` carrying the accumulated `errors`.
    """
    errors = errors if errors is not None else []

    real_source = str(lib.source) if lib is not None else source

    libdoc = LibraryDoc(
        name=name,
        source=real_source,
        line_no=lib.lineno if lib is not None else -1,
        version=str(lib.version) if lib is not None else "",
        scope=_get_scope_name(lib) if lib is not None else ROBOT_DEFAULT_SCOPE,
        doc_format=(str(lib.doc_format) or ROBOT_DOC_FORMAT) if lib is not None else ROBOT_DOC_FORMAT,
        module_spec=(
            module_spec
            if module_spec is not None
            and module_spec.origin != real_source
            and module_spec.submodule_search_locations is None
            else None
        ),
        python_path=sys.path,
        member_name=module_spec.member_name if module_spec is not None else None,
    )

    if lib is not None:
        try:

            def _get(handler: Callable[[], _T]) -> Optional[_T]:
                try:
                    return handler()
                except (SystemExit, KeyboardInterrupt):
                    raise
                except BaseException as e:
                    errors.append(
                        error_from_exception(
                            e,
                            source or module_spec.origin if module_spec is not None else None,
                            (
                                1
                                if source is not None or (module_spec is not None and module_spec.origin is not None)
                                else None
                            ),
                        )
                    )
                return None

            libdoc.doc = _get(lambda: str(lib.doc) if lib is not None else "") or ""

            if RF_VERSION < (7, 0):
                libdoc.has_listener = lib.has_listener

                if isinstance(lib, robot.running.testlibraries._ModuleLibrary):
                    libdoc.library_type = LibraryType.MODULE
                elif isinstance(lib, robot.running.testlibraries._ClassLibrary):
                    libdoc.library_type = LibraryType.CLASS
                elif isinstance(lib, robot.running.testlibraries._DynamicLibrary):
                    libdoc.library_type = LibraryType.DYNAMIC
                elif isinstance(lib, robot.running.testlibraries._HybridLibrary):
                    libdoc.library_type = LibraryType.HYBRID
            else:
                libdoc.has_listener = bool(lib.listeners)

                if isinstance(lib, robot.running.testlibraries.ModuleLibrary):
                    libdoc.library_type = LibraryType.MODULE
                elif isinstance(lib, robot.running.testlibraries.ClassLibrary):
                    libdoc.library_type = LibraryType.CLASS
                elif isinstance(lib, robot.running.testlibraries.DynamicLibrary):
                    libdoc.library_type = LibraryType.DYNAMIC
                elif isinstance(lib, robot.running.testlibraries.HybridLibrary):
                    libdoc.library_type = LibraryType.HYBRID

            kw_source: str = source if source is not None else str(lib.source)
            init_wrappers = [KeywordWrapper(lib.init, kw_source)]
            init_keywords = [
                (kw_doc, k, _get(lambda: get_docstring_info(kw_doc, k, False)))
                for kw_doc, k in [(KeywordDocBuilder().build_keyword(k), k) for k in init_wrappers]
            ]
            libdoc._set_inits(
                KeywordStore(
                    keywords=[
                        KeywordDoc(
                            name=libdoc.name,
                            arguments=_get(lambda: _get_arguments(kw[0], kw[2])) or [],
                            doc=(kw[2].doc if kw[2] is not None else None) or "",
                            tags=(kw[2].tags if kw[2] is not None else None) or [],
                            return_doc=(kw[2].return_doc if kw[2] is not None else None) or "",
                            raises=kw[2].raises if kw[2] is not None else None,
                            extra_argument_docs=_get(lambda: _get_extra_argument_docs(kw[0], kw[2])),
                            source=_get(lambda: kw[0].source) or "",
                            line_no=kw[0].lineno if kw[0].lineno is not None else -1,
                            col_offset=-1,
                            end_col_offset=-1,
                            end_line_no=-1,
                            type="library",
                            libname=libdoc.name,
                            libtype=libdoc.type,
                            longname=f"{libdoc.name}.{kw[0].name}",
                            doc_format=str(lib.doc_format) or ROBOT_DOC_FORMAT,
                            is_initializer=True,
                            arguments_spec=_get(
                                lambda: ArgumentSpec.from_robot_argument_spec(
                                    kw[1].arguments if RF_VERSION < (7, 0) else kw[1].args
                                )
                            ),
                        )
                        for kw in init_keywords
                    ]
                )
            )

            if create_keywords:
                logger = _Logger()

                if RF_VERSION < (7, 0):
                    lib.logger = logger
                    lib.create_handlers()
                else:
                    lib._logger = logger
                    lib.create_keywords()

                for m in logger.messages:
                    if m[1] == "ERROR":
                        errors.append(
                            Error(
                                message=m[0],
                                type_name=m[1],
                                source=libdoc.source,
                                line_no=libdoc.line_no,
                            )
                        )

            if RF_VERSION < (7, 0):
                keyword_wrappers = [KeywordWrapper(k, kw_source) for k in lib.handlers]
            else:
                keyword_wrappers = [KeywordWrapper(k, kw_source) for k in lib.keywords]

            def get_args_to_process(libdoc_name: str, kw_name: str) -> Any:
                result = RUN_KW_REGISTER.get_args_to_process(libdoc_name, kw_name)
                if result == -1:
                    return None

                return result

            keyword_docs = [
                (kw_doc, k, _get(lambda: get_docstring_info(kw_doc, k, False)))
                for kw_doc, k in [(KeywordDocBuilder().build_keyword(k), k) for k in keyword_wrappers]
            ]
            libdoc._set_keywords(
                KeywordStore(
                    source=libdoc.name,
                    source_type=libdoc.type,
                    keywords=[
                        KeywordDoc(
                            name=kw[0].name,
                            arguments=_get(lambda: _get_arguments(kw[0], kw[2])) or [],
                            doc=(kw[2].doc if kw[2] is not None else None) or "",
                            tags=(kw[2].tags if kw[2] is not None else None) or [],
                            return_doc=(kw[2].return_doc if kw[2] is not None else None) or "",
                            raises=kw[2].raises if kw[2] is not None else None,
                            extra_argument_docs=_get(lambda: _get_extra_argument_docs(kw[0], kw[2])),
                            source=_get(lambda: kw[0].source) or "",
                            line_no=kw[0].lineno if kw[0].lineno is not None else -1,
                            col_offset=-1,
                            end_col_offset=-1,
                            end_line_no=-1,
                            libname=libdoc.name,
                            libtype=libdoc.type,
                            longname=f"{libdoc.name}.{kw[0].name}",
                            doc_format=str(lib.doc_format) or ROBOT_DOC_FORMAT,
                            is_error_handler=kw[1].is_error_handler,
                            error_handler_message=kw[1].error_handler_message,
                            is_registered_run_keyword=RUN_KW_REGISTER.is_run_keyword(libdoc.name, kw[0].name),
                            args_to_process=get_args_to_process(libdoc.name, kw[0].name),
                            deprecated=kw[0].deprecated,
                            arguments_spec=_get(
                                lambda: (
                                    ArgumentSpec.from_robot_argument_spec(
                                        kw[1].arguments if RF_VERSION < (7, 0) else kw[1].args
                                    )
                                    if not kw[1].is_error_handler
                                    else None
                                )
                            ),
                            return_type=_get(
                                lambda: (
                                    # unset is `None` up to RF 7.4 and a falsy `TypeInfo` since RF 7.5
                                    (str(kw[1].args.return_type) if kw[1].args.return_type else None)
                                    if RF_VERSION >= (7, 0)
                                    else None
                                )
                            ),
                        )
                        for kw in keyword_docs
                    ],
                )
            )

            if RF_VERSION >= (6, 1):

                def _yield_type_info(info: TypeInfo) -> Iterable[TypeInfo]:
                    if not info.is_union:
                        yield info
                    # the nested types of a recursive type alias (RF >= 7.5) are not `TypeInfo`s
                    if RF_VERSION >= (7, 5) and info.is_recursive:
                        return
                    if info.nested and info.type is not Literal:
                        for nested in info.nested:
                            yield from _yield_type_info(nested)

                def _yield_names_and_type_infos(args: Any) -> Iterable[Tuple[str, TypeInfo]]:
                    for arg in args:
                        for type_info in _yield_type_info(arg.type):
                            yield arg.name, type_info
                    # as Libdoc: the types of the return value are documented under the name `return`
                    if RF_VERSION >= (7, 0) and args.return_type:
                        for type_info in _yield_type_info(args.return_type):
                            yield "return", type_info

                def _get_type_docs(keywords: List[Any], custom_converters: List[Any]) -> Set[RobotTypeDoc]:
                    type_docs: Dict[RobotTypeDoc, Set[str]] = {}
                    for kw in keywords:
                        for arg in kw.args:
                            kw.type_docs[arg.name] = {}
                        for name, type_info in _yield_names_and_type_infos(kw.args):
                            if type_info.type is None:
                                continue
                            if RF_VERSION < (7, 0):
                                type_doc = RobotTypeDoc.for_type(type_info.type, custom_converters)
                            elif RF_VERSION < (7, 5):
                                type_doc = RobotTypeDoc.for_type(type_info, custom_converters)
                            else:
                                type_doc = RobotTypeDoc.for_type(type_info, custom_converters, libdoc.doc_format)
                            if type_doc:
                                kw.type_docs.setdefault(name, {})[type_info.name] = type_doc.name
                                type_docs.setdefault(type_doc, set()).add(kw.name)
                    for type_doc, usages in type_docs.items():
                        type_doc.usages = sorted(usages, key=str.lower)
                    return set(type_docs)

                libdoc.types = [
                    TypeDoc(
                        td.type,
                        td.name,
                        td.doc,
                        td.accepts,
                        td.usages,
                        [EnumMember(m.name, m.value) for m in td.members] if td.members else None,
                        [TypedDictItem(i.key, i.type, i.required) for i in td.items] if td.items else None,
                        # TODO nested types like Literals
                        libname=libdoc.name,
                        libtype=libdoc.type,
                        doc_format=libdoc.doc_format,
                    )
                    for td in _get_type_docs(
                        [kw[0] for kw in keyword_docs + init_keywords],
                        lib.converters,
                    )
                ]

                for robot_kw_docs, store in ((keyword_docs, libdoc.keywords), (init_keywords, libdoc.inits)):
                    for (robot_kw_doc, _, _), kw_doc in zip(robot_kw_docs, store.keywords):
                        for argument in kw_doc.arguments:
                            argument.type_docs = dict(robot_kw_doc.type_docs.get(argument.name) or {}) or None
                        kw_doc.return_type_docs = dict(robot_kw_doc.type_docs.get("return") or {}) or None

        except (SystemExit, KeyboardInterrupt):
            raise
        except BaseException as e:
            errors.append(
                error_from_exception(
                    e,
                    source or module_spec.origin if module_spec is not None else None,
                    (1 if source is not None or (module_spec is not None and module_spec.origin is not None) else None),
                )
            )

    if errors:
        libdoc.errors = errors

    return libdoc


def _find_variables_internal(
    name: str,
    working_dir: str = ".",
    base_dir: str = ".",
    command_line_variables: Optional[Dict[str, Optional[Any]]] = None,
    variables: Optional[Dict[str, Optional[Any]]] = None,
    python_evaluation: PythonEvaluation = PythonEvaluation(),
) -> str:
    _update_env(working_dir)

    if contains_variable(name, "$@&%"):
        name = _replace_import_name(
            name, "Variables", working_dir, base_dir, command_line_variables, variables, python_evaluation
        )[0]

    result = name

    if is_variables_by_path(result):
        result = _find_import_file(result, base_dir, "Variables")

    return result


def _resolve_args(
    args: Tuple[Any, ...],
    working_dir: str,
    base_dir: str,
    command_line_variables: Optional[Dict[str, Optional[Any]]],
    variables: Optional[Dict[str, Optional[Any]]],
    python_evaluation: PythonEvaluation,
) -> Tuple[Tuple[Any, ...], Optional[DataError]]:
    """The arguments with their variables replaced, an argument that can't be replaced as written, and the
    error for an argument that needs Python where it isn't evaluated."""
    robot_variables: Any = None
    state: Optional[_PythonEvaluationState] = None

    result = []
    for arg in args:
        if isinstance(arg, str):
            if contains_variable(arg, "$@&%"):
                if robot_variables is None:
                    robot_variables, state = _resolve_robot_variables(
                        working_dir, base_dir, command_line_variables, variables, python_evaluation
                    )
                result.append(robot_variables.replace_string(arg, ignore_errors=True))
            else:
                result.append(arg)
        else:
            result.append(arg)

    return tuple(result), (_reported_error(state) if state is not None else None)


def resolve_args(
    args: Tuple[Any, ...],
    working_dir: str = ".",
    base_dir: str = ".",
    command_line_variables: Optional[Dict[str, Optional[Any]]] = None,
    variables: Optional[Dict[str, Optional[Any]]] = None,
    python_evaluation: PythonEvaluation = PythonEvaluation(),
) -> Tuple[Any, ...]:
    return _resolve_args(args, working_dir, base_dir, command_line_variables, variables, python_evaluation)[0]


def find_variables(
    name: str,
    working_dir: str = ".",
    base_dir: str = ".",
    command_line_variables: Optional[Dict[str, Optional[Any]]] = None,
    variables: Optional[Dict[str, Optional[Any]]] = None,
    python_evaluation: PythonEvaluation = PythonEvaluation(),
) -> str:
    return _find_variables_internal(name, working_dir, base_dir, command_line_variables, variables, python_evaluation)


def get_variables_doc(
    name: str,
    args: Optional[Tuple[Any, ...]] = None,
    working_dir: str = ".",
    base_dir: str = ".",
    command_line_variables: Optional[Dict[str, Optional[Any]]] = None,
    variables: Optional[Dict[str, Optional[Any]]] = None,
    python_evaluation: PythonEvaluation = PythonEvaluation(),
    import_name: Optional[str] = None,
) -> VariablesDoc:
    """The documentation of a variable file; `args` are the import's arguments as written. `import_name`, when given,
    is the module or file `name` was found as, which isn't looked up again."""
    found = import_name
    import_name = name
    stem = Path(name).stem
    module_spec: Optional[ModuleSpec] = None
    source: Optional[str] = None
    try:
        python_import = False

        with _std_capture() as std_capturer:
            if found is None:
                import_name = find_variables(
                    name, working_dir, base_dir, command_line_variables, variables, python_evaluation
                )
            else:
                _update_env(working_dir)
                import_name = found
            args, args_reported = (
                _resolve_args(args, working_dir, base_dir, command_line_variables, variables, python_evaluation)
                if args
                else (args, None)
            )
            get_variables = None

            if import_name.lower().endswith((".yaml", ".yml")):
                source = import_name
                importer = YamlImporter()
                stem = Path(import_name).stem
            elif RF_VERSION >= (6, 1) and import_name.lower().endswith(".json"):
                source = import_name
                importer = JsonImporter()
                stem = Path(import_name).stem
            else:
                python_import = True

                if not is_variables_by_path(import_name):
                    stem = import_name
                    module_spec = get_module_spec(import_name)
                else:
                    stem = Path(import_name).stem

                # skip antigravity easter egg
                # see https://python-history.blogspot.com/2010/06/import-antigravity.html
                if import_name.lower() == "antigravity" or import_name.lower().endswith("antigravity.py"):
                    raise IgnoreEasterEggLibraryWarning(f"Ignoring import for python easter egg '{import_name}'.")

                class MyPythonImporter(PythonImporter):
                    def __init__(self, var_file: Any) -> None:
                        self.var_file = var_file

                    def import_variables(self, path: str, args: Optional[Tuple[Any, ...]] = None) -> Any:
                        return self._get_variables(self.var_file, args)

                    def is_dynamic(self) -> bool:
                        return hasattr(self.var_file, "get_variables") or hasattr(self.var_file, "getVariables")

                module_importer = Importer("variable file", LOGGER)

                libcode, source = module_importer.import_class_or_module(
                    import_name,
                    instantiate_with_args=(),
                    return_source=True,
                )

                importer = MyPythonImporter(libcode)

                if importer.is_dynamic():
                    get_variables = getattr(libcode, "get_variables", None) or getattr(libcode, "getVariables", None)

            libdoc = VariablesDoc(
                name=stem,
                source=source or module_spec.origin if module_spec is not None else import_name,
                module_spec=module_spec,
                stdout=std_capturer.getvalue(),
                python_path=sys.path,
            )

            if python_import:
                if get_variables is not None:
                    if RF_VERSION >= (7, 0):
                        # TODO: variables initializer for RF7
                        # from robot.running.librarykeyword import StaticKeywordCreator, LibraryInitCreator

                        # class MyStaticKeywordCreator(StaticKeywordCreator):
                        #     def __init__(self, name: str, library: TestLibrary):
                        #         super().__init__(name, library)
                        pass
                    else:

                        class VarHandler(_PythonHandler):
                            def _get_name(self, handler_name: Any, handler_method: Any) -> Any:
                                return get_variables.__name__ if get_variables is not None else ""

                            def _get_initial_handler(self, library: Any, name: Any, method: Any) -> Any:
                                return None

                        vars_initializer = VarHandler(libdoc, get_variables.__name__, get_variables)

                        libdoc._set_inits(
                            KeywordStore(
                                keywords=[
                                    KeywordDoc(
                                        name=libdoc.name,
                                        arguments=[ArgumentInfo.from_robot(a) for a in kw[0].args],
                                        doc=kw[0].doc,
                                        source=kw[0].source,
                                        line_no=kw[0].lineno if kw[0].lineno is not None else -1,
                                        col_offset=-1,
                                        end_col_offset=-1,
                                        end_line_no=-1,
                                        type="variables",
                                        libname=libdoc.name,
                                        libtype=libdoc.type,
                                        longname=f"{libdoc.name}.{kw[0].name}",
                                        is_initializer=True,
                                        arguments_spec=ArgumentSpec.from_robot_argument_spec(kw[1].arguments),
                                    )
                                    for kw in [
                                        (KeywordDocBuilder().build_keyword(k), k)
                                        for k in [
                                            KeywordWrapper(
                                                vars_initializer,
                                                libdoc.source or "",
                                            )
                                        ]
                                    ]
                                ]
                            )
                        )
                else:
                    if RF_VERSION >= (7, 0):
                        # TODO: variables initializer for RF7

                        pass
                    else:
                        get_variables = getattr(libcode, "__init__", None) or getattr(libcode, "__init__", None)

                        class InitVarHandler(_PythonInitHandler):
                            def _get_name(self, handler_name: Any, handler_method: Any) -> Any:
                                return get_variables.__name__ if get_variables is not None else ""

                            def _get_initial_handler(self, library: Any, name: Any, method: Any) -> Any:
                                return None

                        if get_variables is not None:
                            vars_initializer = InitVarHandler(
                                libdoc,
                                get_variables.__name__,
                                get_variables,
                                None,
                            )

                            libdoc._set_inits(
                                KeywordStore(
                                    keywords=[
                                        KeywordDoc(
                                            name=libdoc.name,
                                            arguments=[],
                                            doc=kw[0].doc,
                                            source=kw[0].source,
                                            line_no=kw[0].lineno if kw[0].lineno is not None else -1,
                                            col_offset=-1,
                                            end_col_offset=-1,
                                            end_line_no=-1,
                                            type="variables",
                                            libname=libdoc.name,
                                            libtype=libdoc.type,
                                            longname=f"{libdoc.name}.{kw[0].name}",
                                            is_initializer=True,
                                        )
                                        for kw in [
                                            (
                                                KeywordDocBuilder().build_keyword(k),
                                                k,
                                            )
                                            for k in [
                                                KeywordWrapper(
                                                    vars_initializer,
                                                    libdoc.source or "",
                                                )
                                            ]
                                        ]
                                    ]
                                )
                            )
            try:
                # TODO: add type information of the value including dict key names and member names
                libdoc.variables = [
                    ImportedVariableDefinition(
                        line_no=1,
                        col_offset=0,
                        end_line_no=1,
                        end_col_offset=0,
                        source=source or (module_spec.origin if module_spec is not None else None) or "",
                        name=name if RF_VERSION < (7, 0) else f"${{{name}}}",
                        name_token=None,
                        value=(
                            NativeValue(value) if value is None or isinstance(value, (int, float, bool, str)) else None
                        ),
                        has_value=value is None or isinstance(value, (int, float, bool, str)),
                        value_is_native=value is None or isinstance(value, (int, float, bool, str)),
                    )
                    for name, value in importer.import_variables(import_name, args)
                ]
            except (SystemExit, KeyboardInterrupt):
                raise
            except BaseException as e:
                libdoc.errors = [
                    error_from_exception(
                        e,
                        (
                            source or module_spec.origin
                            if module_spec is not None and module_spec.origin
                            else import_name
                            if is_variables_by_path(import_name)
                            else None
                        ),
                        (
                            1
                            if source is not None or (module_spec is not None and module_spec.origin is not None)
                            else None
                        ),
                    )
                ]

            if args_reported is not None:
                # an argument needs Python, which the analysis doesn't evaluate there; it was passed as written
                libdoc.errors = [
                    Error(message=str(args_reported), type_name=type(args_reported).__qualname__),
                    *(libdoc.errors or []),
                ]

            return libdoc
    except (SystemExit, KeyboardInterrupt, IgnoreEasterEggLibraryWarning):
        raise
    except BaseException as e:
        return VariablesDoc(
            name=stem,
            source=source or module_spec.origin if module_spec is not None else import_name,
            module_spec=module_spec,
            errors=[
                _mark_not_found(
                    error_from_exception(
                        e,
                        (
                            source or module_spec.origin
                            if module_spec is not None and module_spec.origin
                            else import_name
                            if is_variables_by_path(import_name)
                            else None
                        ),
                        1
                        if source is not None or (module_spec is not None and module_spec.origin is not None)
                        else None,
                    ),
                    e,
                    import_name,
                    DiagnosticError.VARIABLES_NOT_FOUND,
                )
            ],
            python_path=sys.path,
        )


def find_file(
    name: str,
    working_dir: str = ".",
    base_dir: str = ".",
    command_line_variables: Optional[Dict[str, Optional[Any]]] = None,
    variables: Optional[Dict[str, Optional[Any]]] = None,
    file_type: str = "Resource",
    python_evaluation: PythonEvaluation = PythonEvaluation(),
) -> str:
    _update_env(working_dir)

    if contains_variable(name, "$@&%"):
        name = _replace_import_name(
            name, file_type, working_dir, base_dir, command_line_variables, variables, python_evaluation
        )[0]

    return _find_import_file(name, base_dir, file_type)


class CompleteResultKind(Enum):
    MODULE_INTERNAL = "Module (Internal)"
    MODULE = "Module"
    FILE = "File"
    RESOURCE = "Resource"
    VARIABLES = "Variables"
    VARIABLES_MODULE = "Variables Module"
    FOLDER = "Directory"
    KEYWORD = "Keyword"
    DOC_CACHE = "DOC_CACHE"


class CompleteResult(NamedTuple):
    label: str
    kind: CompleteResultKind


def is_file_like(name: Optional[str]) -> bool:
    if name is None:
        return False

    base, filename = os.path.split(name)
    return name.startswith(".") or (bool(base) and filename != name)


def iter_module_names(name: Optional[str] = None) -> Iterator[str]:
    if name is not None:
        spec = importlib.util.find_spec(name)
        if spec is None:
            return
    else:
        spec = None

    if spec is None:
        for e in pkgutil.iter_modules():
            if not e.name.startswith(("_", ".")):
                yield e.name
        return

    if spec.submodule_search_locations is None:
        return

    for e in pkgutil.iter_modules(spec.submodule_search_locations):
        if not e.name.startswith(("_", ".")):
            yield e.name


NOT_WANTED_DIR_EXTENSIONS = [".dist-info"]


def iter_modules_from_python_path(
    path: Optional[str] = None,
) -> Iterator[CompleteResult]:
    path = path.replace(".", os.sep) if path is not None and not path.startswith((".", "/", os.sep)) else path

    if path is None:
        paths = sys.path
    else:
        paths = [str(Path(s, path)) for s in sys.path]

    for e in [Path(p) for p in set(paths)]:
        if e.is_dir():
            for f in e.iterdir():
                if not f.name.startswith(("_", ".")) and (
                    (f.is_file() and f.suffix in ALLOWED_LIBRARY_FILE_EXTENSIONS)
                    or (f.is_dir() and f.suffix not in NOT_WANTED_DIR_EXTENSIONS)
                ):
                    if f.is_dir():
                        yield CompleteResult(f.name, CompleteResultKind.MODULE)

                    if f.is_file():
                        yield CompleteResult(f.stem, CompleteResultKind.MODULE)


def complete_library_import(
    name: Optional[str],
    working_dir: str = ".",
    base_dir: str = ".",
    command_line_variables: Optional[Dict[str, Optional[Any]]] = None,
    variables: Optional[Dict[str, Optional[Any]]] = None,
    python_evaluation: PythonEvaluation = PythonEvaluation(),
) -> List[CompleteResult]:
    _update_env(working_dir)

    result: List[CompleteResult] = []

    if name is None:
        result += [
            CompleteResult(e, CompleteResultKind.MODULE_INTERNAL)
            for e in iter_module_names(ROBOT_LIBRARY_PACKAGE)
            if e not in DEFAULT_LIBRARIES
        ]

    if name is not None and contains_variable(name, "$@&%"):
        robot_variables = resolve_robot_variables(
            working_dir, base_dir, command_line_variables, variables, python_evaluation
        )

        name = robot_variables.replace_string(name, ignore_errors=True)

    file_like = is_file_like(name)

    if name is None or not file_like:
        result += list(iter_modules_from_python_path(name))

    if name is None or file_like:
        name_path = Path(name if name else base_dir)
        if name and name_path.is_absolute():
            paths = [name_path]
        else:
            paths = [
                Path(base_dir, name) if name else Path(base_dir),
                *((Path(s) for s in sys.path) if not name else []),
                *((Path(s, name) for s in sys.path) if name and not name.startswith(".") else []),
            ]

        for p in paths:
            path = normalized_path(p)

            if path.exists() and path.is_dir():
                result += [
                    CompleteResult(
                        str(f.name),
                        CompleteResultKind.FILE if f.is_file() else CompleteResultKind.FOLDER,
                    )
                    for f in path.iterdir()
                    if not f.name.startswith(("_", "."))
                    and (
                        (f.is_file() and f.suffix in ALLOWED_LIBRARY_FILE_EXTENSIONS)
                        or (f.is_dir() and f.suffix not in NOT_WANTED_DIR_EXTENSIONS)
                    )
                ]

    return list(set(result))


def iter_resources_from_python_path(
    path: Optional[str] = None,
) -> Iterator[CompleteResult]:
    if path is None:
        paths = sys.path
    else:
        paths = [str(Path(s, path)) for s in sys.path]

    for e in [Path(p) for p in set(paths)]:
        if e.is_dir():
            for f in e.iterdir():
                if not f.name.startswith(("_", ".")) and (
                    (f.is_file() and f.suffix in ALLOWED_RESOURCE_FILE_EXTENSIONS)
                    or (f.is_dir() and f.suffix not in NOT_WANTED_DIR_EXTENSIONS)
                ):
                    yield CompleteResult(
                        f.name,
                        CompleteResultKind.RESOURCE if f.is_file() else CompleteResultKind.FOLDER,
                    )


def complete_resource_import(
    name: Optional[str],
    working_dir: str = ".",
    base_dir: str = ".",
    command_line_variables: Optional[Dict[str, Optional[Any]]] = None,
    variables: Optional[Dict[str, Optional[Any]]] = None,
    python_evaluation: PythonEvaluation = PythonEvaluation(),
) -> Optional[List[CompleteResult]]:
    _update_env(working_dir)

    result: List[CompleteResult] = []

    if name is not None and contains_variable(name, "$@&%"):
        robot_variables = resolve_robot_variables(
            working_dir, base_dir, command_line_variables, variables, python_evaluation
        )

        name = robot_variables.replace_string(name, ignore_errors=True)

    if name is None or (not name.startswith(".") and not name.startswith("/") and not name.startswith(os.sep)):
        result += list(iter_resources_from_python_path(name))

    if name is None or name.startswith((".", "/", os.sep)):
        name_path = Path(name if name else base_dir)
        if name_path.is_absolute():
            path = normalized_path(name_path)
        else:
            path = normalized_path(Path(base_dir, name if name else base_dir))

        if path.exists() and (path.is_dir()):
            result += [
                CompleteResult(
                    str(f.name),
                    CompleteResultKind.RESOURCE if f.is_file() else CompleteResultKind.FOLDER,
                )
                for f in path.iterdir()
                if not f.name.startswith(("_", "."))
                and (f.is_dir() or (f.is_file() and f.suffix in ALLOWED_RESOURCE_FILE_EXTENSIONS))
            ]

    return list(set(result))


def complete_variables_import(
    name: Optional[str],
    working_dir: str = ".",
    base_dir: str = ".",
    command_line_variables: Optional[Dict[str, Optional[Any]]] = None,
    variables: Optional[Dict[str, Optional[Any]]] = None,
    python_evaluation: PythonEvaluation = PythonEvaluation(),
) -> Optional[List[CompleteResult]]:
    _update_env(working_dir)

    result: List[CompleteResult] = []

    if name is not None and contains_variable(name, "$@&%"):
        robot_variables = resolve_robot_variables(
            working_dir, base_dir, command_line_variables, variables, python_evaluation
        )

        name = robot_variables.replace_string(name, ignore_errors=True)

    file_like = is_file_like(name)

    if name is None or not file_like:
        result += list(iter_modules_from_python_path(name))

    if name is None or file_like:
        name_path = Path(name if name else base_dir)
        if name and name_path.is_absolute():
            paths = [name_path]
        else:
            paths = [
                Path(base_dir, name) if name else Path(base_dir),
                *((Path(s) for s in sys.path) if not name else []),
                *((Path(s, name) for s in sys.path) if name and not name.startswith(".") else []),
            ]

        for p in paths:
            path = normalized_path(p)

            if path.exists() and path.is_dir():
                result += [
                    CompleteResult(
                        str(f.name),
                        CompleteResultKind.FILE if f.is_file() else CompleteResultKind.FOLDER,
                    )
                    for f in path.iterdir()
                    if not f.name.startswith(("_", "."))
                    and (
                        (f.is_file() and f.suffix in ALLOWED_VARIABLES_FILE_EXTENSIONS)
                        or (f.is_dir() and f.suffix not in NOT_WANTED_DIR_EXTENSIONS)
                    )
                ]

    return list(set(result))


if RF_VERSION < (7, 0):

    class _MyUserLibrary(UserLibrary):
        current_kw: Any = None

        def __init__(self, *args: Any, **kwargs: Any) -> None:
            self.errors: List[Error] = []
            super().__init__(*args, **kwargs)

        def _log_creating_failed(self, handler: UserErrorHandler, error: BaseException) -> None:
            err = Error(
                message=f"Creating keyword '{handler.name}' failed: {error!s}",
                type_name=type(error).__qualname__,
                source=self.current_kw.source if self.current_kw is not None else None,
                line_no=self.current_kw.lineno if self.current_kw is not None else None,
            )
            self.errors.append(err)

        def _create_handler(self, kw: Any) -> Any:
            self.current_kw = kw
            try:
                handler = super()._create_handler(kw)
                handler.errors = None
            except DataError as e:
                err = Error(
                    message=str(e),
                    type_name=type(e).__qualname__,
                    source=kw.source,
                    line_no=kw.lineno,
                )
                self.errors.append(err)

                handler = UserErrorHandler(e, kw.name, self.name)
                handler.source = kw.source
                handler.lineno = kw.lineno

                handler.errors = [err]

            return handler


def _get_keyword_name_token_from_line(keyword_name_nodes: Dict[int, KeywordName], line: int) -> Optional[Token]:
    keyword_name = keyword_name_nodes.get(line, None)
    if keyword_name is None:
        return None
    return cast(Token, keyword_name.get_token(RobotToken.KEYWORD_NAME))


def _get_argument_definitions_from_line(
    keywords_nodes: Dict[int, Keyword],
    source: Optional[str],
    line: int,
) -> List[ArgumentDefinition]:
    keyword_node = keywords_nodes.get(line, None)
    if keyword_node is None:
        return []

    arguments_node = next(
        (n for n in ast.walk(keyword_node) if isinstance(n, Arguments)),
        None,
    )
    if arguments_node is None:
        return []

    args: List[str] = []
    arguments = arguments_node.get_tokens(RobotToken.ARGUMENT)
    argument_definitions = []

    for argument_token in (cast(RobotToken, e) for e in arguments):
        try:
            argument = get_first_variable_token(argument_token)

            if argument is not None and argument.value != "@{}":
                if argument.value not in args:
                    args.append(argument.value)
                    arg_def = ArgumentDefinition(
                        name=argument.value,
                        name_token=strip_variable_token(argument),
                        line_no=argument.lineno,
                        col_offset=argument.col_offset,
                        end_line_no=argument.lineno,
                        end_col_offset=argument.end_col_offset,
                        source=source,
                    )
                    argument_definitions.append(arg_def)

        except VariableError:
            pass

    return argument_definitions


class _MyResourceBuilder(ResourceBuilder):
    def __init__(self, resource: Any, source: str, capability_rules: CapabilityRules) -> None:
        super().__init__(resource)
        self.source = source
        self.capability_rules = capability_rules
        self.keyword_name_nodes: Dict[int, KeywordName] = {}
        self.keywords_nodes: Dict[int, Keyword] = {}
        self.imports: List[Import] = []
        self.variables: List[VariableDefinition] = []

    def _python_evaluation(self, token: Optional[Token], node: Statement) -> Optional[bool]:
        """The decision of a comment about Python on the line of `token`, or else of the statement's first line."""
        lineno = token.lineno if token is not None else node.lineno
        return self.capability_rules.decision(Capability.PYTHON_EVALUATION, lineno - 1)

    def _args_python_evaluation(self, node: Statement) -> Tuple[Optional[bool], ...]:
        return tuple(self._python_evaluation(token, node) for token in node.get_tokens(Token.ARGUMENT))

    def visit_Section(self, node: Section) -> None:  # noqa: N802
        if isinstance(node, (SettingSection, KeywordSection, VariableSection)):
            self.generic_visit(node)

    def visit_Keyword(self, node: Keyword) -> None:  # noqa: N802
        self.keywords_nodes[node.lineno] = node
        super().visit_Keyword(node)
        if node.header is not None:
            self.keyword_name_nodes[node.lineno] = node.header

    def visit_LibraryImport(self, node: RobotLibraryImport) -> None:  # noqa: N802
        name = node.get_token(Token.NAME)
        separator = node.get_token(Token.WITH_NAME)
        alias_token = node.get_tokens(Token.NAME)[-1] if separator else None
        last_data_token = next(v for v in reversed(node.tokens) if v.type not in Token.NON_DATA_TOKENS)
        if node.name:
            self.imports.append(
                LibraryImport(
                    name=node.name,
                    name_token=name if name is not None else None,
                    python_evaluation=self._python_evaluation(name, node),
                    args=node.args,
                    args_python_evaluation=self._args_python_evaluation(node),
                    alias=node.alias,
                    alias_token=alias_token,
                    line_no=node.lineno,
                    col_offset=node.col_offset,
                    end_line_no=(
                        last_data_token.lineno
                        if last_data_token is not None
                        else node.end_lineno
                        if node.end_lineno is not None
                        else -1
                    ),
                    end_col_offset=(
                        last_data_token.end_col_offset
                        if last_data_token is not None
                        else node.end_col_offset
                        if node.end_col_offset is not None
                        else -1
                    ),
                    source=self.source,
                )
            )

    def visit_ResourceImport(self, node: RobotResourceImport) -> None:  # noqa: N802
        name = node.get_token(Token.NAME)
        last_data_token = next(v for v in reversed(node.tokens) if v.type not in Token.NON_DATA_TOKENS)
        if node.name:
            self.imports.append(
                ResourceImport(
                    name=node.name,
                    name_token=name if name is not None else None,
                    python_evaluation=self._python_evaluation(name, node),
                    line_no=node.lineno,
                    col_offset=node.col_offset,
                    end_line_no=(
                        last_data_token.lineno
                        if last_data_token is not None
                        else node.end_lineno
                        if node.end_lineno is not None
                        else -1
                    ),
                    end_col_offset=(
                        last_data_token.end_col_offset
                        if last_data_token is not None
                        else node.end_col_offset
                        if node.end_col_offset is not None
                        else -1
                    ),
                    source=self.source,
                )
            )

    def visit_VariablesImport(self, node: RobotVariablesImport) -> None:  # noqa: N802
        name = node.get_token(Token.NAME)
        last_data_token = next(v for v in reversed(node.tokens) if v.type not in Token.NON_DATA_TOKENS)
        if node.name:
            self.imports.append(
                VariablesImport(
                    name=node.name,
                    name_token=name if name is not None else None,
                    python_evaluation=self._python_evaluation(name, node),
                    args=node.args,
                    args_python_evaluation=self._args_python_evaluation(node),
                    line_no=node.lineno,
                    col_offset=node.col_offset,
                    end_line_no=(
                        last_data_token.lineno
                        if last_data_token is not None
                        else node.end_lineno
                        if node.end_lineno is not None
                        else -1
                    ),
                    end_col_offset=(
                        last_data_token.end_col_offset
                        if last_data_token is not None
                        else node.end_col_offset
                        if node.end_col_offset is not None
                        else -1
                    ),
                    source=self.source,
                )
            )

    def visit_Variable(self, node: Statement) -> None:  # noqa: N802
        name_token = node.get_token(Token.VARIABLE)
        if name_token is None:
            return

        if name_token.value is not None:
            matcher = search_variable(
                name_token.value[:-1].rstrip() if name_token.value.endswith("=") else name_token.value,
                ignore_errors=True,
                parse_type=True,
            )
            if not matcher.is_assign(allow_assign_mark=True) or matcher.name is None:
                return

            values = node.get_values(Token.ARGUMENT)
            has_value = bool(values)
            value = replace_curdir_in_variable_values(values, self.source)

            stripped_name_token = strip_variable_token(name_token, matcher=matcher, parse_type=True)
            value_tokens = node.get_tokens(Token.ARGUMENT)

            self.variables.append(
                VariableDefinition(
                    name=matcher.name,
                    name_token=stripped_name_token,
                    line_no=stripped_name_token.lineno,
                    col_offset=stripped_name_token.col_offset,
                    end_line_no=stripped_name_token.lineno,
                    end_col_offset=stripped_name_token.end_col_offset,
                    source=self.source,
                    has_value=has_value,
                    resolvable=True,
                    value=value,
                    value_type=matcher.type,
                    python_evaluation=tuple(self._python_evaluation(token, node) for token in value_tokens),
                    value_lines=tuple(token.lineno for token in value_tokens),
                )
            )


def _get_kw_errors(kw: Any) -> Any:
    r = kw.errors if hasattr(kw, "errors") else None
    if RF_VERSION >= (7, 0) and kw.error:
        if not r:
            r = []
        r.append(
            Error(
                message=str(kw.error),
                type_name="KeywordError",
                source=kw.source,
                line_no=kw.lineno,
            )
        )
    return r


def _build_resource_doc(
    lib: Any,
    source: str,
    *,
    keyword_name_nodes: Optional[Dict[int, KeywordName]] = None,
    keywords_nodes: Optional[Dict[int, Keyword]] = None,
    resource_imports: Optional[List[Import]] = None,
    resource_variables: Optional[List[VariableDefinition]] = None,
) -> ResourceDoc:
    """Build a `ResourceDoc` from a running `ResourceFile` (or RF < 7
    `UserLibrary` wrapper).

    The optional AST-derived maps add source-position metadata
    (keyword `name_token`, `argument_definitions`) and the import /
    variable definitions carrying token positions. When omitted, those
    are left empty — fine for rendering, but not for editor navigation.
    """
    keyword_name_nodes = keyword_name_nodes if keyword_name_nodes is not None else {}
    keywords_nodes = keywords_nodes if keywords_nodes is not None else {}

    libdoc = ResourceDoc(
        name=lib.name or "",
        doc=unescape(lib.doc) if lib.doc else lib.doc,
        source=source,
        line_no=1,
        resource_imports=resource_imports if resource_imports is not None else [],
        resource_variables=resource_variables if resource_variables is not None else [],
    )

    libdoc._set_keywords(
        KeywordStore(
            source=libdoc.name,
            source_type=libdoc.type,
            keywords=[
                KeywordDoc(
                    name=kw[0].name,
                    arguments=_get_arguments(kw[0], kw[2]),
                    doc=kw[2].doc,
                    tags=kw[2].tags,
                    return_doc=kw[2].return_doc,
                    raises=kw[2].raises,
                    extra_argument_docs=_get_extra_argument_docs(kw[0], kw[2]),
                    source=str(kw[0].source),
                    name_token=_get_keyword_name_token_from_line(keyword_name_nodes, kw[0].lineno),
                    line_no=kw[0].lineno if kw[0].lineno is not None else -1,
                    col_offset=-1,
                    end_col_offset=-1,
                    end_line_no=-1,
                    libname=libdoc.name,
                    libtype=libdoc.type,
                    longname=f"{libdoc.name}.{kw[0].name}",
                    errors=_get_kw_errors(kw[1]),
                    is_error_handler=isinstance(kw[1], UserErrorHandler),
                    error_handler_message=(
                        str(cast(UserErrorHandler, kw[1]).error) if isinstance(kw[1], UserErrorHandler) else None
                    ),
                    arguments_spec=ArgumentSpec.from_robot_argument_spec(
                        kw[1].arguments if RF_VERSION < (7, 0) else kw[1].args
                    ),
                    argument_definitions=_get_argument_definitions_from_line(keywords_nodes, source, kw[0].lineno),
                )
                for kw in [
                    (kw_doc, lw, get_docstring_info(kw_doc, lw, True))
                    for kw_doc, lw in [
                        (KeywordDocBuilder(resource=True).build_keyword(lw), lw)
                        for lw in (lib.handlers if RF_VERSION < (7, 0) else lib.keywords)
                    ]
                ]
            ],
        )
    )

    return libdoc


def get_model_doc(
    model: ast.AST,
    source: str,
) -> ResourceDoc:
    res = ResourceFile(source=source)

    rules = get_capability_rules(model)
    res_builder = _MyResourceBuilder(res, source, rules)
    with LOGGER.cache_only:
        res_builder.visit(model)

    if RF_VERSION < (7, 0):
        lib = _MyUserLibrary(res)
    else:
        lib = res

    doc = _build_resource_doc(
        lib,
        source,
        keyword_name_nodes=res_builder.keyword_name_nodes,
        keywords_nodes=res_builder.keywords_nodes,
        resource_imports=res_builder.imports,
        resource_variables=res_builder.variables,
    )
    doc.import_error = _resource_import_error(model, source)
    doc.capability_rules = rules
    return doc


# Robot Framework's builder refuses a resource file at an invalid section header from 6.1 on, and at a fatal
# error token (a test or task section) before
_RESOURCE_FATAL_TOKEN = RobotToken.INVALID_HEADER if RF_VERSION >= (6, 1) else RobotToken.FATAL_ERROR


def _resource_import_error(model: ast.AST, source: str) -> Optional[Error]:
    # the lexer puts these tokens into a section header or a statement directly in a section
    for section in getattr(model, "sections", ()):
        for statement in (section.header, *section.body):
            if not isinstance(statement, Statement):
                continue
            token = statement.get_token(_RESOURCE_FATAL_TOKEN)
            if token is not None:
                return Error(
                    message=f"Error in file '{source}' on line {token.lineno}: {token.error}",
                    type_name="DataError",
                    source=source,
                    line_no=token.lineno,
                )
    return None


def get_resource_doc_from_resource(resource: Any, source: Optional[str] = None) -> ResourceDoc:
    """Build a `ResourceDoc` from an already-loaded resource instance.

    `resource` is whatever the running namespace's keyword store holds
    for an imported resource — a `UserLibrary` on RF < 7, a running
    `ResourceFile` on RF >= 7. A raw running `ResourceFile` is accepted
    on RF < 7 too and wrapped on the fly. Using the loaded instance
    avoids re-reading and re-parsing the file from disk and renders
    exactly what the session has loaded.

    Unlike `get_model_doc`, no AST is available, so source-position
    metadata (keyword `name_token`, `argument_definitions`, and the
    token positions of resource imports / variables) is omitted. That
    info is only needed for editor navigation, not for `to_markdown`,
    so this suits doc display (e.g. the REPL `.doc` command) rather
    than the language server.
    """
    if source is None:
        source = str(resource.source) if getattr(resource, "source", None) else ""

    if RF_VERSION < (7, 0) and not isinstance(resource, UserLibrary):
        lib = _MyUserLibrary(resource)
    else:
        lib = resource

    return _build_resource_doc(lib, source)
