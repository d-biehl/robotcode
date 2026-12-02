from __future__ import annotations

import ast
import io
import threading
import weakref
from logging import CRITICAL
from pathlib import Path
from typing import (
    Any,
    Callable,
    Dict,
    Iterable,
    Iterator,
    List,
    Optional,
    Tuple,
    Union,
    cast,
)

from robot.parsing.lexer.tokens import Token
from robotcode.core.documents_manager import DocumentsManager
from robotcode.core.event import event
from robotcode.core.filewatcher import FileWatcherManagerBase
from robotcode.core.text_document import TextDocument
from robotcode.core.uri import Uri
from robotcode.core.utils.logging import LoggingDescriptor
from robotcode.core.utils.path import DiskInfo, normalized_path
from robotcode.core.workspace import Workspace, WorkspaceFolder
from robotcode.robot.diagnostics.diagnostics_modifier import (
    DiagnosticModifiersConfig,
    DiagnosticsModifier,
    text_contains_diagnostic_modifier,
)

from ..config.model import RobotBaseProfile
from ..document_formats import is_markdown_file
from ..language_definitions import MARKDOWN_LANGUAGE_ID
from ..utils import RF_VERSION
from ..utils.markdown_blocks import RobotBlock, find_robot_blocks, read_markdown_data
from ..utils.stubs import Languages
from .data_cache import CacheSection
from .imports_manager import ImportsManager, NamespaceMetaData, model_doc_cache_source
from .library_doc import LibraryDoc
from .namespace import (
    DocumentType,
    Namespace,
    NamespaceBuilder,
    NamespaceData,
)
from .project_index import ProjectIndex
from .workspace_config import (
    AnalysisCapabilitiesConfig,
    AnalysisDiagnosticModifiersConfig,
    AnalysisRobotConfig,
    CacheConfig,
    CapabilityLevel,
    ExperimentalConfig,
    RobotConfig,
    WorkspaceAnalysisConfig,
)


class UnknownFileTypeError(Exception):
    pass


DataReader = Callable[[str], Tuple[str, Dict[int, int]]]


def _namespace_cache_key(source: str, document_type: Optional[DocumentType]) -> str:
    """Disk-cache entry name for a namespace.

    Includes the document type because the same file can be analyzed both as
    a suite (GENERAL) and as an imported resource (RESOURCE) — the results
    must not overwrite each other. "\\n" as separator is impossible in Windows
    paths and never appears in real-world POSIX paths (where it is technically
    legal); the key is parsed back only to tell the source of an entry.
    """
    return f"{source}\n{document_type.value if document_type is not None else ''}"


def _namespace_cache_source(entry_name: str) -> str:
    """The source of a namespace entry in the disk cache, see `_namespace_cache_key`."""
    return entry_name.split("\n", 1)[0]


class _CacheEntry:
    pass


