from concurrent.futures import CancelledError
from typing import TYPE_CHECKING, Any, List, Optional

from robotcode.core.concurrent import check_current_task_canceled, run_as_task
from robotcode.core.language import language_id
from robotcode.core.lsp.types import (
    Diagnostic,
    DiagnosticSeverity,
    DiagnosticTag,
    Position,
    Range,
)
from robotcode.core.text_document import TextDocument
from robotcode.core.utils.logging import LoggingDescriptor
from robotcode.core.utils.path import normalized_path
from robotcode.language_server.robotframework.configuration import AnalysisConfig
from robotcode.robot.diagnostics.diagnostic_rules import is_variable_name_intentionally_unused
from robotcode.robot.diagnostics.entities import (
    ArgumentDefinition,
    EnvironmentVariableDefinition,
    GlobalVariableDefinition,
    LibraryArgumentDefinition,
)
from robotcode.robot.diagnostics.library_doc import LibraryDoc
from robotcode.robot.diagnostics.namespace import Namespace
from robotcode.robot.language_definitions import ROBOT_LANGUAGE_IDS

from ...common.parts.diagnostics import DiagnosticsCollectType, DiagnosticsResult

if TYPE_CHECKING:
    from ..protocol import RobotLanguageServerProtocol

from .protocol_part import RobotLanguageServerProtocolPart


