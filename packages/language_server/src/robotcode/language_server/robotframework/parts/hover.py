import ast
import asyncio
import reprlib
from typing import (
    TYPE_CHECKING,
    Any,
    Callable,
    List,
    Optional,
    Tuple,
    Type,
    cast,
)

from robot.model.metadata import Metadata as RobotMetadata
from robot.parsing.lexer.tokens import Token
from robot.parsing.model.blocks import TestCase, TestCaseSection
from robot.parsing.model.statements import Documentation, Metadata, Tags

from robotcode.core.concurrent import check_current_task_canceled
from robotcode.core.language import language_id
from robotcode.core.lsp.types import (
    Hover,
    MarkupContent,
    MarkupKind,
    Position,
    Range,
)
from robotcode.core.text_document import TextDocument
from robotcode.core.utils.logging import TRACE, LoggingDescriptor
from robotcode.robot.diagnostics.entities import (
    LibraryEntry,
    ResourceEntry,
    VariableDefinitionType,
    VariablesEntry,
)
from robotcode.robot.diagnostics.library_doc import KeywordDoc
from robotcode.robot.diagnostics.namespace import Namespace
from robotcode.robot.language_definitions import ROBOT_LANGUAGE_IDS
from robotcode.robot.utils.ast import (
    get_nodes_at_position,
    range_from_node,
    range_from_token,
)
from robotcode.robot.utils.markdown_docs import LinkResolver, escape_text, replace_anchor_links
from robotcode.robot.utils.markdownformatter import MarkDownFormatter
from robotcode.robot.utils.variables import contains_variable

from .code_action_documentation import DocumentationTarget, keyword_reference_targets, link_documentation
from .protocol_part import RobotLanguageServerProtocolPart

if TYPE_CHECKING:
    from ..protocol import RobotLanguageServerProtocol

_HoverMethod = Callable[[ast.AST, List[ast.AST], TextDocument, Position], Optional[Hover]]


class MyRepr(reprlib.Repr):
    def __init__(self) -> None:
        super().__init__()
        self.maxstring = 50
        self.indent = 4


_my_repr = MyRepr()


