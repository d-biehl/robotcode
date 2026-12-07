import ast
import multiprocessing as mp
import os
import sys
import threading
import time
import weakref
from abc import ABC, abstractmethod
from concurrent.futures import ProcessPoolExecutor
from dataclasses import dataclass, field, replace
from multiprocessing.connection import Connection, wait
from pathlib import Path
from typing import (
    TYPE_CHECKING,
    Any,
    Callable,
    Dict,
    List,
    Mapping,
    Optional,
    Set,
    Tuple,
    Union,
    final,
)

from robot.errors import RobotError
from robot.libraries import STDLIBS
from robot.utils.text import split_args_from_name_or_path
from robotcode.core.concurrent import RLock, run_as_task
from robotcode.core.documents_manager import DocumentsManager
from robotcode.core.event import event
from robotcode.core.filewatcher import FileWatcherEntry, FileWatcherManagerBase, FileWatcherManagerDummy
from robotcode.core.language import language_id
from robotcode.core.lsp.types import (
    Diagnostic,
    DiagnosticRelatedInformation,
    DiagnosticSeverity,
    DocumentUri,
    FileChangeType,
    FileEvent,
    Location,
    Range,
)
from robotcode.core.text_document import TextDocument
from robotcode.core.uri import Uri
from robotcode.core.utils.caching import SimpleLRUCache
from robotcode.core.utils.glob_path import Pattern
from robotcode.core.utils.logging import LoggingDescriptor
from robotcode.core.utils.path import (
    DiskInfo,
    disk_info_from_stat,
    normalized_path,
    path_is_relative_to,
    probe_disk_info,
)

from ..__version__ import __version__
from ..language_definitions import ROBOT_LANGUAGE_IDS
from ..utils import RF_VERSION
from ..utils.robot_path import ImportNotFoundError, find_file_ex
from ..utils.stubs import Languages
from ..utils.variables import contains_variable, environment_value_hash
from .data_cache import CACHE_DIR_NAME, CacheSection, build_cache_dir
from .data_cache import SqliteDataCache as DefaultDataCache
from .entities import (
    CommandLineVariableDefinition,
    Import,
    LibraryImport,
    PythonEvaluation,
    ResourceImport,
    VariableDefinition,
    VariablesImport,
)
from .errors import Error as DiagnosticError
from .library_doc import (
    ROBOT_LIBRARY_PACKAGE,
    CompleteResult,
    Error,
    LibraryDoc,
    ModuleSpec,
    ResourceDoc,
    VariablesDoc,
    complete_library_import,
    complete_resource_import,
    complete_variables_import,
    find_file,
    find_library,
    find_variables,
    get_library_doc,
    get_model_doc,
    get_module_spec,
    get_variables_doc,
    is_library_by_path,
    is_variables_by_path,
    python_evaluation_for,
    replace_variables_scalar,
    resolve_args,
    resolve_variable,
)

if TYPE_CHECKING:
    from .document_cache_helper import DocumentsCacheHelper
    from .namespace import Namespace


RESOURCE_EXTENSIONS = (
    {".resource", ".robot", ".txt", ".tsv", ".rst", ".rest", ".json", ".rsrc"}
    if RF_VERSION >= (6, 1)
    else {".resource", ".robot", ".txt", ".tsv", ".rst", ".rest"}
)
if RF_VERSION >= (7, 5):
    RESOURCE_EXTENSIONS |= {".md", ".markdown"}
REST_EXTENSIONS = (".rst", ".rest")


DEFAULT_LOAD_LIBRARY_TIMEOUT: int = 10
ENV_LOAD_LIBRARY_TIMEOUT_VAR = "ROBOTCODE_LOAD_LIBRARY_TIMEOUT"
COMPLETE_LIBRARY_IMPORT_TIMEOUT = COMPLETE_RESOURCE_IMPORT_TIMEOUT = COMPLETE_VARIABLES_IMPORT_TIMEOUT = 5
# waiting on a pipe takes the timeout in milliseconds as a C int on POSIX
MAX_LOAD_WAIT_SECONDS = 2_000_000


class LoadTimeoutError(RuntimeError):
    """Loading a library or variable file took longer than the load library timeout."""


class LoadExitError(RuntimeError):
    """The import of a library or variable file ended before it finished, e.g. through sys.exit()."""


def _run_import_worker(connection: Connection, func: Callable[..., Any], func_args: Tuple[Any, ...]) -> None:
    """Process target of `ImportsManager._run_in_subprocess`: sends `(ok, value)` back to the parent."""
    try:
        result: Tuple[bool, Any] = (True, func(*func_args))
    except Exception as e:
        # a SystemExit ends only the worker, the parent reports its exit code
        result = (False, e)

    connection.send(result)
    connection.close()


def _end_process(process: mp.process.BaseProcess) -> None:
    if process.pid is None:
        return

    if process.is_alive():
        process.terminate()
        process.join(1)
        if process.is_alive():
            process.kill()

    process.join()


@dataclass(frozen=True, slots=True)
class _LibrariesEntryKey:
    name: str
    args: Tuple[Any, ...]


# arguments of variable files from robot.toml or the command line are configuration, not data of a file the
# analysis reads, and resolve as before
_CONFIGURATION = PythonEvaluation(allowed=True, setting=True)


class _ImportEntry(ABC):
    def __init__(self, parent: "ImportsManager") -> None:
        self.parent = parent
        self.references: weakref.WeakSet[Any] = weakref.WeakSet()
        self.file_watchers: List[FileWatcherEntry] = []
        self._lock = RLock(default_timeout=120, name="ImportEntryLock")

    def _remove_file_watcher(self) -> None:
        if self.file_watchers:
            for watcher in self.file_watchers:
                try:
                    self.parent.file_watcher_manager.remove_file_watcher_entry(watcher)
                except RuntimeError:
                    pass
            self.file_watchers.clear()

    @abstractmethod
    def check_file_changed(self, changes: List[FileEvent]) -> Optional[FileChangeType]: ...

    @final
    def invalidate(self) -> None:
        with self._lock:
            self._invalidate()

    @abstractmethod
    def _invalidate(self) -> None: ...

    @abstractmethod
    def _update(self) -> None: ...

    @abstractmethod
    def is_valid(self) -> bool: ...


class _LibrariesEntry(_ImportEntry):
    def __init__(
        self,
        parent: "ImportsManager",
        name: str,
        args: Tuple[Any, ...],
        import_name: str,
        resolved_args: Tuple[Any, ...],
        working_dir: str,
        base_dir: str,
        variables: Optional[Dict[str, Any]] = None,
        ignore_reference: bool = False,
        python_evaluation: PythonEvaluation = PythonEvaluation(),
    ) -> None:
        super().__init__(parent)
        self.name = name
        self.args = args
        # the module or file the name refers to, and the arguments with their variables replaced
        self.import_name = import_name
        self.resolved_args = resolved_args
        self.working_dir = working_dir
        self.base_dir = base_dir
        self.variables = variables
        self.python_evaluation = python_evaluation
        self._lib_doc: Optional[LibraryDoc] = None
        self._meta: Optional[LibraryMetaData] = None
        self.ignore_reference = ignore_reference

    def __repr__(self) -> str:
        return (
            f"{type(self).__qualname__}(name={self.name!r}, "
            f"args={self.args!r}, file_watchers={self.file_watchers!r}, id={id(self)!r}"
        )

    def check_file_changed(self, changes: List[FileEvent]) -> Optional[FileChangeType]:
        with self._lock:
            if self._lib_doc is None:
                return None

            for change in changes:
                uri = Uri(change.uri)
                if uri.scheme != "file":
                    continue

                path = uri.to_path()
                if self._lib_doc is not None and (
                    (
                        self._lib_doc.module_spec is not None
                        and self._lib_doc.module_spec.submodule_search_locations is not None
                        and any(
                            path_is_relative_to(path, normalized_path(Path(e)))
                            for e in self._lib_doc.module_spec.submodule_search_locations
                        )
                    )
                    or (
                        self._lib_doc.module_spec is not None
                        and self._lib_doc.module_spec.origin is not None
                        and path_is_relative_to(path, Path(self._lib_doc.module_spec.origin).parent)
                    )
                    or (self._lib_doc.source and path_is_relative_to(path, Path(self._lib_doc.source).parent))
                    or (
                        self._lib_doc.module_spec is None
                        and not self._lib_doc.source
                        and self._lib_doc.python_path
                        and any(path_is_relative_to(path, normalized_path(Path(e))) for e in self._lib_doc.python_path)
                    )
                ):
                    self._invalidate()

                    return change.type

            return None

    @property
    def meta(self) -> Optional["LibraryMetaData"]:
        return self._meta

    def _update(self) -> None:
        self._lib_doc, self._meta = self.parent._get_library_libdoc(
            self.name,
            self.args,
            self.import_name,
            self.resolved_args,
            self.working_dir,
            self.base_dir,
            self.variables,
            self.python_evaluation,
        )

        source_or_origin = (
            self._lib_doc.source
            if self._lib_doc.source is not None
            else self._lib_doc.module_spec.origin
            if self._lib_doc.module_spec is not None
            else None
        )

        # we are a module, so add the module path into file watchers
        if self._lib_doc.module_spec is not None and self._lib_doc.module_spec.submodule_search_locations is not None:
            self.file_watchers.append(
                self.parent.file_watcher_manager.add_file_watchers(
                    self.parent.did_change_watched_files,
                    [
                        str(normalized_path(Path(location)).joinpath("**"))
                        for location in self._lib_doc.module_spec.submodule_search_locations
                    ],
                )
            )

            if source_or_origin is not None and Path(source_or_origin).parent in [
                normalized_path(Path(loc)) for loc in self._lib_doc.module_spec.submodule_search_locations
            ]:
                return

        # we are a file, so put the parent path to filewatchers
        if source_or_origin is not None:
            self.file_watchers.append(
                self.parent.file_watcher_manager.add_file_watchers(
                    self.parent.did_change_watched_files,
                    [str(Path(source_or_origin).parent.joinpath("**"))],
                )
            )

            return

        # we are not found, so put the pythonpath to filewatchers
        if self._lib_doc.python_path is not None:
            self.file_watchers.append(
                self.parent.file_watcher_manager.add_file_watchers(
                    self.parent.did_change_watched_files,
                    [str(Path(s).joinpath("**")) for s in self._lib_doc.python_path],
                )
            )

    def _invalidate(self) -> None:
        if self._lib_doc is None and len(self.file_watchers) == 0:
            return

        self._remove_file_watcher()
        self._lib_doc = None
        self._meta = None

    def is_valid(self) -> bool:
        with self._lock:
            return self._lib_doc is not None

    def get_libdoc_with_meta(self) -> Tuple[LibraryDoc, Optional["LibraryMetaData"]]:
        """Return the LibraryDoc together with the meta of the state it was built from.

        Doc and meta are taken under the entry lock so they always belong to
        the same state — reading ``get_libdoc()`` and ``meta`` separately can
        interleave with an invalidation and pair a doc with a newer meta.
        """
        with self._lock:
            if self._lib_doc is None:
                self._update()

            assert self._lib_doc is not None

            return self._lib_doc, self._meta

    def get_libdoc(self) -> LibraryDoc:
        return self.get_libdoc_with_meta()[0]