class RobotDiagnosticsProtocolPart(RobotLanguageServerProtocolPart):
    _logger = LoggingDescriptor()

    def __init__(self, parent: "RobotLanguageServerProtocol") -> None:
        super().__init__(parent)

        self.source_name = "robotcode.diagnostics"

        self.parent.on_initialized.add(self._on_initialized)

        self.parent.diagnostics.collect.add(self.collect_namespace_diagnostics)

        self.parent.diagnostics.collect.add(self.collect_unused_keyword_references)
        self.parent.diagnostics.collect.add(self.collect_unused_variable_references)

        self.parent.diagnostics.on_get_related_documents.add(self._on_get_related_documents)

    def _on_initialized(self, sender: Any) -> None:
        self.parent.diagnostics.analyze.add(self.analyze)
        self.parent.documents_cache.namespace_initialized.add(self._on_namespace_initialized)
        self.parent.documents_cache.namespace_invalidated.add(self._on_namespace_invalidated)
        self.parent.documents_cache.libraries_changed.add(self._on_libraries_changed)
        self.parent.documents_cache.resources_changed.add(self._on_resources_changed)
        self.parent.documents_cache.variables_changed.add(self._on_variables_changed)

    def _on_libraries_changed(self, sender: Any, libraries: List[LibraryDoc]) -> None:
        for doc in self.parent.documents.documents:
            namespace = self.parent.documents_cache.get_only_initialized_namespace(doc)
            if namespace is not None:
                lib_docs = (e.library_doc for e in namespace.libraries.values())
                if any(lib_doc in lib_docs for lib_doc in libraries):
                    self.parent.diagnostics.force_refresh_document(doc)

    def _on_resources_changed(self, sender: Any, resources: List[LibraryDoc]) -> None:
        changed_sources = {str(normalized_path(changed.source)) for changed in resources if changed.source is not None}
        for doc in self.parent.documents.documents:
            namespace = self.parent.documents_cache.get_only_initialized_namespace(doc)
            if namespace is not None:
                lib_docs = (e.library_doc for e in namespace.resources.values())
                if any(lib_doc.source == changed.source for lib_doc in lib_docs for changed in resources) or any(
                    # a resource file Robot Framework refused is not imported, but fixing it changes the result
                    failed.source in changed_sources
                    for failed in namespace.failed_imports
                ):
                    self.parent.diagnostics.force_refresh_document(doc)

    def _on_variables_changed(self, sender: Any, variables: List[LibraryDoc]) -> None:
        for doc in self.parent.documents.documents:
            namespace = self.parent.documents_cache.get_only_initialized_namespace(doc)
            if namespace is not None:
                lib_docs = (e.library_doc for e in namespace.variables_imports.values())
                if any(lib_doc in lib_docs for lib_doc in variables):
                    self.parent.diagnostics.force_refresh_document(doc)

    @language_id(*ROBOT_LANGUAGE_IDS)
    def analyze(self, sender: Any, document: TextDocument) -> None:
        self.parent.documents_cache.get_namespace(document).analyze()

    @language_id(*ROBOT_LANGUAGE_IDS)
    def _on_namespace_initialized(self, sender: Any, namespace: Namespace) -> None:
        # only a document open in the editor: a closed one gets its diagnostics renewed through the invalidation
        # that started the rebuild or through its own changes, marking it again would analyze it once more
        if namespace.document is not None and namespace.document.opened_in_editor:
            # the namespace is initialized under the lock of the document's cache entry, while the diagnostics
            # loop holds the diagnostics lock when it waits for a task that may wait for that entry
            run_as_task(self.parent.diagnostics.force_refresh_document, namespace.document)

    @language_id(*ROBOT_LANGUAGE_IDS)
    def _on_namespace_invalidated(self, sender: Any, namespace: Namespace) -> None:
        if namespace.document is not None:
            # also a closed document: the workspace diagnostics loop renews its analysis, which refreshes its
            # references and diagnostics
            run_as_task(self.parent.diagnostics.force_refresh_document, namespace.document)

    @language_id(*ROBOT_LANGUAGE_IDS)
    def _on_get_related_documents(self, sender: Any, document: TextDocument) -> Optional[List[TextDocument]]:
        namespace = self.parent.documents_cache.get_only_initialized_namespace(document)
        if namespace is None:
            return None

        result = []

        lib_doc = namespace.library_doc
        for doc in self.parent.documents.documents:
            if doc.language_id not in ROBOT_LANGUAGE_IDS:
                continue

            doc_namespace = self.parent.documents_cache.get_only_initialized_namespace(doc)
            if doc_namespace is None:
                continue

            if doc_namespace.is_analyzed():
                for ref in doc_namespace.namespace_references:
                    if ref.library_doc == lib_doc:
                        result.append(doc)

        return result

    def modify_diagnostics(self, document: TextDocument, diagnostics: List[Diagnostic]) -> List[Diagnostic]:
        return self.parent.documents_cache.get_diagnostic_modifier(document).modify_diagnostics(diagnostics)

    @language_id(*ROBOT_LANGUAGE_IDS)
    def collect_namespace_diagnostics(
        self, sender: Any, document: TextDocument, diagnostics_type: DiagnosticsCollectType
    ) -> DiagnosticsResult:
        try:
            namespace = self.parent.documents_cache.get_namespace(document)

            return DiagnosticsResult(
                self.collect_namespace_diagnostics, self.modify_diagnostics(document, namespace.diagnostics)
            )
        except (CancelledError, SystemExit, KeyboardInterrupt):
            raise
        except BaseException as e:
            self._logger.exception(e)
            return DiagnosticsResult(
                self.collect_namespace_diagnostics,
                [
                    Diagnostic(
                        range=Range(
                            start=Position(line=0, character=0),
                            end=Position(
                                line=len(document.get_lines()),
                                character=len((document.get_lines())[-1] or ""),
                            ),
                        ),
                        message=f"Fatal: can't get namespace diagnostics '{e}' ({type(e).__qualname__})",
                        severity=DiagnosticSeverity.ERROR,
                        source=self.source_name,
                        code=type(e).__qualname__,
                    )
                ],
            )

    @language_id(*ROBOT_LANGUAGE_IDS)
    @_logger.call
    def collect_unused_keyword_references(
        self, sender: Any, document: TextDocument, diagnostics_type: DiagnosticsCollectType
    ) -> DiagnosticsResult:
        config = self.parent.workspace.get_configuration(AnalysisConfig, document.uri)

        if not config.find_unused_references:
            return DiagnosticsResult(self.collect_unused_keyword_references, [])

        if diagnostics_type != DiagnosticsCollectType.SLOW:
            return DiagnosticsResult(self.collect_unused_keyword_references, None, True)

        return self._collect_unused_keyword_references(document)

    def _collect_unused_keyword_references(self, document: TextDocument) -> DiagnosticsResult:
        try:
            namespace = self.parent.documents_cache.get_namespace(document)

            result: List[Diagnostic] = []
            for kw in namespace.library_doc.keywords.values():
                check_current_task_canceled()

                references = self.parent.robot_references.find_keyword_references(document, kw, False, True)
                if not references:
                    result.append(
                        Diagnostic(
                            range=kw.name_range,
                            message=f"Keyword '{kw.name}' is not used.",
                            severity=DiagnosticSeverity.WARNING,
                            source=self.source_name,
                            code="KeywordNotUsed",
                            tags=[DiagnosticTag.UNNECESSARY],
                        )
                    )

            return DiagnosticsResult(self.collect_unused_keyword_references, self.modify_diagnostics(document, result))
        except (CancelledError, SystemExit, KeyboardInterrupt):
            raise
        except BaseException as e:
            return DiagnosticsResult(
                self.collect_unused_keyword_references,
                [
                    Diagnostic(
                        range=Range(
                            start=Position(line=0, character=0),
                            end=Position(
                                line=len(document.get_lines()),
                                character=len((document.get_lines())[-1] or ""),
                            ),
                        ),
                        message=f"Fatal: can't collect unused keyword references '{e}' ({type(e).__qualname__})",
                        severity=DiagnosticSeverity.ERROR,
                        source=self.source_name,
                        code=type(e).__qualname__,
                    )
                ],
            )

    @language_id(*ROBOT_LANGUAGE_IDS)
    @_logger.call
    def collect_unused_variable_references(
        self, sender: Any, document: TextDocument, diagnostics_type: DiagnosticsCollectType
    ) -> DiagnosticsResult:
        config = self.parent.workspace.get_configuration(AnalysisConfig, document.uri)

        if not config.find_unused_references:
            return DiagnosticsResult(self.collect_unused_variable_references, [])

        if diagnostics_type != DiagnosticsCollectType.SLOW:
            return DiagnosticsResult(self.collect_unused_variable_references, None, True)

        return self._collect_unused_variable_references(document)

    def _collect_unused_variable_references(self, document: TextDocument) -> DiagnosticsResult:
        try:
            namespace = self.parent.documents_cache.get_namespace(document)

            result: List[Diagnostic] = []

            for var in namespace.variable_references.keys():
                check_current_task_canceled()

                if isinstance(
                    var, (LibraryArgumentDefinition, EnvironmentVariableDefinition, GlobalVariableDefinition)
                ):
                    continue

                if is_variable_name_intentionally_unused(var):
                    continue

                references = self.parent.robot_references.find_variable_references(document, var, False, True)
                if not references:
                    result.append(
                        Diagnostic(
                            range=var.name_range,
                            message=f"{'Argument' if isinstance(var, ArgumentDefinition) else 'Variable'}"
                            f" '{var.name}' is not used.",
                            severity=DiagnosticSeverity.WARNING,
                            source=self.source_name,
                            code="VariableNotUsed",
                            tags=[DiagnosticTag.UNNECESSARY],
                        )
                    )

            return DiagnosticsResult(self.collect_unused_variable_references, self.modify_diagnostics(document, result))
        except (CancelledError, SystemExit, KeyboardInterrupt):
            raise
        except BaseException as e:
            return DiagnosticsResult(
                self.collect_unused_variable_references,
                [
                    Diagnostic(
                        range=Range(
                            start=Position(line=0, character=0),
                            end=Position(
                                line=len(document.get_lines()),
                                character=len((document.get_lines())[-1] or ""),
                            ),
                        ),
                        message=f"Fatal: can't collect unused variable references '{e}' ({type(e).__qualname__})",
                        severity=DiagnosticSeverity.ERROR,
                        source=self.source_name,
                        code=type(e).__qualname__,
                    )
                ],
            )