class RobotHoverProtocolPart(RobotLanguageServerProtocolPart):
    _logger = LoggingDescriptor()

    def __init__(self, parent: "RobotLanguageServerProtocol") -> None:
        super().__init__(parent)

        parent.hover.collect.add(self.collect)

    def _find_method(self, cls: Type[Any]) -> Optional[_HoverMethod]:
        if cls is ast.AST:
            return None
        method_name = "hover_" + cls.__name__
        if hasattr(self, method_name):
            method = getattr(self, method_name)
            if callable(method):
                return cast(_HoverMethod, method)
        for base in cls.__bases__:
            method = self._find_method(base)
            if method:
                return method

        return None

    @language_id(*ROBOT_LANGUAGE_IDS)
    @_logger.call
    def collect(self, sender: Any, document: TextDocument, position: Position) -> Optional[Hover]:
        model = self.parent.documents_cache.get_model(document)

        result_nodes = get_nodes_at_position(model, position)

        if not result_nodes:
            return None

        result = self._hover_default(result_nodes, document, position)
        if result:
            return result

        for result_node in reversed(result_nodes):
            check_current_task_canceled()

            method = self._find_method(type(result_node))
            if method is not None:
                result = method(result_node, result_nodes, document, position)
                if result is not None:
                    return result

        return None

    def _hover_default(self, nodes: List[ast.AST], document: TextDocument, position: Position) -> Optional[Hover]:
        namespace = self.parent.documents_cache.get_namespace(document)

        all_variable_refs = namespace.variable_references
        if all_variable_refs:
            text = None
            highlight_range = None

            for variable, var_refs in all_variable_refs.items():
                check_current_task_canceled()

                found_range = (
                    variable.name_range
                    if variable.source == namespace.source and position.is_in_range(variable.name_range, False)
                    else next(
                        (r.range for r in var_refs if position.is_in_range(r.range)),
                        None,
                    )
                )
                value = None
                real_value = None
                if found_range is not None and (highlight_range is None or found_range.is_in_range(highlight_range)):
                    highlight_range = found_range
                    if variable.has_value or variable.resolvable:
                        if (
                            variable.type == VariableDefinitionType.BUILTIN_VARIABLE
                            and variable.matcher.normalized_name == "empty"
                        ):
                            line = document.get_lines()[found_range.start.line]
                            prefix = line[found_range.start.character - 2 : found_range.start.character - 1]
                            if prefix == "$":
                                value = "''"
                            elif prefix == "&":
                                value = "{}"
                            elif prefix == "@":
                                value = "[]"
                        else:
                            try:
                                real_value = namespace.imports_manager.resolve_variable(
                                    variable.name,
                                    str(document.uri.to_path().parent),
                                    namespace.get_resolvable_variables(position),
                                    namespace.python_evaluation_at(position.line),
                                )

                                value = _my_repr.repr(real_value)

                            except (
                                asyncio.CancelledError,
                                SystemExit,
                                KeyboardInterrupt,
                            ):
                                raise
                            except BaseException:
                                self._logger.exception("Error resolving variable: {e}", level=TRACE)
                                value = ""
                    else:
                        value = ""

                    text = f"### {variable.type.value.title()} `{variable.convertable_name}`\n\n"

                    if value:
                        text += "```python\n"
                        text += f"value: {type(real_value).__name__} = {value}\n"
                        text += "```\n"

                    text += "\n"
            if text:
                return Hover(
                    contents=MarkupContent(kind=MarkupKind.MARKDOWN, value=text),
                    range=highlight_range,
                )

        all_kw_refs = namespace.keyword_references
        if all_kw_refs:
            result: List[Tuple[Range, KeywordDoc]] = []

            for kw, kw_refs in all_kw_refs.items():
                check_current_task_canceled()

                found_range = (
                    kw.name_range
                    if kw.source == namespace.source and position.is_in_range(kw.name_range, False)
                    else next(
                        (r.range for r in kw_refs if position.is_in_range(r.range, False)),
                        None,
                    )
                )

                if found_range is not None:
                    result.append((found_range, kw))
            if result:
                r = result[0][0]
                if all(r == i[0] for i in result):
                    links = self.parent.robot_initialization_options.documentation_viewer_links
                    # a call that matches several keywords has no target
                    target = (
                        self.parent.robot_code_action_documentation.target_at(document, Range(position, position))
                        if links and len(result) == 1
                        else None
                    )
                    doc = "\n\n---\n\n".join(
                        self._keyword_markdown(i[1], document, namespace, links, target) for i in result
                    )

                    return Hover(
                        contents=MarkupContent(kind=MarkupKind.MARKDOWN, value=doc),
                        range=r,
                    )

        all_namespace_refs = namespace.namespace_references
        if all_namespace_refs:
            for ns, ns_refs in all_namespace_refs.items():
                check_current_task_canceled()

                found_range = (
                    ns.import_range
                    if ns.import_source == namespace.source and position.is_in_range(ns.import_range, False)
                    else (
                        ns.alias_range
                        if ns.import_source == namespace.source and position.is_in_range(ns.alias_range, False)
                        else next(
                            (r.range for r in ns_refs if position.is_in_range(r.range, False)),
                            None,
                        )
                    )
                )

                if found_range is not None:
                    return Hover(
                        contents=MarkupContent(
                            kind=MarkupKind.MARKDOWN,
                            value=self._namespace_markdown(ns, document, namespace, position),
                        ),
                        range=found_range,
                    )

        return None

    def _keyword_markdown(
        self,
        kw: KeywordDoc,
        document: TextDocument,
        namespace: Namespace,
        links: bool,
        target: Optional[DocumentationTarget],
    ) -> str:
        modify_doc_handler: Optional[Callable[[str], str]] = None
        if kw.libtype == "RESOURCE":

            def modify_doc_handler(t: str) -> str:
                # without a variable, the replacement only doubles each backslash, which breaks escaped link texts
                if links and not contains_variable(t, "$@&%"):
                    return t
                return cast(
                    str,
                    namespace.imports_manager.replace_variables_scalar(
                        t,
                        str(document.uri.to_path().parent),
                        namespace.get_resolvable_variables(),
                        ignore_errors=True,
                    ),
                )

        def render(link_resolver: Optional[LinkResolver]) -> str:
            return kw.to_markdown(
                modify_doc_handler=modify_doc_handler,
                link_resolver=link_resolver,
                reference_targets=keyword_reference_targets(kw, link_resolver is not None),
            )

        if not links:
            return render(None)
        link_resolver = (
            self.parent.robot_code_action_documentation.link_resolver(document, namespace, target, kw.parent)
            if target is not None and kw.parent is not None
            else None
        )
        return link_documentation(render, target, kw.parent, link_resolver=link_resolver)

    def _namespace_markdown(
        self, ns: LibraryEntry, document: TextDocument, namespace: Namespace, position: Position
    ) -> str:
        if not self.parent.robot_initialization_options.documentation_viewer_links:
            return ns.library_doc.to_markdown()

        target: Optional[DocumentationTarget] = None
        if not isinstance(ns, VariablesEntry):
            documentation = self.parent.robot_code_action_documentation
            # on an import name the target of the source actions, which knows the import's own
            # arguments; on an alias or a prefix the page of the hovered import
            target = documentation.target_at(document, Range(position, position))
            if target is None or target.keyword is not None:
                target = documentation.entry_target(ns, not isinstance(ns, ResourceEntry), document, namespace)

        return link_documentation(
            lambda link_resolver: ns.library_doc.to_markdown(link_resolver=link_resolver), target, ns.library_doc
        )

    def hover_TestCase(  # noqa: N802
        self,
        node: ast.AST,
        nodes: List[ast.AST],
        document: TextDocument,
        position: Position,
    ) -> Optional[Hover]:
        namespace = self.parent.documents_cache.get_namespace(document)
        test_case = cast(TestCase, node)

        if not position.is_in_range(range_from_node(test_case.header)):
            return None

        name_token = test_case.header.get_token(Token.TESTCASE_NAME)
        if name_token is None:
            return None

        doc = next((e for e in test_case.body if isinstance(e, Documentation)), None)
        tags = next((e for e in test_case.body if isinstance(e, Tags)), None)
        # Robot Framework's own mapping: names are case, space and underscore insensitive, the
        # first spelling is kept, the last value wins and the entries are sorted by name.
        # A `[Metadata]` setting with nothing after it is no metadata.
        metadata = RobotMetadata((e.name, e.value) for e in test_case.body if isinstance(e, Metadata) and e.name)

        section = next((e for e in nodes if isinstance(e, TestCaseSection)), None)
        kind = "Task" if section is not None and section.tasks else "Test Case"
        txt = ""

        if doc is not None:
            txt += "\n== Documentation ==\n"
            txt += f"\n{doc.value}\n"

        if tags is not None:
            txt += "\n*Tags*: "
            txt += f"{', '.join(tags.values)}\n"

        if metadata:
            txt += "\n*Metadata*:\n"
            for name, value in metadata.items():
                # list items keep one line per entry, indented lines continue a multi-line value
                value = value.replace("\n", "\n  ")
                txt += f"- {name}: {value}\n"

        def replace_variables(text: str) -> str:
            # a text that is only a variable gives its value, which can be anything
            return str(
                namespace.imports_manager.replace_variables_scalar(
                    text,
                    str(document.uri.to_path().parent),
                    namespace.get_resolvable_variables(),
                    ignore_errors=True,
                )
            )

        # the heading is written as Markdown, Robot Framework's format has no emphasis in a heading
        heading = f"## {kind} *{escape_text(replace_variables(test_case.name))}*\n"
        txt = "\n".join(part for part in (heading, MarkDownFormatter().format(replace_variables(txt))) if part)
        if self.parent.robot_initialization_options.documentation_viewer_links:
            # a test case has no page, links to a place in its documentation would open nothing
            txt = replace_anchor_links(txt, lambda anchor: None)
        return Hover(
            contents=MarkupContent(kind=MarkupKind.MARKDOWN, value=txt),
            range=range_from_token(name_token),
        )