@dataclass(frozen=True, slots=True)
class _ResourcesEntryKey:
    name: str


class _ResourcesEntry(_ImportEntry):
    def __init__(
        self,
        name: str,
        parent: "ImportsManager",
        source_path: Path,
    ) -> None:
        super().__init__(parent)
        self.name = name
        self.source_path = source_path
        self._document: Optional[TextDocument] = None
        self._lib_doc: Optional[ResourceDoc] = None
        self._meta: Optional[RobotFileMeta] = None

    def __repr__(self) -> str:
        return f"{type(self).__qualname__}(name={self.name!r}, file_watchers={self.file_watchers!r}, id={id(self)!r}"

    def check_file_changed(self, changes: List[FileEvent]) -> Optional[FileChangeType]:
        with self._lock:
            if self._document is None:
                return None

            for change in changes:
                uri = Uri(change.uri)
                if uri.scheme != "file":
                    continue

                path = uri.to_path()
                try:
                    is_same = path.samefile(self._document.uri.to_path())
                except OSError:
                    is_same = not self._document.uri.to_path().exists()
                if is_same:
                    self._invalidate()

                    return change.type

            return None

    @property
    def meta(self) -> Optional["RobotFileMeta"]:
        return self._meta

    def _update(self) -> None:
        self.parent._logger.debug(
            lambda: f"Load resource {self.name} from source {self.source_path}", context_name="import"
        )

        extension = self.source_path.suffix
        if extension.lower() not in RESOURCE_EXTENSIONS:
            raise ImportError(
                f"Invalid resource file extension '{extension}'. "
                f"Supported extensions are {', '.join(repr(s) for s in RESOURCE_EXTENSIONS)}."
            )

        self._document = self.parent.documents_manager.get_or_open_document(self.source_path)
        # Bind the meta to the document's disk state instead of a fresh stat, so
        # it describes exactly the content this entry's ResourceDoc is built
        # from. A dirty/editor-open document yields no meta — its state must
        # never be persisted.
        self._meta = RobotFileMeta.from_document(self._document)

        if self._document._version is None:
            self.file_watchers.append(
                self.parent.file_watcher_manager.add_file_watchers(
                    self.parent.did_change_watched_files,
                    [str(self._document.uri.to_path())],
                )
            )

    def _invalidate(self) -> None:
        if self._document is None and len(self.file_watchers) == 0:
            return

        self._remove_file_watcher()

        self._document = None
        self._lib_doc = None
        self._meta = None

    def is_valid(self) -> bool:
        with self._lock:
            return self._document is not None

    def get_document(self) -> TextDocument:
        with self._lock:
            self._get_document()

        assert self._document is not None

        return self._document

    def _get_document(self) -> TextDocument:
        if self._document is None:
            self._update()

        assert self._document is not None

        return self._document

    def get_namespace(self) -> "Namespace":
        with self._lock:
            return self._get_namespace()

    def _get_namespace(self) -> "Namespace":
        return self.parent.get_namespace_for_resource(self._get_document())

    def get_resource_doc_with_meta(self) -> Tuple[ResourceDoc, Optional["RobotFileMeta"]]:
        """Return the ResourceDoc together with the meta of the content it was built from.

        Doc and meta are taken under the entry lock so they always belong to
        the same state — reading ``get_libdoc()`` and ``meta`` separately can
        interleave with an invalidation and pair a doc with a newer meta.
        """
        with self._lock:
            if self._lib_doc is None:
                self._lib_doc = self.parent.get_resource_doc_from_document(self._get_document())

            return self._lib_doc, self._meta

    def get_libdoc(self) -> ResourceDoc:
        return self.get_resource_doc_with_meta()[0]


@dataclass(frozen=True, slots=True)
class _VariablesEntryKey:
    name: str
    args: Tuple[Any, ...]


class _VariablesEntry(_ImportEntry):
    def __init__(
        self,
        name: str,
        args: Tuple[Any, ...],
        import_name: str,
        resolved_args: Tuple[Any, ...],
        working_dir: str,
        base_dir: str,
        parent: "ImportsManager",
        variables: Optional[Dict[str, Any]] = None,
        resolve_command_line_vars: bool = True,
        python_evaluation: PythonEvaluation = PythonEvaluation(),
    ) -> None:
        super().__init__(parent)
        self.name = name
        self.args = args
        # the module or file the name refers to, and the arguments with their variables replaced
        self.import_name = import_name
        self.resolved_args = resolved_args
        self.working_dir = working_dir
        self.base_dir = base_dir
        self.variables = variables
        self.resolve_command_line_vars = resolve_command_line_vars
        self.python_evaluation = python_evaluation
        self._lib_doc: Optional[VariablesDoc] = None
        self._meta: Optional[LibraryMetaData] = None

    def __repr__(self) -> str:
        return (
            f"{type(self).__qualname__}(name={self.name!r}, "
            f"args={self.args!r}, file_watchers={self.file_watchers!r}, id={id(self)!r}"
        )

    def check_file_changed(self, changes: List[FileEvent]) -> Optional[FileChangeType]:
        with self._lock:
            if self._lib_doc is None:
                return None

            for change in changes:
                uri = Uri(change.uri)
                if uri.scheme != "file":
                    continue

                path = uri.to_path()
                if self._lib_doc.source:
                    try:
                        is_same = path.samefile(Path(self._lib_doc.source))
                    except OSError:
                        is_same = not Path(self._lib_doc.source).exists()
                    if is_same:
                        self._invalidate()

                        return change.type

            return None

    @property
    def meta(self) -> Optional["LibraryMetaData"]:
        return self._meta

    def _update(self) -> None:
        self._lib_doc, self._meta = self.parent._get_variables_libdoc(
            self.name,
            self.args,
            self.import_name,
            self.resolved_args,
            self.working_dir,
            self.base_dir,
            self.variables,
            self.resolve_command_line_vars,
            self.python_evaluation,
        )

        if self._lib_doc is not None and self._lib_doc.source:
            self.file_watchers.append(
                self.parent.file_watcher_manager.add_file_watchers(
                    self.parent.did_change_watched_files,
                    [str(self._lib_doc.source)],
                )
            )

    def _invalidate(self) -> None:
        if self._lib_doc is None and len(self.file_watchers) == 0:
            return

        self._remove_file_watcher()

        self._lib_doc = None
        self._meta = None

    def is_valid(self) -> bool:
        with self._lock:
            return self._lib_doc is not None

    def get_libdoc_with_meta(self) -> Tuple[VariablesDoc, Optional["LibraryMetaData"]]:
        """Return the VariablesDoc together with the meta of the state it was built from.

        Doc and meta are taken under the entry lock so they always belong to
        the same state (see ``_LibrariesEntry.get_libdoc_with_meta``).
        """
        with self._lock:
            if self._lib_doc is None:
                self._update()

            assert self._lib_doc is not None

            return self._lib_doc, self._meta

    def get_libdoc(self) -> VariablesDoc:
        return self.get_libdoc_with_meta()[0]


def _model_doc_cache_key(source: str, suite_model: bool) -> str:
    """The key of a model doc: a doc built from a suite model has its own, see `get_libdoc_from_model`."""
    return f"{source}\nsuite" if suite_model else source


def model_doc_cache_source(entry_name: str) -> str:
    """The source of a model doc entry in the disk cache, see `_model_doc_cache_key`."""
    return entry_name.split("\n", 1)[0]


@dataclass(slots=True)
class LibraryMetaData:
    name: Optional[str]
    member_name: Optional[str]
    origin: Optional[str]
    submodule_search_locations: Optional[List[str]]
    by_path: bool

    file_infos: Optional[Dict[str, DiskInfo]] = None

    # not compared: a failed load of the same file must not make a stored namespace look outdated;
    # the cache reads check it explicitly
    has_errors: bool = field(default=False, compare=False)

    @property
    def cache_key(self) -> str:
        if self.by_path:
            if self.origin is not None:
                return self.origin
        else:
            if self.name is not None:
                return self.name + (f".{self.member_name}" if self.member_name else "")

        raise ValueError("Cannot determine cache key.")

    def cache_key_for_args(self, args: Tuple[Any, ...]) -> str:
        # the documentation can depend on the import arguments, so each argument set gets its own entry
        return f"{self.cache_key}\n{args!r}" if args else self.cache_key

    @property
    def trusted(self) -> bool:
        return self.file_infos is None or all(info.trusted for info in self.file_infos.values())


def _stat_library_file(path: str) -> os.stat_result:
    # Follow symlinks so target changes behind an unchanged link are detected
    # (editable installs); for a broken link fall back to the link's own state
    # so a single dangling .py file doesn't make the whole library uncacheable.
    try:
        return os.stat(path)
    except OSError:
        return os.stat(path, follow_symlinks=False)


def _collect_library_file_infos(
    origin: Optional[str],
    submodule_search_locations: Optional[List[str]],
) -> Optional[Dict[str, DiskInfo]]:
    """Collect DiskInfo snapshots from origin and submodule_search_locations."""
    file_infos: Dict[str, DiskInfo] = {}

    # one capture moment for the whole collection, so all snapshots share the
    # same racy-mtime reference point
    now_ns = time.time_ns()

    if origin is not None:
        file_infos[origin] = disk_info_from_stat(_stat_library_file(origin), now_ns)

    if submodule_search_locations:
        for loc in submodule_search_locations:
            for dirpath, _dirnames, filenames in os.walk(loc):
                for filename in filenames:
                    if filename.endswith(".py"):
                        filepath = os.path.join(dirpath, filename)
                        file_infos[filepath] = disk_info_from_stat(_stat_library_file(filepath), now_ns)

    return file_infos or None


def _matches_any_pattern(
    patterns: List[Pattern],
    name: Optional[str],
    origin: Optional[str],
) -> bool:
    return any(
        (p.matches(name) if name is not None else False) or (p.matches(origin) if origin is not None else False)
        for p in patterns
    )