class DocumentsCacheHelper:
    _logger = LoggingDescriptor()

    def __init__(
        self,
        workspace: Workspace,
        documents_manager: DocumentsManager,
        file_watcher_manager: FileWatcherManagerBase,
        robot_profile: Optional[RobotBaseProfile],
        analysis_config: Optional[WorkspaceAnalysisConfig],
    ) -> None:
        self.INITIALIZED_NAMESPACE = _CacheEntry()

        self.workspace = workspace
        self.documents_manager = documents_manager
        self.file_watcher_manager = file_watcher_manager

        self.robot_profile = robot_profile or RobotBaseProfile()
        self.analysis_config = analysis_config or WorkspaceAnalysisConfig()

        self.data_readers: Dict[str, DataReader] = {MARKDOWN_LANGUAGE_ID: read_markdown_data}

        self._imports_managers_lock = threading.RLock()
        self._imports_managers: weakref.WeakKeyDictionary[WorkspaceFolder, ImportsManager] = weakref.WeakKeyDictionary()
        self._default_imports_manager: Optional[ImportsManager] = None
        self._workspace_languages_lock = threading.RLock()
        self._workspace_languages: weakref.WeakKeyDictionary[WorkspaceFolder, Optional[Languages]] = (
            weakref.WeakKeyDictionary()
        )
        self._project_indexes_lock = threading.RLock()
        self._project_indexes: weakref.WeakKeyDictionary[WorkspaceFolder, ProjectIndex] = weakref.WeakKeyDictionary()
        self._default_project_index: Optional[ProjectIndex] = None

    def get_project_index(self, document: TextDocument) -> ProjectIndex:
        return self.get_project_index_for_uri(document.uri)

    def get_project_index_for_uri(self, uri: Uri) -> ProjectIndex:
        return self.get_project_index_for_workspace_folder(self.workspace.get_workspace_folder(uri))

    def get_project_index_for_workspace_folder(self, folder: Optional[WorkspaceFolder]) -> ProjectIndex:
        if folder is None:
            if len(self.workspace.workspace_folders) == 1:
                folder = self.workspace.workspace_folders[0]
            else:
                return self.default_project_index()

        with self._project_indexes_lock:
            if folder not in self._project_indexes:
                self._project_indexes[folder] = self._create_project_index()
            return self._project_indexes[folder]

    def default_project_index(self) -> ProjectIndex:
        with self._project_indexes_lock:
            if self._default_project_index is None:
                self._default_project_index = self._create_project_index()
            return self._default_project_index

    def _create_project_index(self) -> ProjectIndex:
        documents_manager = self.documents_manager
        # converting a path is most of the cost of a lookup, and the URI of a file does not change
        uris: Dict[str, Uri] = {}

        # only the files the documents manager still holds count; the check refers to the documents manager and
        # not to this helper, which would make the helper and its indexes a reference cycle
        def is_known_source(source: str) -> bool:
            uri = uris.get(source)
            if uri is None:
                uri = uris[source] = Uri.from_path(source).normalized()
            return documents_manager.get(uri) is not None

        return ProjectIndex(is_known_source)

    def get_languages_for_document(self, document_or_uri: Union[TextDocument, Uri, str]) -> Optional[Languages]:
        if RF_VERSION < (6, 0):
            return None

        from robot.conf.languages import (
            Languages as RobotLanguages,
        )

        uri: Union[Uri, str]

        if isinstance(document_or_uri, TextDocument):
            uri = document_or_uri.uri
        else:
            uri = document_or_uri

        folder = self.workspace.get_workspace_folder(uri)

        if folder is None:
            return None

        with self._workspace_languages_lock:
            if folder in self._workspace_languages:
                return self._workspace_languages[folder]

            self._logger.debug(lambda: f"Get language config for {uri} in workspace {folder.uri}")
            config = self.workspace.get_configuration(RobotConfig, folder.uri)

            languages = [str(v) for v in self.robot_profile.languages or []]
            languages += config.languages or []

            if not languages:
                self._workspace_languages[folder] = None
                return None

            result = RobotLanguages()
            for lang in languages:
                try:
                    result.add_language(lang)
                except ValueError as e:
                    ex = e
                    self._logger.exception(
                        lambda: f"Language configuration is not valid: {ex}",
                        exc_info=ex,
                        level=CRITICAL,
                    )

            self._workspace_languages[folder] = result

        return cast(Languages, RobotLanguages(result.languages))

    def build_languages_from_model(
        self, document: TextDocument, model: ast.AST
    ) -> Tuple[Optional[Languages], Optional[Languages]]:
        if RF_VERSION < (6, 0):
            return (None, None)

        from robot.conf.languages import (
            Languages as RobotLanguages,
        )

        # pyright: ignore[reportMissingImports]
        from robot.parsing.model.blocks import File

        workspace_langs = self.get_languages_for_document(document)

        return (
            cast(
                Languages,
                RobotLanguages(
                    [
                        *(workspace_langs.languages if workspace_langs else []),
                        *(model.languages if isinstance(model, File) else []),
                    ]
                ),
            ),
            workspace_langs,
        )

    def get_document_type(self, document: TextDocument) -> DocumentType:
        return document.get_cache(self.__get_document_type)

    def __get_document_type(self, document: TextDocument) -> DocumentType:
        path = document.uri.to_path()
        suffix = path.suffix.lower()

        if path.name == "__init__.robot":
            return DocumentType.INIT
        if suffix == ".robot":
            return DocumentType.GENERAL
        if suffix == ".resource":
            return DocumentType.RESOURCE
        if document.language_id == MARKDOWN_LANGUAGE_ID:
            # like Robot Framework: `__init__.robot.md` is a suite file
            return DocumentType.INIT if path.stem.lower() == "__init__" else DocumentType.GENERAL

        return DocumentType.UNKNOWN

    def get_markdown_blocks(self, document: TextDocument) -> List[RobotBlock]:
        """The code blocks Robot Framework executes, of a Markdown document."""
        return document.get_cache(self.__get_markdown_blocks)

    def __get_markdown_blocks(self, document: TextDocument) -> List[RobotBlock]:
        return find_robot_blocks(document.text())

    def __data_reader(self, document: TextDocument, resource: bool) -> Optional[DataReader]:
        # Robot Framework picks the parser of a resource file by its suffix, also without an active format
        if resource and is_markdown_file(document.uri.to_path()):
            return read_markdown_data

        return self.data_readers.get(document.language_id) if document.language_id is not None else None

    def __tokenize(
        self, document: TextDocument, tokenizer: Callable[..., Iterable[Token]], resource: bool = False
    ) -> List[Token]:
        lang = self.get_languages_for_document(document)

        reader = self.__data_reader(document, resource)
        if reader is None:
            with io.StringIO(document.text()) as content:
                return [e for e in tokenizer(content, lang=lang)]

        data, offsets = reader(document.text())
        with io.StringIO(data) as content:
            tokens: List[Token] = [e for e in tokenizer(content, lang=lang)]
        if offsets:
            for token in tokens:
                token.col_offset += offsets.get(token.lineno, 0)
        return tokens

    def get_tokens(self, document: TextDocument) -> List[Token]:
        document_type = self.get_document_type(document)
        if document_type == DocumentType.INIT:
            return self.__get_init_tokens(document)
        if document_type == DocumentType.GENERAL:
            return self.__get_general_tokens(document)
        if document_type == DocumentType.RESOURCE:
            return self.__get_resource_tokens(document)

        raise UnknownFileTypeError(str(document.uri))

    def __internal_get_tokens(
        self,
        source: Any,
        tokenize_variables: bool = False,
        lang: Any = None,
    ) -> Any:
        import robot.api

        if RF_VERSION >= (6, 0):
            return robot.api.get_tokens(
                source,
                data_only=False,
                tokenize_variables=tokenize_variables,
                lang=lang,
            )

        return robot.api.get_tokens(source, data_only=False, tokenize_variables=tokenize_variables)

    def __internal_get_resource_tokens(
        self,
        source: Any,
        tokenize_variables: bool = False,
        lang: Any = None,
    ) -> Any:
        import robot.api

        if RF_VERSION >= (6, 0):
            return robot.api.get_resource_tokens(
                source,
                data_only=False,
                tokenize_variables=tokenize_variables,
                lang=lang,
            )

        return robot.api.get_resource_tokens(source, data_only=False, tokenize_variables=tokenize_variables)

    def __internal_get_init_tokens(
        self,
        source: Any,
        tokenize_variables: bool = False,
        lang: Any = None,
    ) -> Any:
        import robot.api

        if RF_VERSION >= (6, 0):
            return robot.api.get_init_tokens(
                source,
                data_only=False,
                tokenize_variables=tokenize_variables,
                lang=lang,
            )

        return robot.api.get_init_tokens(source, data_only=False, tokenize_variables=tokenize_variables)

    def __get_general_tokens(self, document: TextDocument) -> List[Token]:
        return self.__tokenize(document, self.__internal_get_tokens)

    def __get_resource_tokens(self, document: TextDocument) -> List[Token]:
        return self.__tokenize(document, self.__internal_get_resource_tokens, resource=True)

    def __get_init_tokens(self, document: TextDocument) -> List[Token]:
        return self.__tokenize(document, self.__internal_get_init_tokens)

    def get_model(self, document: TextDocument) -> ast.AST:
        document_type = self.get_document_type(document)

        if document_type == DocumentType.INIT:
            return self.get_init_model(document)
        if document_type == DocumentType.GENERAL:
            return self.get_general_model(document)
        if document_type == DocumentType.RESOURCE:
            return self.get_resource_model(document)

        return self.get_general_model(document)

    def get_uncached_model(self, document: TextDocument) -> ast.AST:
        """Build a fresh model that is never cached on the document.

        The cached model returned by `get_model` is shared between all features.
        Consumers that mutate the model in place (e.g. the Robocop formatter) must
        use this instead, otherwise the mutations corrupt the cached model and break
        subsequent operations.
        """
        document_type = self.get_document_type(document)

        if document_type == DocumentType.INIT:
            return self.__get_init_model(document)
        if document_type == DocumentType.RESOURCE:
            return self.__get_resource_model(document)

        return self.__get_general_model(document)

    def __get_model(
        self,
        document: TextDocument,
        tokens: Iterable[Any],
        document_type: DocumentType,
    ) -> ast.AST:
        from robot.parsing.parser.parser import _get_model

        def get_tokens(source: str, data_only: bool = False, lang: Any = None) -> Iterator[Token]:
            for t in tokens:
                yield t

        if RF_VERSION >= (6, 0):
            model = _get_model(get_tokens, document.uri.to_path(), False, None, None)
        else:
            model = _get_model(get_tokens, document.uri.to_path(), False, None)

        if not hasattr(model, "source"):
            model.source = str(document.uri.to_path())
        model.model_type = document_type

        return cast(ast.AST, model)

    def get_general_model(self, document: TextDocument) -> ast.AST:
        if document.version is None:
            return self.__get_general_model(document)

        return document.get_cache(self.__get_general_model)

    def __get_general_model(self, document: TextDocument) -> ast.AST:
        return self.__get_model(document, self.__get_general_tokens(document), DocumentType.GENERAL)

    def get_resource_model(self, document: TextDocument) -> ast.AST:
        if document.version is None:
            return self.__get_resource_model(document)

        return document.get_cache(self.__get_resource_model)

    def __get_resource_model(self, document: TextDocument) -> ast.AST:
        return self.__get_model(document, self.__get_resource_tokens(document), DocumentType.RESOURCE)

    def get_init_model(self, document: TextDocument) -> ast.AST:
        if document.version is None:
            return self.__get_init_model(document)

        return document.get_cache(self.__get_init_model)

    def __get_init_model(self, document: TextDocument) -> ast.AST:
        return self.__get_model(document, self.__get_init_tokens(document), DocumentType.INIT)

    def get_namespace(self, document: TextDocument) -> Namespace:
        document_type = self.get_document_type(document)

        if document_type == DocumentType.INIT:
            return self.get_init_namespace(document)
        if document_type == DocumentType.RESOURCE:
            return self.get_resource_namespace(document)

        return self.get_general_namespace(document)

    def get_resource_namespace(self, document: TextDocument) -> Namespace:
        return document.get_cache(self.__get_resource_namespace)

    def __get_resource_namespace(self, document: TextDocument) -> Namespace:
        return self.__get_namespace_for_document_type(document, DocumentType.RESOURCE)

    def get_init_namespace(self, document: TextDocument) -> Namespace:
        return document.get_cache(self.__get_init_namespace)

    def __get_init_namespace(self, document: TextDocument) -> Namespace:
        return self.__get_namespace_for_document_type(document, DocumentType.INIT)

    def get_general_namespace(self, document: TextDocument) -> Namespace:
        return document.get_cache(self.__get_general_namespace)

    def __get_general_namespace(self, document: TextDocument) -> Namespace:
        return self.__get_namespace_for_document_type(document, DocumentType.GENERAL)

    @event
    def namespace_initialized(sender, namespace: Namespace) -> None: ...

    @event
    def namespace_invalidated(sender, namespace: Namespace) -> None: ...

    def _invalidate_namespace(self, sender: Namespace) -> None:
        # the file's references stay in the index until its next analysis replaces them
        document = sender.document
        if document is not None:
            document.remove_cache_entry(self.__get_general_namespace)
            document.remove_cache_entry(self.__get_init_namespace)
            document.remove_cache_entry(self.__get_resource_namespace)

            self.namespace_invalidated(self, sender)

    def __namespace_initialized(self, namespace: Namespace) -> None:
        if namespace.document is not None:
            namespace.document.set_data(self.INITIALIZED_NAMESPACE, namespace)
            self.namespace_initialized(self, namespace)

    def get_initialized_namespace(self, document: TextDocument) -> Namespace:
        result: Optional[Namespace] = document.get_data(self.INITIALIZED_NAMESPACE)
        if result is None:
            self._logger.debug(lambda: f"There is no initialized Namespace: {document.uri if document else None}")
            result = self.get_namespace(document)
        return result

    def get_only_initialized_namespace(self, document: TextDocument) -> Optional[Namespace]:
        return cast(Optional[Namespace], document.get_data(self.INITIALIZED_NAMESPACE))

    def __get_namespace_for_document_type(
        self, document: TextDocument, document_type: Optional[DocumentType]
    ) -> Namespace:
        source = str(document.uri.to_path())
        imports_manager = self.get_imports_manager(document)
        semantic_model_enabled = self._is_semantic_model_enabled(document)

        # Capture the disk state before the model is parsed: this snapshot can
        # only be older than the analyzed content, never newer, so anything
        # persisted under it self-heals with a cache miss.
        disk_info = document.disk_info

        # --- Try disk cache (cold-start acceleration) ---
        cache_namespaces = self.analysis_config.cache.cache_namespaces
        if cache_namespaces and document.version is None and disk_info is not None:
            result = self._try_load_cached_namespace(
                source, document, document_type, imports_manager, semantic_model_enabled, disk_info
            )
            if result is not None:
                return result

        # --- Cache miss: full build ---
        if document_type is not None and document_type == DocumentType.INIT:
            model = self.get_init_model(document)
        elif document_type is not None and document_type == DocumentType.RESOURCE:
            model = self.get_resource_model(document)
        elif document_type is not None and document_type == DocumentType.GENERAL:
            model = self.get_general_model(document)
        else:
            model = self.get_model(document)

        # The document may have been re-read from disk while the model was
        # parsed; the captured snapshot then no longer describes the parsed
        # content and must not label anything written during the build (the
        # builder writes RESOURCE cache entries under this snapshot).
        if disk_info is not None and document.disk_info != disk_info:
            disk_info = None

        languages, workspace_languages = self.build_languages_from_model(document, model)
        builder = NamespaceBuilder(
            imports_manager,
            model,
            source,
            document,
            document_type,
            languages,
            workspace_languages,
            disk_info=disk_info,
        )
        builder.set_semantic_model_enabled(semantic_model_enabled)

        result = builder.build()

        # Save to disk cache — the re-checks in _namespace_is_cacheable catch
        # a watcher re-read (disk_info) and a didOpen on another thread
        # (version) that happened during the build.
        if cache_namespaces and self._namespace_is_cacheable(document, disk_info):
            assert disk_info is not None
            self._save_namespace_to_cache(
                source, document, document_type, result, imports_manager, disk_info, semantic_model_enabled
            )

        # Update the folder-scoped reference index
        self.get_project_index(document).update_file(result.source, result)

        # When the namespace detects dependency changes, evict the
        # document cache entry so it gets rebuilt on next access.
        result.invalidated.add(self._invalidate_namespace)

        # Mark as initialized for consumers that need early access
        self.__namespace_initialized(result)

        return result

    def _is_semantic_model_enabled(self, document: TextDocument) -> bool:
        experimental_config = self.workspace.get_configuration(ExperimentalConfig, document.uri)
        return self.analysis_config.semantic_model or experimental_config.semantic_model

    @staticmethod
    def _namespace_is_cacheable(document: TextDocument, disk_info: Optional[DiskInfo]) -> bool:
        """Whether a namespace built from this document may be persisted.

        Only when the analyzed content is the on-disk state: not an editor
        buffer (version), backed by a trusted snapshot, and the document still
        holds exactly that snapshot.
        """
        return (
            document.version is None and disk_info is not None and disk_info.trusted and document.disk_info == disk_info
        )

    def _try_load_cached_namespace(
        self,
        source: str,
        document: TextDocument,
        document_type: Optional[DocumentType],
        imports_manager: ImportsManager,
        semantic_model_enabled: bool,
        disk_info: DiskInfo,
    ) -> Optional[Namespace]:
        """Attempt to load a Namespace from the disk cache.

        ``disk_info`` is the snapshot of the document content the namespace
        will represent; the cached entry is validated against it, not against
        the current disk state. Returns None on cache miss or validation
        failure.
        """
        data_cache = imports_manager.data_cache

        # Check source file exists before attempting cache lookup
        if not Path(source).exists():
            return None

        try:
            entry = data_cache.read_entry(
                CacheSection.NAMESPACE, _namespace_cache_key(source, document_type), NamespaceMetaData, NamespaceData
            )
        except (SystemExit, KeyboardInterrupt):
            raise
        except BaseException as e:
            ex = e
            self._logger.debug(
                lambda: f"Failed to read namespace cache for {source}: {ex}",
                context_name="import",
            )
            return None

        meta = entry.meta if entry is not None else None
        if entry is None or meta is None:
            self._logger.debug(
                lambda: f"Cache miss for {source}: no cached entry found",
                context_name="cache",
            )
            return None

        if getattr(meta, "semantic_model_enabled", None) != semantic_model_enabled:
            self._logger.debug(
                lambda: f"Cache miss for {source}: semantic model setting changed",
                context_name="cache",
            )
            return None

        if not imports_manager.validate_namespace_meta(meta, disk_info):
            self._logger.debug(
                lambda: f"Cache miss for {source}: cached entry is stale, re-analyzing",
                context_name="cache",
            )
            return None

        # Meta is valid — load the full NamespaceData (lazy deserialization)
        try:
            namespace_data = entry.data
        except (SystemExit, KeyboardInterrupt):
            raise
        except BaseException as e:
            ex = e
            self._logger.debug(
                lambda: f"Failed to read namespace data for {source}: {ex}",
                context_name="import",
            )
            return None

        # Reconstruct the Namespace from cached data.
        # Try to get the file's ResourceDoc from the RESOURCE disk cache first
        # (avoids parsing the model if already cached). Falls back to parsing.
        try:
            library_doc = imports_manager.get_resource_doc_from_document(document)
            result = Namespace.from_data(namespace_data, imports_manager, library_doc, document)
        except (SystemExit, KeyboardInterrupt):
            raise
        except BaseException as e:
            ex = e
            self._logger.debug(
                lambda: f"Failed to reconstruct namespace from cache for {source}: {ex}",
                context_name="import",
            )
            return None

        # from_data resolved the imports again with the current Python path and environment variables. A namespace
        # with a failed import is never stored and the dependency keys name the files found, so a failed import or
        # other keys mean that an import finds another file or none now.
        if result.failed_imports or set(result.dependency_metas or {}) != set(meta.dependency_fingerprints):
            self._logger.debug(
                lambda: f"Cache miss for {source}: the imports find other files now, re-analyzing",
                context_name="cache",
            )
            return None

        self._logger.debug(
            lambda: f"Loaded namespace from disk cache for {source}",
            context_name="import",
        )

        # Update the folder-scoped reference index
        self.get_project_index(document).update_file(result.source, result)

        result.invalidated.add(self._invalidate_namespace)
        self.__namespace_initialized(result)

        return result

    def remove_cached_analysis(self, path: Path) -> None:
        """Remove the entries of a Robot Framework file from the analysis cache, as for a file that was deleted."""
        uri = Uri.from_path(path).normalized()
        source = str(uri.to_path())
        try:
            imports_manager = self.get_imports_manager_for_uri(uri)
            imports_manager.data_cache.remove_entries(
                CacheSection.NAMESPACE, [_namespace_cache_key(source, document_type) for document_type in DocumentType]
            )
            imports_manager.remove_cached_resource_docs([str(normalized_path(source))])
        except (SystemExit, KeyboardInterrupt):
            raise
        except BaseException as e:
            ex = e
            self._logger.debug(
                lambda: f"Failed to remove the analysis cache entries of {source}: {ex}",
                context_name="cache",
            )

    def remove_cached_analyses_of_missing_files(self, folder: WorkspaceFolder) -> None:
        """Remove the entries of the files that do not exist from the analysis cache of a workspace folder."""
        imports_manager = self.get_imports_manager_for_workspace_folder(folder)
        data_cache = imports_manager.data_cache
        try:
            for section, source_of in (
                (CacheSection.NAMESPACE, _namespace_cache_source),
                (CacheSection.RESOURCE, model_doc_cache_source),
            ):
                missing = [
                    entry.entry_name
                    for entry in data_cache.list_entries(section)
                    if not Path(source_of(entry.entry_name)).exists()
                ]
                if not missing:
                    continue
                if section == CacheSection.RESOURCE:
                    imports_manager.remove_cached_resource_docs(sorted({model_doc_cache_source(m) for m in missing}))
                else:
                    data_cache.remove_entries(section, missing)
        except (SystemExit, KeyboardInterrupt):
            raise
        except BaseException as e:
            ex = e
            self._logger.debug(
                lambda: f"Failed to remove the cache entries of missing files: {ex}", context_name="cache"
            )

    def _save_namespace_to_cache(
        self,
        source: str,
        document: TextDocument,
        document_type: Optional[DocumentType],
        namespace: Namespace,
        imports_manager: ImportsManager,
        disk_info: DiskInfo,
        semantic_model_enabled: bool,
    ) -> None:
        """Save a Namespace to the disk cache.

        ``disk_info`` must be the snapshot captured before the namespace was
        built; the entry is skipped when the namespace's state is not fully
        trustworthy or the document changed in the meantime.
        """
        try:
            meta = imports_manager.build_namespace_meta(
                source, namespace, disk_info, semantic_model_enabled=semantic_model_enabled
            )
            if meta is None:
                self._logger.debug(
                    lambda: f"Skip caching namespace for {source}: state not trustworthy",
                    context_name="cache",
                )
                return

            data = namespace.to_data()

            # to_data() takes time — re-check that the document still holds
            # exactly the content this namespace was built from.
            if not self._namespace_is_cacheable(document, disk_info):
                self._logger.debug(
                    lambda: f"Skip caching namespace for {source}: document changed during save",
                    context_name="cache",
                )
                return

            data_cache = imports_manager.data_cache
            data_cache.save_entry(CacheSection.NAMESPACE, _namespace_cache_key(source, document_type), meta, data)
        except (SystemExit, KeyboardInterrupt):
            raise
        except BaseException as e:
            ex = e
            self._logger.debug(
                lambda: f"Failed to save namespace cache for {source}: {ex}",
                context_name="import",
            )

    def create_imports_manager(self, root_uri: Uri) -> ImportsManager:
        cache_base_path = self.calc_cache_path(root_uri)

        robot_config = self.workspace.get_configuration(RobotConfig, root_uri)

        cache_config = self.workspace.get_configuration(CacheConfig, root_uri)
        environment = {k: str(v) for k, v in (self.robot_profile.env or {}).items()}
        if robot_config.env:
            environment.update(robot_config.env)

        variables = {
            **{k1: str(v1) for k1, v1 in (self.robot_profile.variables or {}).items()},
            **robot_config.variables,
        }
        variable_files = [
            *(str(k) for k in self.robot_profile.variable_files or []),
            *robot_config.variable_files,
        ]

        analysis_config = self.workspace.get_configuration(AnalysisRobotConfig, root_uri)
        # an editor entry overrides the robot.toml entry of the same name
        capabilities_config = self.workspace.get_configuration(AnalysisCapabilitiesConfig, root_uri)
        python_evaluation = (
            capabilities_config.python_evaluation
            if capabilities_config.python_evaluation is not None
            else self.analysis_config.capabilities.python_evaluation
        )
        result = ImportsManager(
            self.documents_manager,
            self.file_watcher_manager,
            self,
            root_uri.to_path(),
            variables,
            variable_files,
            environment,
            self.analysis_config.cache.ignored_libraries + cache_config.ignored_libraries,
            self.analysis_config.cache.ignored_variables + cache_config.ignored_variables,
            self.analysis_config.cache.ignore_arguments_for_library + cache_config.ignore_arguments_for_library,
            self.analysis_config.robot.global_library_search_order + analysis_config.global_library_search_order,
            cache_base_path,
            load_library_timeout=(
                analysis_config.load_library_timeout
                if analysis_config.load_library_timeout is not None
                else self.analysis_config.robot.load_library_timeout
            ),
            python_evaluation=python_evaluation == CapabilityLevel.ALLOW,
        )

        result.libraries_changed.add(self._on_libraries_changed)
        result.resources_changed.add(self._on_resources_changed)
        result.variables_changed.add(self._on_variables_changed)

        return result

    @event
    def libraries_changed(sender, libraries: List[LibraryDoc]) -> None: ...

    @event
    def resources_changed(sender, resources: List[LibraryDoc]) -> None: ...

    @event
    def variables_changed(sender, variables: List[LibraryDoc]) -> None: ...

    def _on_libraries_changed(self, sender: ImportsManager, libraries: List[LibraryDoc]) -> None:
        self.libraries_changed(self, libraries)

    def _on_resources_changed(self, sender: ImportsManager, resources: List[LibraryDoc]) -> None:
        self.resources_changed(self, resources)

    def _on_variables_changed(self, sender: ImportsManager, variables: List[LibraryDoc]) -> None:
        self.variables_changed(self, variables)

    def default_imports_manager(self) -> ImportsManager:
        with self._imports_managers_lock:
            if self._default_imports_manager is None:
                self._default_imports_manager = self.create_imports_manager(
                    self.workspace.root_uri
                    if self.workspace.root_uri is not None
                    else Uri.from_path(Path(".").absolute())
                )

            return self._default_imports_manager

    def get_imports_manager(self, document: TextDocument) -> ImportsManager:
        return self.get_imports_manager_for_uri(document.uri)

    def get_imports_manager_for_uri(self, uri: Uri) -> ImportsManager:
        return self.get_imports_manager_for_workspace_folder(self.workspace.get_workspace_folder(uri))

    def get_imports_manager_for_workspace_folder(self, folder: Optional[WorkspaceFolder]) -> ImportsManager:
        if folder is None:
            if len(self.workspace.workspace_folders) == 1:
                folder = self.workspace.workspace_folders[0]
            else:
                return self.default_imports_manager()

        with self._imports_managers_lock:
            if folder not in self._imports_managers:
                self._imports_managers[folder] = self.create_imports_manager(folder.uri)

            return self._imports_managers[folder]

    def calc_cache_path(self, folder_uri: Uri) -> Path:
        from .data_cache import resolve_cache_base_path

        folder = folder_uri.to_path()
        cache_dir = self.analysis_config.cache_dir
        return resolve_cache_base_path(folder / cache_dir if cache_dir else folder)

    def get_diagnostic_modifier(self, document: TextDocument) -> DiagnosticsModifier:
        return document.get_cache(self.__get_diagnostic_modifier)

    def __get_diagnostic_modifier(self, document: TextDocument) -> DiagnosticsModifier:
        modifiers_config = self.workspace.get_configuration(AnalysisDiagnosticModifiersConfig, document.uri)

        has_modifier = text_contains_diagnostic_modifier(document.text())

        if has_modifier:
            self._logger.debug(
                lambda: f"Document {document.uri} contains diagnostic modifier comment, analyzing model for it"
            )

        return DiagnosticsModifier(
            self.get_model(document) if has_modifier else None,
            DiagnosticModifiersConfig(
                ignore=self.analysis_config.modifiers.ignore + modifiers_config.ignore,
                error=self.analysis_config.modifiers.error + modifiers_config.error,
                warning=self.analysis_config.modifiers.warning + modifiers_config.warning,
                information=self.analysis_config.modifiers.information + modifiers_config.information,
                hint=self.analysis_config.modifiers.hint + modifiers_config.hint,
            ),
        )