@dataclass(slots=True)
class RobotFileMeta:
    source: str
    info: DiskInfo
    # the language settings the file was parsed with; only the cached docs of files carry them
    languages: Any = None

    @property
    def trusted(self) -> bool:
        return self.info.trusted

    @classmethod
    def from_document(cls, document: TextDocument) -> Optional["RobotFileMeta"]:
        """Meta describing exactly the disk state the document's text was read from.

        ``None`` when the document has no disk info, i.e. its text is not known
        to match any on-disk state (editor buffer, read race).
        """
        info = document.disk_info
        if info is None:
            return None
        return cls(str(normalized_path(document.uri.to_path())), info)


def _languages_fingerprint(languages: Optional[Languages]) -> Any:
    """What the parsing of a Robot Framework file takes from the language settings, comparable and picklable."""
    if languages is None:
        return None
    return (
        tuple(sorted(languages.bdd_prefixes)),
        tuple(sorted(languages.headers.items())),
        tuple(sorted(languages.settings.items())),
        tuple(sorted(languages.true_strings)),
        tuple(sorted(languages.false_strings)),
    )


def _has_cache_key(meta: LibraryMetaData, cache_key: str) -> bool:
    try:
        return meta.cache_key == cache_key
    except ValueError:
        return False


@dataclass(slots=True)
class NamespaceMetaData:
    """Lightweight metadata for fast cache freshness checks.

    Stored alongside NamespaceData in the disk cache. Checked before
    loading the full NamespaceData pickle to avoid unnecessary I/O.
    """

    source: str
    source_info: DiskInfo
    config_fingerprint: Any
    dependency_fingerprints: Dict[str, Any] = field(default_factory=dict)
    semantic_model_enabled: bool = False
    # the environment variables the analysis read: whether each one checked without a default value was set, and the
    # hash of each one whose value it used (see environment_value_hash)
    environment_set: Dict[str, bool] = field(default_factory=dict)
    environment_values: Dict[str, Optional[str]] = field(default_factory=dict)


class ImportsManager:
    _logger = LoggingDescriptor()

    # Seconds that changes of resource documents are gathered before their importers are analyzed again.
    _resource_document_changed_timer_interval: float = 1

    def __init__(
        self,
        documents_manager: DocumentsManager,
        file_watcher_manager: Optional[FileWatcherManagerBase],
        document_cache_helper: "DocumentsCacheHelper",
        root_folder: Path,
        variables: Dict[str, str],
        variable_files: List[str],
        environment: Optional[Dict[str, str]],
        ignored_libraries: List[str],
        ignored_variables: List[str],
        ignore_arguments_for_library: List[str],
        global_library_search_order: List[str],
        cache_base_path: Optional[Path],
        load_library_timeout: Optional[int] = None,
        python_evaluation: bool = False,
    ) -> None:
        super().__init__()

        # the setting; a comment at a name, an argument or a definition decides there
        self.python_evaluation = PythonEvaluation(python_evaluation, python_evaluation)

        self.documents_manager = documents_manager
        self.documents_manager.did_create_uri.add(self._on_possible_imports_modified)
        self.documents_manager.did_change.add(self._on_possible_resource_document_modified)

        self.file_watcher_manager: FileWatcherManagerBase = (
            file_watcher_manager if file_watcher_manager is not None else FileWatcherManagerDummy()
        )

        self.document_cache_helper = document_cache_helper

        self.root_folder = root_folder

        if cache_base_path is None:
            cache_base_path = root_folder

        self._logger.trace(lambda: f"use {cache_base_path} as base for caching")

        self.cache_path = cache_base_path / CACHE_DIR_NAME
        self.data_cache = DefaultDataCache(
            build_cache_dir(cache_base_path),
            app_version=__version__,
        )
        weakref.finalize(self, DefaultDataCache.close, self.data_cache)

        self.cmd_variables = variables
        self.cmd_variable_files = variable_files

        self.ignored_libraries_patters = [Pattern(s) for s in ignored_libraries]
        self.ignored_variables_patters = [Pattern(s) for s in ignored_variables]
        self.ignore_arguments_for_library_patters = [Pattern(s) for s in ignore_arguments_for_library]

        self.global_library_search_order = global_library_search_order

        self._libaries_lock = RLock(default_timeout=120, name="ImportsManager._libaries_lock")
        self._libaries: Dict[_LibrariesEntryKey, _LibrariesEntry] = {}
        self._resources_lock = RLock(default_timeout=120, name="ImportsManager._resources_lock")
        self._resources: Dict[_ResourcesEntryKey, _ResourcesEntry] = {}
        self._variables_lock = RLock(default_timeout=120, name="ImportsManager._variables_lock")
        self._variables: Dict[_VariablesEntryKey, _VariablesEntry] = {}
        self.file_watchers: List[FileWatcherEntry] = []
        self._command_line_variables: Optional[List[VariableDefinition]] = None
        self._command_line_variables_lock = RLock(
            default_timeout=120, name="ImportsManager._command_line_variables_lock"
        )
        self._resolvable_command_line_variables: Optional[Dict[str, Any]] = None
        self._resolvable_command_line_variables_lock = RLock(
            default_timeout=120, name="ImportsManager._resolvable_command_line_variables_lock"
        )

        self._environment = dict(os.environ)
        if environment:
            self._environment.update(environment)

        self._languages_fingerprint = _languages_fingerprint(
            self.document_cache_helper.get_languages_for_document(Uri.from_path(self.root_folder))
        )

        self._config_fingerprint: Any = (
            tuple(sorted(self.cmd_variables.items())),
            tuple(self.cmd_variable_files),
            tuple(self.global_library_search_order),
            self._languages_fingerprint,
            self.python_evaluation,
        )

        self._library_files_cache = SimpleLRUCache(2048)
        self._resource_files_cache = SimpleLRUCache(2048)
        self._variables_files_cache = SimpleLRUCache(2048)
        self._module_spec_cache: Dict[str, ModuleSpec] = {}

        self._executor_lock = RLock(default_timeout=120, name="ImportsManager._executor_lock")
        self._executor: Optional[ProcessPoolExecutor] = None

        self._resource_document_changed_timer_lock = RLock(
            default_timeout=120, name="ImportsManager._resource_document_changed_timer_lock"
        )
        self._resource_document_changed_timer: Optional[threading.Timer] = None
        self._resource_document_changed_documents: Set[TextDocument] = set()

        self._resource_libdoc_cache: "weakref.WeakKeyDictionary[ast.AST, Dict[str, ResourceDoc]]" = (
            weakref.WeakKeyDictionary()
        )
        # the doc of each file with the disk state it was read at: while the file keeps that state, analyzing it
        # again gets the same doc instead of a new copy from the disk cache
        self._model_docs_by_source: Dict[str, Tuple[RobotFileMeta, ResourceDoc]] = {}

        self._diagnostics: List[Diagnostic] = []

        # precedence: explicit config (arg) > environment variable > default
        if load_library_timeout is None:
            env_value = os.environ.get(ENV_LOAD_LIBRARY_TIMEOUT_VAR)
            if env_value is not None:
                try:
                    load_library_timeout = int(env_value)
                except ValueError:
                    self._logger.warning(
                        lambda: (
                            "Invalid value for "
                            f"{ENV_LOAD_LIBRARY_TIMEOUT_VAR}={env_value!r}, using default "
                            f"{DEFAULT_LOAD_LIBRARY_TIMEOUT}"
                        ),
                        context_name="imports",
                    )
                    load_library_timeout = DEFAULT_LOAD_LIBRARY_TIMEOUT
            else:
                load_library_timeout = DEFAULT_LOAD_LIBRARY_TIMEOUT

        # enforce sane lower bound
        if load_library_timeout <= 0:
            self._logger.warning(
                lambda: (
                    "Configured load_library_timeout "
                    f"{load_library_timeout} is not > 0, fallback to {DEFAULT_LOAD_LIBRARY_TIMEOUT}"
                ),
                context_name="imports",
            )
            load_library_timeout = DEFAULT_LOAD_LIBRARY_TIMEOUT

        self.load_library_timeout = load_library_timeout

        self._logger.trace(
            lambda: f"Using load_library_timeout={self.load_library_timeout}s",
            context_name="imports",
        )

    @staticmethod
    def _shutdown_executor(executor: ProcessPoolExecutor) -> None:
        try:
            executor.shutdown(wait=False)
        except RuntimeError:
            pass

    @property
    def diagnostics(self) -> List[Diagnostic]:
        self.get_command_line_variables()

        return self._diagnostics

    @property
    def environment(self) -> Mapping[str, str]:
        return self._environment

    @property
    def config_fingerprint(self) -> Any:
        """Cached configuration snapshot.

        Computed once at init from cmd_variables, cmd_variable_files,
        global_library_search_order and the language settings. Changes are
        detected via direct ``==`` comparison. Environment variables are
        not part of it: each namespace keeps the ones its analysis read.
        """
        return self._config_fingerprint

    @staticmethod
    def _is_dependency_meta_trusted(value: Any) -> bool:
        # fail closed: a meta type this dispatch does not know must never be
        # persisted — silently treating it as trusted is the exact failure
        # class the freshness system exists to prevent
        return isinstance(value, (RobotFileMeta, LibraryMetaData)) and value.trusted

    def build_namespace_meta(
        self,
        source: str,
        namespace: "Namespace",
        disk_info: DiskInfo,
        *,
        semantic_model_enabled: bool = False,
    ) -> Optional[NamespaceMetaData]:
        """Build a NamespaceMetaData for the given namespace and its dependencies.

        ``disk_info`` must be the snapshot of the content the namespace was
        built from; the dependency fingerprints are the metas recorded during
        import resolution. Returns ``None`` when any of that state is missing
        or untrusted — such a namespace must not be persisted, because its
        fingerprints could describe newer file states than the analyzed
        content and would validate as fresh forever.

        A namespace with failed imports is not persisted either: the validation
        cannot tell that a missing file appeared since, or that a library that
        failed to load would load now, and the cached diagnostics would keep
        reporting the old error.
        """
        if not disk_info.trusted:
            return None

        if namespace.failed_imports:
            return None

        dependency_metas = namespace.dependency_metas
        if dependency_metas is None:
            return None

        for value in dependency_metas.values():
            if value is None or not self._is_dependency_meta_trusted(value):
                return None

        return NamespaceMetaData(
            source=source,
            source_info=disk_info,
            config_fingerprint=self.config_fingerprint,
            dependency_fingerprints=dict(dependency_metas),
            semantic_model_enabled=semantic_model_enabled,
            environment_set=dict(namespace.environment_set),
            environment_values=dict(namespace.environment_values),
        )

    def validate_namespace_meta(self, meta: NamespaceMetaData, source_disk_info: Optional[DiskInfo]) -> bool:
        """Check whether a cached NamespaceMetaData is fresh for the given content.

        Performs a 2-level validation:
        Level 1 (fast): source_disk_info, config_fingerprint, the environment variables the analysis read
        Level 2 (dependency check): each dependency fingerprint

        Validation is against the *effective* content: the source is compared
        to the snapshot of the document the namespace would represent, and
        resource dependencies are checked document-first — a dirty editor
        buffer fails validation so the namespace is rebuilt against the buffer
        instead of being served from disk state.
        """
        source = meta.source

        # Level 1: fast checks
        if source_disk_info is None:
            self._logger.debug(
                lambda: f"Cache miss for {source}: source has no trustworthy disk state",
                context_name="cache",
            )
            return False

        if meta.source_info != source_disk_info:
            self._logger.debug(
                lambda: (
                    f"Cache miss for {source}: source changed (cached={meta.source_info}, current={source_disk_info})"
                ),
                context_name="cache",
            )
            return False

        if meta.config_fingerprint != self.config_fingerprint:
            self._logger.debug(
                lambda: f"Cache miss for {source}: config fingerprint changed",
                context_name="cache",
            )
            return False

        # the analysis reads os.environ itself, so it does not matter where a variable was set
        for env_name, was_set in meta.environment_set.items():
            if (os.environ.get(env_name) is not None) != was_set:
                name = env_name
                self._logger.debug(
                    lambda: f"Cache miss for {source}: environment variable {name!r} was set or unset",
                    context_name="cache",
                )
                return False

        for env_name, value_hash in meta.environment_values.items():
            if environment_value_hash(os.environ.get(env_name)) != value_hash:
                name = env_name
                self._logger.debug(
                    lambda: f"Cache miss for {source}: environment variable {name!r} changed",
                    context_name="cache",
                )
                return False

        # Level 2: dependency checks — direct comparison, no hashing
        for key, saved_value in meta.dependency_fingerprints.items():
            if key.startswith("lib:"):
                # the cache key of the library's meta: its file, or its module name
                lib_name = key[4:]
                try:
                    lib_meta = self.get_cached_library_meta(lib_name)
                    if lib_meta is None:
                        lib_meta, _, _ = self.get_library_meta(lib_name)
                    if lib_meta is None or lib_meta != saved_value:
                        self._logger.debug(
                            lambda: (
                                f"Cache miss for {source}: library {lib_name!r} changed"
                                f" (found={'yes' if lib_meta is not None else 'no'})"
                            ),
                            context_name="cache",
                        )
                        return False
                except (SystemExit, KeyboardInterrupt):
                    raise
                except BaseException as e:
                    ex = e
                    self._logger.debug(
                        lambda: f"Cache miss for {source}: error checking library {lib_name!r}: {ex}",
                        context_name="cache",
                    )
                    return False
            elif key.startswith("res:"):
                res_source = key[4:]
                try:
                    # Document-first: an open document is the effective content
                    # of this dependency. A dirty buffer (no disk snapshot)
                    # must fail validation so dependents are rebuilt against
                    # the buffer instead of being served from cached disk
                    # state. Only unopened resources are probed on disk.
                    res_document = self.documents_manager.get(Uri.from_path(res_source).normalized())
                    if res_document is not None:
                        res_meta = RobotFileMeta.from_document(res_document)
                    else:
                        res_meta = self.get_resource_meta(res_source)
                    if res_meta is None or res_meta != saved_value:
                        self._logger.debug(
                            lambda: (
                                f"Cache miss for {source}: resource {res_source!r} changed"
                                f" (found={'yes' if res_meta is not None else 'no'})"
                            ),
                            context_name="cache",
                        )
                        return False
                except (SystemExit, KeyboardInterrupt):
                    raise
                except BaseException as e:
                    ex = e
                    self._logger.debug(
                        lambda: f"Cache miss for {source}: error checking resource {res_source!r}: {ex}",
                        context_name="cache",
                    )
                    return False
            elif key.startswith("var:"):
                # the cache key of the variable file's meta: its file, or its module name
                var_name = key[4:]
                try:
                    var_meta = self.get_cached_variables_meta(var_name)
                    if var_meta is None:
                        var_meta, _ = self.get_variables_meta(var_name)
                    if var_meta is None or var_meta != saved_value:
                        self._logger.debug(
                            lambda: (
                                f"Cache miss for {source}: variables {var_name!r} changed"
                                f" (found={'yes' if var_meta is not None else 'no'})"
                            ),
                            context_name="cache",
                        )
                        return False
                except (SystemExit, KeyboardInterrupt):
                    raise
                except BaseException as e:
                    ex = e
                    self._logger.debug(
                        lambda: f"Cache miss for {source}: error checking variables {var_name!r}: {ex}",
                        context_name="cache",
                    )
                    return False

        return True

    def get_namespace_for_resource(self, document: TextDocument) -> "Namespace":
        return self.document_cache_helper.get_resource_namespace(document)

    def get_resource_doc_from_document(self, document: TextDocument) -> ResourceDoc:
        source = str(document.uri.to_path())

        # Capture the meta before parsing, so it can only be older than the
        # parsed content, never newer (stale metas cause a harmless cache
        # miss, newer ones would poison the cache).
        meta = RobotFileMeta.from_document(document)

        if meta is not None and meta.trusted:
            cached = self._get_model_doc_cached(source, meta)
            if cached is not None:
                return cached

        model = self.document_cache_helper.get_resource_model(document)

        # The document may have been re-read from disk while parsing; in that
        # case the model does not necessarily belong to the captured meta.
        if meta is not None and document.disk_info != meta.info:
            meta = None

        return self.get_libdoc_from_model(model, source, meta)

    def clear_cache(self) -> None:
        self._model_docs_by_source.clear()
        count = self.data_cache.clear_all()
        self._logger.debug(lambda: f"Cleared {count} cache entries from {self.cache_path}")

    def remove_cached_resource_docs(self, sources: List[str]) -> None:
        """Remove the docs of deleted files from the analysis cache and from memory.

        ``sources`` are normalized paths, as the entries of the cache name them.
        """
        keys = [_model_doc_cache_key(source, suite_model) for source in sources for suite_model in (False, True)]
        for key in keys:
            self._model_docs_by_source.pop(key, None)
        self.data_cache.remove_entries(CacheSection.RESOURCE, keys)

    @_logger.call
    def get_command_line_variables(self) -> List[VariableDefinition]:
        with self._command_line_variables_lock:
            if self._command_line_variables is None:
                command_line_vars: List[VariableDefinition] = []

                command_line_vars += [
                    CommandLineVariableDefinition(
                        0,
                        0,
                        0,
                        0,
                        "",
                        f"${{{k}}}",
                        None,
                        has_value=True,
                        value=v,
                    )
                    for k, v in self.cmd_variables.items()
                ]

                for variable_file in self.cmd_variable_files:
                    name, args = split_args_from_name_or_path(str(variable_file))
                    try:
                        lib_doc = self.get_libdoc_for_variables_import(
                            name.replace("\\", "\\\\"),
                            tuple(args),
                            str(self.root_folder),
                            self,
                            resolve_variables=False,
                            resolve_command_line_vars=False,
                            python_evaluation=_CONFIGURATION,
                        )
                        if lib_doc is not None:
                            command_line_vars += [
                                CommandLineVariableDefinition(
                                    line_no=e.line_no,
                                    col_offset=e.col_offset,
                                    end_line_no=e.end_line_no,
                                    end_col_offset=e.end_col_offset,
                                    source=e.source,
                                    name=e.name,
                                    name_token=e.name_token,
                                    has_value=e.has_value,
                                    resolvable=e.resolvable,
                                    value=e.value,
                                    value_is_native=e.value_is_native,
                                )
                                for e in lib_doc.variables
                            ]

                            if lib_doc.errors:
                                for error in lib_doc.errors:
                                    self._diagnostics.append(
                                        Diagnostic(
                                            Range.zero(),
                                            f"Processing variable file variable file '{name}({', '.join(args)})' failed"
                                            + ("" if error.source is not None else f": {error.message}"),
                                            DiagnosticSeverity.ERROR,
                                            error.type_name,
                                            related_information=(
                                                [
                                                    DiagnosticRelatedInformation(
                                                        Location(
                                                            str(Uri.from_path(os.path.abspath(error.source))),
                                                            Range.from_int_range(
                                                                (error.line_no - 1) if error.line_no is not None else -1
                                                            ),
                                                        ),
                                                        error.message,
                                                    )
                                                ]
                                                if error.source is not None
                                                else None
                                            ),
                                        )
                                    )
                    except RobotError as e:
                        self._diagnostics.append(
                            Diagnostic(
                                Range.zero(),
                                f"Error in command line variable file '{name}({', '.join(args)})': {e}",
                                DiagnosticSeverity.ERROR,
                                (
                                    DiagnosticError.VARIABLES_NOT_FOUND
                                    if isinstance(e, ImportNotFoundError)
                                    else type(e).__name__
                                ),
                            )
                        )
                    except (SystemExit, KeyboardInterrupt):
                        raise
                    except BaseException as e:
                        self._diagnostics.append(
                            Diagnostic(
                                Range.zero(),
                                f"Error in command line variable file '{name}({', '.join(args)})': {e}",
                                DiagnosticSeverity.ERROR,
                                type(e).__name__,
                            )
                        )
                        ex = e
                        self._logger.exception(
                            lambda: f"Error in command line variable file '{name}({', '.join(args)})'",
                            exc_info=ex,
                        )

                self._command_line_variables = command_line_vars

            return self._command_line_variables or []

    def get_resolvable_command_line_variables(self) -> Dict[str, Any]:
        with self._resolvable_command_line_variables_lock:
            if self._resolvable_command_line_variables is None:
                self._resolvable_command_line_variables = {
                    v.name: v.value for v in (self.get_command_line_variables()) if v.has_value
                }

            return self._resolvable_command_line_variables

    @event
    def libraries_changed(sender, libraries: List[LibraryDoc]) -> None: ...

    @event
    def resources_changed(sender, resources: List[LibraryDoc]) -> None: ...

    @event
    def variables_changed(sender, variables: List[LibraryDoc]) -> None: ...

    @event
    def imports_changed(sender, uri: DocumentUri) -> None: ...

    def _on_possible_imports_modified(self, sender: Any, uri: DocumentUri) -> None:
        # Fires on FileChangeType.CREATED — needed so namespaces with previously
        # unresolved imports (file didn't exist yet) get invalidated and re-analyzed.
        self.imports_changed(self, uri)

    @language_id(*ROBOT_LANGUAGE_IDS)
    def _on_possible_resource_document_modified(self, sender: Any, document: TextDocument) -> None:
        run_as_task(self.__on_possible_resource_document_modified, sender, document)

    def __on_possible_resource_document_modified(self, sender: Any, document: TextDocument) -> None:
        with self._resource_document_changed_timer_lock:
            if document in self._resource_document_changed_documents:
                return

            if self._resource_document_changed_timer is not None:
                self._resource_document_changed_timer.cancel()
                self._resource_document_changed_timer = None

            self._resource_document_changed_documents.add(document)

            self._resource_document_changed_timer = threading.Timer(
                self._resource_document_changed_timer_interval, self.__resource_documents_changed
            )
            self._resource_document_changed_timer.start()

    def __resource_documents_changed(self) -> None:
        with self._resource_document_changed_timer_lock:
            self._resource_document_changed_timer = None

            documents = self._resource_document_changed_documents
            self._resource_document_changed_documents = set()

        for document in documents:
            self.__resource_document_changed(document)

    def __resource_document_changed(self, document: TextDocument) -> None:
        resource_changed: List[LibraryDoc] = []

        with self._resources_lock:
            for r_entry in self._resources.values():
                lib_doc: Optional[LibraryDoc] = None
                try:
                    if not r_entry.is_valid():
                        continue

                    uri = r_entry.get_document().uri
                    result = uri == document.uri
                    if result:
                        lib_doc = r_entry.get_libdoc()
                        r_entry.invalidate()

                except (SystemExit, KeyboardInterrupt):
                    raise
                except BaseException:
                    result = True

                if result and lib_doc is not None:
                    resource_changed.append(lib_doc)

        if resource_changed:
            self.resources_changed(self, resource_changed)

    def changed_import_files(self) -> List[str]:
        """The files of the loaded libraries and variable files that changed since they were loaded."""
        with self._libaries_lock:
            entries: List[Union[_LibrariesEntry, _VariablesEntry]] = list(self._libaries.values())
        with self._variables_lock:
            entries.extend(self._variables.values())

        result: List[str] = []
        for entry in entries:
            meta = entry.meta
            if meta is None or not meta.file_infos:
                continue
            for path, info in meta.file_infos.items():
                if path not in result and probe_disk_info(path) != info:
                    result.append(path)
        return result

    @_logger.call
    def did_change_watched_files(self, sender: Any, changes: List[FileEvent]) -> None:
        libraries_changed: List[Tuple[_LibrariesEntryKey, FileChangeType, Optional[LibraryDoc]]] = []
        resource_changed: List[Tuple[_ResourcesEntryKey, FileChangeType, Optional[LibraryDoc]]] = []
        variables_changed: List[Tuple[_VariablesEntryKey, FileChangeType, Optional[LibraryDoc]]] = []

        lib_doc: Optional[LibraryDoc]

        with self._libaries_lock:
            for l_key, l_entry in self._libaries.items():
                lib_doc = None
                if l_entry.is_valid():
                    lib_doc = l_entry.get_libdoc()
                result = l_entry.check_file_changed(changes)
                if result is not None:
                    libraries_changed.append((l_key, result, lib_doc))

        try:
            with self._resources_lock:
                for r_key, r_entry in self._resources.items():
                    lib_doc = None
                    if r_entry.is_valid():
                        lib_doc = r_entry.get_libdoc()
                    result = r_entry.check_file_changed(changes)
                    if result is not None:
                        resource_changed.append((r_key, result, lib_doc))
        except BaseException as e:
            self._logger.exception(e)
            raise

        with self._variables_lock:
            for v_key, v_entry in self._variables.items():
                lib_doc = None
                if v_entry.is_valid():
                    lib_doc = v_entry.get_libdoc()
                result = v_entry.check_file_changed(changes)
                if result is not None:
                    variables_changed.append((v_key, result, lib_doc))

        if libraries_changed:
            for l, t, _ in libraries_changed:
                if t == FileChangeType.DELETED:
                    self.__remove_library_entry(l, self._libaries[l], True)

            self.libraries_changed(self, [v for (_, _, v) in libraries_changed if v is not None])

        if resource_changed:
            for r, t, _ in resource_changed:
                if t == FileChangeType.DELETED:
                    self.__remove_resource_entry(r, self._resources[r], True)

            self.resources_changed(self, [v for (_, _, v) in resource_changed if v is not None])

        if variables_changed:
            for v, t, _ in variables_changed:
                if t == FileChangeType.DELETED:
                    self.__remove_variables_entry(v, self._variables[v], True)

            self.variables_changed(self, [v for (_, _, v) in variables_changed if v is not None])

    def __remove_library_entry(
        self,
        entry_key: _LibrariesEntryKey,
        entry: _LibrariesEntry,
        now: bool = False,
    ) -> None:
        try:
            if len(entry.references) == 0 or now:
                self._logger.debug(lambda: f"Remove Library Entry {entry_key}")
                with self._libaries_lock:
                    if len(entry.references) == 0 or now:
                        e1 = self._libaries.get(entry_key, None)
                        if e1 == entry:
                            self._libaries.pop(entry_key, None)
                            entry.invalidate()
                self._logger.debug(lambda: f"Library Entry {entry_key} removed")
        finally:
            self._library_files_cache.clear()

    def __remove_resource_entry(
        self,
        entry_key: _ResourcesEntryKey,
        entry: _ResourcesEntry,
        now: bool = False,
    ) -> None:
        try:
            if len(entry.references) == 0 or now:
                self._logger.debug(lambda: f"Remove Resource Entry {entry_key}")
                with self._resources_lock:
                    if len(entry.references) == 0 or now:
                        e1 = self._resources.get(entry_key, None)
                        if e1 == entry:
                            self._resources.pop(entry_key, None)

                            entry.invalidate()
                self._logger.debug(lambda: f"Resource Entry {entry_key} removed")
        finally:
            self._resource_files_cache.clear()

    def __remove_variables_entry(
        self,
        entry_key: _VariablesEntryKey,
        entry: _VariablesEntry,
        now: bool = False,
    ) -> None:
        try:
            if len(entry.references) == 0 or now:
                self._logger.debug(lambda: f"Remove Variables Entry {entry_key}")
                with self._variables_lock:
                    if len(entry.references) == 0 or now:
                        e1 = self._variables.get(entry_key, None)
                        if e1 == entry:
                            self._variables.pop(entry_key, None)
                            entry.invalidate()
                self._logger.debug(lambda: f"Variables Entry {entry_key} removed")
        finally:
            self._variables_files_cache.clear()

    def _get_module_spec_cached(self, module_name: str) -> Optional[ModuleSpec]:
        cached = self._module_spec_cache.get(module_name)
        if cached is not None:
            return cached

        spec = get_module_spec(module_name)
        if spec is not None:
            self._module_spec_cache[module_name] = spec
        return spec

    def get_library_meta(
        self,
        name: str,
        base_dir: str = ".",
        variables: Optional[Dict[str, Optional[Any]]] = None,
        python_evaluation: Optional[PythonEvaluation] = None,
    ) -> Tuple[Optional[LibraryMetaData], str, bool]:
        try:
            import_name = self.find_library(name, base_dir, variables, python_evaluation)
        except (SystemExit, KeyboardInterrupt):
            raise
        except BaseException:
            return None, name, False

        meta, ignore_arguments = self._get_library_meta_of(import_name)
        return meta, import_name, ignore_arguments

    def _get_library_meta_of(self, import_name: str) -> Tuple[Optional[LibraryMetaData], bool]:
        """The meta of the module or file `import_name`, and whether the library's arguments are ignored."""
        ignore_arguments = False
        try:
            result: Optional[LibraryMetaData] = None
            module_spec: Optional[ModuleSpec] = None
            if is_library_by_path(import_name):
                if (p := Path(import_name)).exists():
                    result = LibraryMetaData(
                        p.stem,
                        None,
                        import_name,
                        None,
                        True,
                        file_infos=_collect_library_file_infos(import_name, None),
                    )
            else:
                module_spec = self._get_module_spec_cached(import_name)
                if module_spec is not None and module_spec.origin is not None:
                    result = LibraryMetaData(
                        module_spec.name,
                        module_spec.member_name,
                        module_spec.origin,
                        module_spec.submodule_search_locations,
                        False,
                        file_infos=_collect_library_file_infos(
                            module_spec.origin, module_spec.submodule_search_locations
                        ),
                    )

            if result is not None:
                ignore_arguments = _matches_any_pattern(
                    self.ignore_arguments_for_library_patters, result.name, result.origin
                )

                if _matches_any_pattern(self.ignored_libraries_patters, result.name, result.origin):
                    self._logger.debug(
                        lambda: (
                            f"Ignore library {result.name or '' if result is not None else ''}"
                            f" {result.origin or '' if result is not None else ''} for caching."
                        ),
                        context_name="import",
                    )
                    return None, ignore_arguments

            return result, ignore_arguments
        except (SystemExit, KeyboardInterrupt):
            raise
        except BaseException:
            pass

        return None, ignore_arguments

    def get_variables_meta(
        self,
        name: str,
        base_dir: str = ".",
        variables: Optional[Dict[str, Optional[Any]]] = None,
        resolve_variables: bool = True,
        resolve_command_line_vars: bool = True,
        python_evaluation: Optional[PythonEvaluation] = None,
    ) -> Tuple[Optional[LibraryMetaData], str]:
        try:
            import_name = self.find_variables(
                name,
                base_dir=base_dir,
                variables=variables,
                resolve_variables=resolve_variables,
                resolve_command_line_vars=resolve_command_line_vars,
                python_evaluation=python_evaluation,
            )
        except (SystemExit, KeyboardInterrupt):
            raise
        except BaseException:
            return None, name

        return self._get_variables_meta_of(import_name), import_name

    def _get_variables_meta_of(self, import_name: str) -> Optional[LibraryMetaData]:
        """The meta of the module or file `import_name`."""
        try:
            result: Optional[LibraryMetaData] = None
            module_spec: Optional[ModuleSpec] = None
            if is_variables_by_path(import_name):
                if (p := Path(import_name)).exists():
                    result = LibraryMetaData(
                        p.stem,
                        None,
                        import_name,
                        None,
                        True,
                        file_infos=_collect_library_file_infos(import_name, None),
                    )
            else:
                module_spec = self._get_module_spec_cached(import_name)
                if module_spec is not None and module_spec.origin is not None:
                    result = LibraryMetaData(
                        module_spec.name,
                        module_spec.member_name,
                        module_spec.origin,
                        module_spec.submodule_search_locations,
                        False,
                        file_infos=_collect_library_file_infos(
                            module_spec.origin, module_spec.submodule_search_locations
                        ),
                    )

            if result is not None:
                if _matches_any_pattern(self.ignored_variables_patters, result.name, result.origin):
                    self._logger.debug(
                        lambda: (
                            f"Ignore Variables {result.name or '' if result is not None else ''}"
                            f" {result.origin or '' if result is not None else ''} for caching."
                        )
                    )
                    return None

            return result
        except (SystemExit, KeyboardInterrupt):
            raise
        except BaseException:
            pass

        return None

    def get_cached_library_meta(self, cache_key: str) -> Optional[LibraryMetaData]:
        """Return the meta of a loaded library whose meta has the cache key `cache_key`, or None.

        The cache key names the library's file (or module), so a library with
        the same import name from another folder is not found.
        """
        with self._libaries_lock:
            return next(
                (e.meta for e in self._libaries.values() if e.meta is not None and _has_cache_key(e.meta, cache_key)),
                None,
            )

    def get_cached_variables_meta(self, cache_key: str) -> Optional[LibraryMetaData]:
        """Return the meta of a loaded variable file whose meta has the cache key `cache_key`, or None.

        See ``get_cached_library_meta``.
        """
        with self._variables_lock:
            return next(
                (e.meta for e in self._variables.values() if e.meta is not None and _has_cache_key(e.meta, cache_key)),
                None,
            )

    def python_evaluation_of(self, imp: Import) -> PythonEvaluation:
        """The evaluation for the name and the arguments of `imp`, each decided by a comment on its own line."""
        args: Tuple[Any, ...] = ()
        decisions: Tuple[Optional[bool], ...] = ()
        if isinstance(imp, (LibraryImport, VariablesImport)):
            args, decisions = imp.args, imp.args_python_evaluation
        return python_evaluation_for(
            self.python_evaluation, [(imp.name or "", imp.python_evaluation), *zip(args, decisions)]
        )

    def _evaluation(self, python_evaluation: Optional[PythonEvaluation]) -> PythonEvaluation:
        return python_evaluation if python_evaluation is not None else self.python_evaluation

    def find_library(
        self,
        name: str,
        base_dir: str,
        variables: Optional[Dict[str, Any]] = None,
        python_evaluation: Optional[PythonEvaluation] = None,
    ) -> str:
        if contains_variable(name, "$@&%"):
            return self._library_files_cache.get(
                self._find_library, name, base_dir, variables, self._evaluation(python_evaluation)
            )

        return self._find_resolved_library(name, base_dir)

    def _find_resolved_library(self, name: str, base_dir: str) -> str:
        """The library of `name`, whose variables are replaced, looked up as written."""
        return self._library_files_cache.get(self._find_library_simple, name, base_dir)

    def _find_library(
        self,
        name: str,
        base_dir: str,
        variables: Optional[Dict[str, Any]],
        python_evaluation: PythonEvaluation,
    ) -> str:
        return find_library(
            name,
            str(self.root_folder),
            base_dir,
            self.get_resolvable_command_line_variables(),
            variables,
            python_evaluation,
        )

    def _find_library_simple(
        self,
        name: str,
        base_dir: str,
    ) -> str:
        if name in STDLIBS:
            result = ROBOT_LIBRARY_PACKAGE + "." + name
        else:
            result = name

        if is_library_by_path(result):
            return find_file_ex(result, base_dir, "Library")

        return result

    def find_resource(
        self,
        name: str,
        base_dir: str,
        file_type: str = "Resource",
        variables: Optional[Dict[str, Any]] = None,
        python_evaluation: Optional[PythonEvaluation] = None,
    ) -> str:
        if contains_variable(name, "$@&%"):
            return self._resource_files_cache.get(
                self.__find_resource, name, base_dir, file_type, variables, self._evaluation(python_evaluation)
            )

        return self._find_resolved_resource(name, base_dir, file_type)

    def _find_resolved_resource(self, name: str, base_dir: str, file_type: str = "Resource") -> str:
        """The resource file of `name`, whose variables are replaced, looked up as written."""
        return self._resource_files_cache.get(self.__find_resource_simple, name, base_dir, file_type)

    @_logger.call
    def __find_resource(
        self,
        name: str,
        base_dir: str,
        file_type: str,
        variables: Optional[Dict[str, Any]],
        python_evaluation: PythonEvaluation,
    ) -> str:
        return find_file(
            name,
            str(self.root_folder),
            base_dir,
            self.get_resolvable_command_line_variables(),
            variables,
            file_type,
            python_evaluation,
        )

    def __find_resource_simple(
        self,
        name: str,
        base_dir: str,
        file_type: str = "Resource",
    ) -> str:
        return find_file_ex(name, base_dir, file_type)

    def find_variables(
        self,
        name: str,
        base_dir: str,
        variables: Optional[Dict[str, Any]] = None,
        resolve_variables: bool = True,
        resolve_command_line_vars: bool = True,
        python_evaluation: Optional[PythonEvaluation] = None,
    ) -> str:
        if resolve_variables and contains_variable(name, "$@&%"):
            return self._variables_files_cache.get(
                self.__find_variables,
                name,
                base_dir,
                variables,
                resolve_command_line_vars,
                self._evaluation(python_evaluation),
            )
        return self._find_resolved_variables(name, base_dir)

    def _find_resolved_variables(self, name: str, base_dir: str) -> str:
        """The variable file of `name`, whose variables are replaced, looked up as written."""
        return self._variables_files_cache.get(self.__find_variables_simple, name, base_dir)

    @_logger.call
    def __find_variables(
        self,
        name: str,
        base_dir: str,
        variables: Optional[Dict[str, Any]],
        resolve_command_line_vars: bool,
        python_evaluation: PythonEvaluation,
    ) -> str:
        return find_variables(
            name,
            str(self.root_folder),
            base_dir,
            self.get_resolvable_command_line_variables() if resolve_command_line_vars else None,
            variables,
            python_evaluation,
        )

    @_logger.call
    def __find_variables_simple(
        self,
        name: str,
        base_dir: str,
    ) -> str:
        if is_variables_by_path(name):
            return find_file_ex(name, base_dir, "Variables")

        return name

    def find_import_source(self, imp: Import, name: str, base_dir: str) -> Optional[str]:
        """The file of `imp`, whose name with its variables replaced is `name`, or `None` when its file or module is
        not found. Nothing is loaded."""
        try:
            if isinstance(imp, ResourceImport):
                return self._find_resolved_resource(name, base_dir)

            if isinstance(imp, LibraryImport):
                name = self._find_resolved_library(name, base_dir)
                by_path = is_library_by_path(name)
            elif isinstance(imp, VariablesImport):
                name = self._find_resolved_variables(name, base_dir)
                by_path = is_variables_by_path(name)
            else:
                return None

            # a file imported by path is looked up with its name, and the lookup fails when it is missing
            if by_path:
                return name

            module_spec = self._get_module_spec_cached(name)
            if module_spec is None:
                return None
            if module_spec.origin is not None:
                return module_spec.origin
            return module_spec.submodule_search_locations[0] if module_spec.submodule_search_locations else None
        except (SystemExit, KeyboardInterrupt):
            raise
        except BaseException:
            return None

    @property
    def executor(self) -> ProcessPoolExecutor:
        with self._executor_lock:
            if self._executor is None:
                self._executor = ProcessPoolExecutor(mp_context=mp.get_context("spawn"))
                weakref.finalize(self, ImportsManager._shutdown_executor, self._executor)

        return self._executor

    def _run_in_subprocess(self, func: Any, func_args: Tuple[Any, ...], timeout_msg: str) -> Any:
        """Run a callable in a fresh single-use subprocess and return the result.

        A fresh process per import is intentional: libraries and variable files
        can pollute the interpreter (e.g. via sys.modules, global state, native
        extensions) and cannot be safely re-imported after on-disk changes.

        The process is ended when the load library timeout expires, so a library
        that blocks cannot hold up the caller beyond the timeout.
        """
        context = mp.get_context("spawn")
        receiver, sender = context.Pipe(duplex=False)
        process = context.Process(target=_run_import_worker, args=(sender, func, func_args))
        try:
            try:
                process.start()
            finally:
                # the worker keeps the sending end (on Windows once it has unpickled its arguments)
                sender.close()

            # the sentinel also reports a worker that ends before it has taken over the sending end
            if not wait([receiver, process.sentinel], min(self.load_library_timeout, MAX_LOAD_WAIT_SECONDS)):
                raise LoadTimeoutError(
                    f"{timeout_msg} "
                    f"timed out after {self.load_library_timeout} "
                    f"{'second' if self.load_library_timeout == 1 else 'seconds'}. "
                    "The import may be slow or blocked. "
                    "If required, increase the timeout by setting the ROBOTCODE_LOAD_LIBRARY_TIMEOUT "
                    "environment variable."
                )

            try:
                if not receiver.poll(0):
                    # only the sentinel is ready: the worker ended before it took over the sending end
                    raise EOFError
                ok, value = receiver.recv()
            except (EOFError, BrokenPipeError) as e:
                process.join(1)
                raise LoadExitError(
                    f"{timeout_msg} failed: the import ended with exit code {process.exitcode} before it finished, "
                    "for example through sys.exit() or a crash in the imported code."
                ) from e

            # give the worker the chance to end on its own, the finally block ends it otherwise
            process.join(1)

            if not ok:
                raise value

            return value
        except (SystemExit, KeyboardInterrupt):
            raise
        except (LoadTimeoutError, LoadExitError):
            # the caller reports a timeout or an import that ended early as a diagnostic, so no traceback
            raise
        except BaseException as e:
            self._logger.exception(e)
            raise
        finally:
            receiver.close()
            _end_process(process)

    def _save_import_cache(
        self,
        section: CacheSection,
        meta: Optional[LibraryMetaData],
        result: Any,
        kind: str,
        name: str,
        args: Tuple[Any, ...],
    ) -> None:
        """Save an import result to the disk cache under its argument set, or log skip if no meta."""
        try:
            if meta is not None and not meta.trusted:
                self._logger.debug(
                    lambda: f"Skip caching {kind} {name}{args!r}: file state too fresh to trust",
                    context_name="import",
                )
            elif meta is not None:
                try:
                    self.data_cache.save_entry(section, meta.cache_key_for_args(args), meta, result)
                except (SystemExit, KeyboardInterrupt):
                    raise
                except BaseException as e:
                    raise RuntimeError(f"Cannot write cache entry for {kind} '{name}'") from e
            else:
                self._logger.debug(lambda: f"Skip caching {kind} {name}{args!r}", context_name="import")
        except (SystemExit, KeyboardInterrupt):
            raise
        except BaseException as e:
            self._logger.exception(e)

    def _get_library_libdoc(
        self,
        name: str,
        args: Tuple[Any, ...],
        import_name: str,
        resolved_args: Tuple[Any, ...],
        working_dir: str,
        base_dir: str,
        variables: Optional[Dict[str, Any]],
        python_evaluation: PythonEvaluation,
    ) -> Tuple[LibraryDoc, Optional[LibraryMetaData]]:
        meta, ignore_arguments = self._get_library_meta_of(import_name)
        cache_args = () if ignore_arguments else resolved_args

        if meta is not None and not meta.has_errors:
            try:
                entry = self.data_cache.read_entry(
                    CacheSection.LIBRARY, meta.cache_key_for_args(cache_args), LibraryMetaData, LibraryDoc
                )
                if entry is not None and entry.meta is not None:
                    if entry.meta.has_errors:
                        self._logger.debug(
                            lambda: (
                                f"Saved library spec for {name}{args!r} is not used because its load reported errors"
                            ),
                            context_name="import",
                        )
                    elif entry.meta == meta:
                        self._logger.debug(lambda: f"Use cached library meta data for {name}", context_name="import")
                        return entry.data, meta
            except (SystemExit, KeyboardInterrupt):
                raise
            except BaseException as e:
                self._logger.exception(e)

        self._logger.debug(lambda: f"Load library in process {name}{args!r}", context_name="import")

        try:
            result = self._run_in_subprocess(
                get_library_doc,
                (
                    name,
                    args if not ignore_arguments else (),
                    working_dir,
                    base_dir,
                    self.get_resolvable_command_line_variables(),
                    variables,
                    python_evaluation,
                    import_name,
                ),
                f"Loading library {name!r} with args {args!r}",
            )
        except (LoadTimeoutError, LoadExitError) as e:
            # kept by the import entry until a file changes, but neither written to the disk cache
            # nor usable as a namespace dependency
            return (
                LibraryDoc(
                    name=name,
                    source=(
                        meta.origin if meta is not None else import_name if is_library_by_path(import_name) else None
                    ),
                    errors=[
                        Error(
                            message=str(e),
                            type_name=(
                                DiagnosticError.LIBRARY_TIMEOUT_ERROR
                                if isinstance(e, LoadTimeoutError)
                                else DiagnosticError.LIBRARY_EXIT_ERROR
                            ),
                        )
                    ],
                    python_path=list(sys.path),
                ),
                None,
            )

        if meta is not None:
            meta.has_errors = bool(result.errors)

        self._save_import_cache(CacheSection.LIBRARY, meta, result, "library", name, cache_args)

        return result, meta

    @_logger.call
    def get_libdoc_for_library_import_with_meta(
        self,
        name: str,
        args: Tuple[Any, ...],
        base_dir: str,
        sentinel: Any = None,
        variables: Optional[Dict[str, Any]] = None,
        python_evaluation: Optional[PythonEvaluation] = None,
    ) -> Tuple[LibraryDoc, Optional[LibraryMetaData]]:
        python_evaluation = self._evaluation(python_evaluation)
        with self._logger.measure_time(lambda: f"loading library {name}{args!r}", context_name="import"):
            import_name = self.find_library(name, base_dir, variables, python_evaluation)
            resolved_args = resolve_args(
                args,
                str(self.root_folder),
                base_dir,
                self.get_resolvable_command_line_variables(),
                variables,
                python_evaluation,
            )
            return self._get_library_entry(
                name, args, import_name, resolved_args, base_dir, sentinel, lambda: variables, python_evaluation
            ).get_libdoc_with_meta()

    @_logger.call
    def get_libdoc_for_resolved_library_import(
        self,
        name: str,
        args: Tuple[Any, ...],
        resolved_args: Tuple[Any, ...],
        base_dir: str,
        variables: Callable[[], Optional[Dict[str, Any]]],
        sentinel: Any = None,
        python_evaluation: Optional[PythonEvaluation] = None,
    ) -> Tuple[LibraryDoc, Optional[LibraryMetaData]]:
        """The documentation of a library imported by `name` and `args`, whose variables are replaced in `name` and
        in `resolved_args`. `variables` gives the variables visible at the import, for the loading process; it is
        called only when the library is not loaded with these arguments yet."""
        python_evaluation = self._evaluation(python_evaluation)
        with self._logger.measure_time(lambda: f"loading library {name}{args!r}", context_name="import"):
            import_name = self._find_resolved_library(name, base_dir)
            return self._get_library_entry(
                name, args, import_name, resolved_args, base_dir, sentinel, variables, python_evaluation
            ).get_libdoc_with_meta()

    def _get_library_entry(
        self,
        name: str,
        args: Tuple[Any, ...],
        import_name: str,
        resolved_args: Tuple[Any, ...],
        base_dir: str,
        sentinel: Any,
        variables: Callable[[], Optional[Dict[str, Any]]],
        python_evaluation: PythonEvaluation,
    ) -> _LibrariesEntry:
        entry_key = _LibrariesEntryKey(import_name, resolved_args)

        with self._libaries_lock:
            known = entry_key in self._libaries
        # collected outside the lock, as they can be thousands
        entry_variables = None if known else variables()

        with self._libaries_lock:
            if entry_key not in self._libaries:
                self._libaries[entry_key] = _LibrariesEntry(
                    self,
                    name,
                    args,
                    import_name,
                    resolved_args,
                    str(self.root_folder),
                    base_dir,
                    variables=variables() if known else entry_variables,
                    ignore_reference=sentinel is None,
                    python_evaluation=python_evaluation,
                )

            entry = self._libaries[entry_key]

            if not entry.ignore_reference and sentinel is not None and sentinel not in entry.references:
                fin = weakref.finalize(sentinel, self.__remove_library_entry, entry_key, entry)
                fin.atexit = False
                entry.references.add(sentinel)

        return entry

    def get_libdoc_for_library_import(
        self,
        name: str,
        args: Tuple[Any, ...],
        base_dir: str,
        sentinel: Any = None,
        variables: Optional[Dict[str, Any]] = None,
        python_evaluation: Optional[PythonEvaluation] = None,
    ) -> LibraryDoc:
        return self.get_libdoc_for_library_import_with_meta(
            name, args, base_dir, sentinel, variables, python_evaluation
        )[0]

    @_logger.call
    def get_libdoc_from_model(
        self,
        model: ast.AST,
        source: str,
        meta: Optional[RobotFileMeta] = None,
        *,
        suite_model: bool = False,
    ) -> ResourceDoc:
        """Build (or load from cache) the ResourceDoc for a parsed model.

        ``meta`` must describe the disk state of exactly the content the model
        was parsed from; the disk cache is only consulted and written when such
        a trusted meta is available. There is deliberately no fallback to a
        fresh stat here — the file may have changed since the model's text was
        read, and labeling old content with a newer state would make the cache
        entry validate as fresh forever.
        """
        entry = self._resource_libdoc_cache.get(model)
        if entry is not None and source in entry:
            return entry[source]

        if meta is not None and meta.trusted:
            result = self._get_model_doc_cached(source, meta, suite_model)
            if result is None:
                result = get_model_doc(model=model, source=source)
                self._save_model_doc_cache(source, result, meta, suite_model)
        else:
            result = get_model_doc(model=model, source=source)

        if entry is None:
            entry = {}
            self._resource_libdoc_cache[model] = entry

        entry[source] = result

        return result

    @staticmethod
    def get_resource_meta(source: str) -> Optional[RobotFileMeta]:
        normalized = str(normalized_path(source))
        info = probe_disk_info(normalized)
        if info is None:
            return None
        return RobotFileMeta(normalized, info)

    def _get_model_doc_cached(
        self, source: str, meta: RobotFileMeta, suite_model: bool = False
    ) -> Optional[ResourceDoc]:
        key = _model_doc_cache_key(meta.source, suite_model)
        known = self._model_docs_by_source.get(key)
        if known is not None and known[0] == meta:
            return known[1]

        try:
            entry = self.data_cache.read_entry(CacheSection.RESOURCE, key, RobotFileMeta, ResourceDoc)
            # a doc read with other language settings would hold what the file defines under those settings
            if entry is not None and entry.meta == replace(meta, languages=self._languages_fingerprint):
                self._model_docs_by_source[key] = (meta, entry.data)
                return entry.data
        except (SystemExit, KeyboardInterrupt):
            raise
        except BaseException as e:
            ex = e
            self._logger.debug(
                lambda: f"Failed to load cached model doc for {source}: {ex}",
                context_name="import",
            )

        return None

    def _save_model_doc_cache(
        self, source: str, result: ResourceDoc, meta: "RobotFileMeta", suite_model: bool = False
    ) -> None:
        key = _model_doc_cache_key(meta.source, suite_model)
        self._model_docs_by_source[key] = (meta, result)

        try:
            self.data_cache.save_entry(
                CacheSection.RESOURCE, key, replace(meta, languages=self._languages_fingerprint), result
            )
        except (SystemExit, KeyboardInterrupt):
            raise
        except BaseException as e:
            ex = e
            self._logger.debug(
                lambda: f"Failed to save model doc cache for {source}: {ex}",
                context_name="import",
            )

    def _get_variables_libdoc(
        self,
        name: str,
        args: Tuple[Any, ...],
        import_name: str,
        resolved_args: Tuple[Any, ...],
        working_dir: str,
        base_dir: str,
        variables: Optional[Dict[str, Any]],
        resolve_command_line_vars: bool,
        python_evaluation: PythonEvaluation,
    ) -> Tuple[VariablesDoc, Optional[LibraryMetaData]]:
        meta = self._get_variables_meta_of(import_name)
        # the loading process gets the arguments as written and reports one that needs Python
        cache_args = resolved_args

        if meta is not None:
            try:
                entry = self.data_cache.read_entry(
                    CacheSection.VARIABLES, meta.cache_key_for_args(cache_args), LibraryMetaData, VariablesDoc
                )
                if entry is not None and entry.meta is not None:
                    if entry.meta.has_errors:
                        self._logger.debug(
                            lambda: (
                                f"Saved variables spec for {name}{args!r} is not used because its load reported errors"
                            ),
                            context_name="import",
                        )
                    elif entry.meta == meta:
                        return entry.data, meta
            except (SystemExit, KeyboardInterrupt):
                raise
            except BaseException as e:
                self._logger.exception(e)

        try:
            result = self._run_in_subprocess(
                get_variables_doc,
                (
                    name,
                    args,
                    working_dir,
                    base_dir,
                    self.get_resolvable_command_line_variables() if resolve_command_line_vars else None,
                    variables,
                    python_evaluation,
                    import_name,
                ),
                f"Loading variables {name!r} with args {args!r}",
            )
        except (LoadTimeoutError, LoadExitError) as e:
            # see _get_library_libdoc
            return (
                VariablesDoc(
                    name=name,
                    source=(
                        meta.origin if meta is not None else import_name if is_variables_by_path(import_name) else None
                    ),
                    errors=[
                        Error(
                            message=str(e),
                            type_name=(
                                DiagnosticError.VARIABLES_TIMEOUT_ERROR
                                if isinstance(e, LoadTimeoutError)
                                else DiagnosticError.VARIABLES_EXIT_ERROR
                            ),
                        )
                    ],
                ),
                None,
            )

        if meta is not None:
            meta.has_errors = bool(result.errors)

        self._save_import_cache(CacheSection.VARIABLES, meta, result, "variables", name, cache_args)

        return result, meta

    @_logger.call
    def get_libdoc_for_variables_import_with_meta(
        self,
        name: str,
        args: Tuple[Any, ...],
        base_dir: str,
        sentinel: Any = None,
        variables: Optional[Dict[str, Any]] = None,
        resolve_variables: bool = True,
        resolve_command_line_vars: bool = True,
        python_evaluation: Optional[PythonEvaluation] = None,
    ) -> Tuple[VariablesDoc, Optional[LibraryMetaData]]:
        python_evaluation = self._evaluation(python_evaluation)
        with self._logger.measure_time(lambda: f"getting libdoc for variables import {name}", context_name="import"):
            import_name = self.find_variables(
                name, base_dir, variables, resolve_variables, resolve_command_line_vars, python_evaluation
            )

            if args:
                resolved_args = resolve_args(
                    args,
                    str(self.root_folder),
                    base_dir,
                    self.get_resolvable_command_line_variables() if resolve_command_line_vars else None,
                    variables,
                    python_evaluation,
                )
            else:
                resolved_args = ()

            return self._get_variables_entry(
                name,
                args,
                import_name,
                resolved_args,
                base_dir,
                sentinel,
                lambda: variables,
                resolve_command_line_vars,
                python_evaluation,
            ).get_libdoc_with_meta()

    @_logger.call
    def get_libdoc_for_resolved_variables_import(
        self,
        name: str,
        args: Tuple[Any, ...],
        resolved_args: Tuple[Any, ...],
        base_dir: str,
        variables: Callable[[], Optional[Dict[str, Any]]],
        sentinel: Any = None,
        python_evaluation: Optional[PythonEvaluation] = None,
    ) -> Tuple[VariablesDoc, Optional[LibraryMetaData]]:
        """The documentation of a variable file imported by `name` and `args`, whose variables are replaced in `name`
        and in `resolved_args`; see `get_libdoc_for_resolved_library_import`."""
        python_evaluation = self._evaluation(python_evaluation)
        with self._logger.measure_time(lambda: f"getting libdoc for variables import {name}", context_name="import"):
            import_name = self._find_resolved_variables(name, base_dir)
            return self._get_variables_entry(
                name, args, import_name, resolved_args, base_dir, sentinel, variables, True, python_evaluation
            ).get_libdoc_with_meta()

    def _get_variables_entry(
        self,
        name: str,
        args: Tuple[Any, ...],
        import_name: str,
        resolved_args: Tuple[Any, ...],
        base_dir: str,
        sentinel: Any,
        variables: Callable[[], Optional[Dict[str, Any]]],
        resolve_command_line_vars: bool,
        python_evaluation: PythonEvaluation,
    ) -> _VariablesEntry:
        entry_key = _VariablesEntryKey(import_name, resolved_args)

        with self._variables_lock:
            known = entry_key in self._variables
        # collected outside the lock, as they can be thousands
        entry_variables = None if known else variables()

        with self._variables_lock:
            if entry_key not in self._variables:
                self._variables[entry_key] = _VariablesEntry(
                    name,
                    args,
                    import_name,
                    resolved_args,
                    str(self.root_folder),
                    base_dir,
                    self,
                    variables=variables() if known else entry_variables,
                    resolve_command_line_vars=resolve_command_line_vars,
                    python_evaluation=python_evaluation,
                )

            entry = self._variables[entry_key]

            if sentinel is not None and sentinel not in entry.references:
                entry.references.add(sentinel)
                fin = weakref.finalize(sentinel, self.__remove_variables_entry, entry_key, entry)
                fin.atexit = False

        return entry

    def get_libdoc_for_variables_import(
        self,
        name: str,
        args: Tuple[Any, ...],
        base_dir: str,
        sentinel: Any = None,
        variables: Optional[Dict[str, Any]] = None,
        resolve_variables: bool = True,
        resolve_command_line_vars: bool = True,
        python_evaluation: Optional[PythonEvaluation] = None,
    ) -> VariablesDoc:
        return self.get_libdoc_for_variables_import_with_meta(
            name,
            args,
            base_dir,
            sentinel,
            variables,
            resolve_variables,
            resolve_command_line_vars,
            python_evaluation,
        )[0]

    @_logger.call
    def _get_entry_for_resource_import(
        self,
        name: str,
        base_dir: str,
        sentinel: Any = None,
        variables: Optional[Dict[str, Any]] = None,
        python_evaluation: Optional[PythonEvaluation] = None,
    ) -> _ResourcesEntry:
        return self._get_resource_entry(
            name, self.find_resource(name, base_dir, variables=variables, python_evaluation=python_evaluation), sentinel
        )

    def _get_resource_entry(self, name: str, source: str, sentinel: Any) -> _ResourcesEntry:
        normalized_source = os.path.normpath(os.path.abspath(source))

        entry_key = _ResourcesEntryKey(normalized_source)

        with self._resources_lock:
            if entry_key not in self._resources:
                self._resources[entry_key] = _ResourcesEntry(name, self, Path(normalized_source))

            entry = self._resources[entry_key]

            if sentinel is not None and sentinel not in entry.references:
                entry.references.add(sentinel)
                fin = weakref.finalize(sentinel, self.__remove_resource_entry, entry_key, entry)
                fin.atexit = False

        return entry

    def get_namespace_and_libdoc_for_resource_import(
        self,
        name: str,
        base_dir: str,
        sentinel: Any = None,
        variables: Optional[Dict[str, Any]] = None,
        python_evaluation: Optional[PythonEvaluation] = None,
    ) -> Tuple["Namespace", LibraryDoc]:
        with self._logger.measure_time(lambda: f"getting namespace and libdoc for {name}", context_name="import"):
            with self._logger.measure_time(lambda: f"getting resource entry {name}", context_name="import"):
                entry = self._get_entry_for_resource_import(name, base_dir, sentinel, variables, python_evaluation)

            with self._logger.measure_time(lambda: f"getting namespace {name}", context_name="import"):
                namespace = entry.get_namespace()
            with self._logger.measure_time(lambda: f"getting libdoc {name}", context_name="import"):
                libdoc = entry.get_libdoc()

            return namespace, libdoc

    def get_resource_doc_for_resource_import_with_meta(
        self,
        name: str,
        base_dir: str,
        sentinel: Any = None,
        variables: Optional[Dict[str, Any]] = None,
        python_evaluation: Optional[PythonEvaluation] = None,
    ) -> Tuple[ResourceDoc, Optional[RobotFileMeta]]:
        with self._logger.measure_time(lambda: f"getting resource doc for {name}", context_name="import"):
            entry = self._get_entry_for_resource_import(name, base_dir, sentinel, variables, python_evaluation)

            return entry.get_resource_doc_with_meta()

    def get_resource_doc_for_resolved_resource_import(
        self, name: str, base_dir: str, sentinel: Any = None
    ) -> Tuple[ResourceDoc, Optional[RobotFileMeta]]:
        """The documentation of a resource file imported by `name`, whose variables are replaced."""
        with self._logger.measure_time(lambda: f"getting resource doc for {name}", context_name="import"):
            return self._get_resource_entry(
                name, self._find_resolved_resource(name, base_dir), sentinel
            ).get_resource_doc_with_meta()

    def get_resource_doc_for_resource_import(
        self,
        name: str,
        base_dir: str,
        sentinel: Any = None,
        variables: Optional[Dict[str, Any]] = None,
        python_evaluation: Optional[PythonEvaluation] = None,
    ) -> ResourceDoc:
        return self.get_resource_doc_for_resource_import_with_meta(
            name, base_dir, sentinel, variables, python_evaluation
        )[0]

    def complete_library_import(
        self,
        name: Optional[str],
        base_dir: str = ".",
        variables: Optional[Dict[str, Any]] = None,
        python_evaluation: Optional[PythonEvaluation] = None,
    ) -> List[CompleteResult]:
        return self.executor.submit(
            complete_library_import,
            name,
            str(self.root_folder),
            base_dir,
            self.get_resolvable_command_line_variables(),
            variables,
            self._evaluation(python_evaluation),
        ).result(COMPLETE_LIBRARY_IMPORT_TIMEOUT)

    def complete_resource_import(
        self,
        name: Optional[str],
        base_dir: str = ".",
        variables: Optional[Dict[str, Any]] = None,
        python_evaluation: Optional[PythonEvaluation] = None,
    ) -> Optional[List[CompleteResult]]:
        return self.executor.submit(
            complete_resource_import,
            name,
            str(self.root_folder),
            base_dir,
            self.get_resolvable_command_line_variables(),
            variables,
            self._evaluation(python_evaluation),
        ).result(COMPLETE_RESOURCE_IMPORT_TIMEOUT)

    def complete_variables_import(
        self,
        name: Optional[str],
        base_dir: str = ".",
        variables: Optional[Dict[str, Any]] = None,
        python_evaluation: Optional[PythonEvaluation] = None,
    ) -> Optional[List[CompleteResult]]:
        return self.executor.submit(
            complete_variables_import,
            name,
            str(self.root_folder),
            base_dir,
            self.get_resolvable_command_line_variables(),
            variables,
            self._evaluation(python_evaluation),
        ).result(COMPLETE_VARIABLES_IMPORT_TIMEOUT)

    def resolve_variable(
        self,
        name: str,
        base_dir: str = ".",
        variables: Optional[Dict[str, Any]] = None,
        python_evaluation: Optional[PythonEvaluation] = None,
    ) -> Any:
        return resolve_variable(
            name,
            str(self.root_folder),
            base_dir,
            self.get_resolvable_command_line_variables(),
            variables,
            self._evaluation(python_evaluation),
        )

    def replace_variables_scalar(
        self,
        scalar: str,
        base_dir: str = ".",
        variables: Optional[Dict[str, Any]] = None,
        ignore_errors: bool = False,
        python_evaluation: Optional[PythonEvaluation] = None,
    ) -> Any:
        return replace_variables_scalar(
            scalar,
            str(self.root_folder),
            base_dir,
            self.get_resolvable_command_line_variables(),
            variables,
            ignore_errors=ignore_errors,
            python_evaluation=self._evaluation(python_evaluation),
        )
