"""Standalone import resolver for Robot Framework files.

Implements Phase 2 of the 3-phase analyzer approach.
Architecture follows Robot Framework's runtime import resolution pattern
(see: robot/running/namespace.py) with IDE-specific additions (diagnostics,
related information, dedup warnings).

The resolver takes imports + a VariableScope and returns ResolvedImports
containing all resolved entries and collected diagnostics.
"""

from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Dict, Iterable, List, Optional, Sequence, Tuple, Union

from robot.errors import DataError
from robotcode.core.lsp.types import (
    Diagnostic,
    DiagnosticRelatedInformation,
    DiagnosticSeverity,
    Location,
    Position,
    Range,
)
from robotcode.core.uri import Uri
from robotcode.core.utils.logging import LoggingDescriptor
from robotcode.core.utils.path import file_id, normalized_path, same_file_id

from ..utils import RF_VERSION
from ..utils.robot_path import ImportNotFoundError
from ..utils.variables import contains_variable
from .entities import (
    Import,
    LibraryEntry,
    LibraryImport,
    ResourceEntry,
    ResourceImport,
    VariableDefinition,
    VariablesEntry,
    VariablesImport,
)
from .errors import DIAGNOSTICS_SOURCE_NAME, Error
from .imports_manager import ImportsManager, LibraryMetaData
from .library_doc import BUILTIN_LIBRARY_NAME, DEFAULT_LIBRARIES, ImportVariables
from .variable_scope import VariableScope


def _dependency_key(kind: str, meta: Optional[Any], import_name: str) -> str:
    """The key of a library or variable-file dependency of the namespace cache.

    It names the file of the meta, so that two files imported with the same
    name from different folders are dependencies of their own. Without a meta
    the namespace is not cached anyway, and the import name is enough.
    """
    if isinstance(meta, LibraryMetaData):
        try:
            return f"{kind}:{meta.cache_key}"
        except ValueError:
            pass
    return f"{kind}:{import_name}"


class _NameSpaceError(Exception):
    pass


_ROBOTCODE_CODES = frozenset(value for name, value in vars(Error).items() if name.isupper() and isinstance(value, str))

_NOT_FOUND_CODES = {
    LibraryImport: Error.LIBRARY_NOT_FOUND,
    ResourceImport: Error.RESOURCE_NOT_FOUND,
    VariablesImport: Error.VARIABLES_NOT_FOUND,
}

_IMPORT_FAILED_CODES = {
    LibraryImport: Error.LIBRARY_IMPORT_FAILED,
    ResourceImport: Error.RESOURCE_IMPORT_FAILED,
    VariablesImport: Error.VARIABLES_IMPORT_FAILED,
}


_ANALYSIS_LIMITS = frozenset({Error.VARIABLE_NEEDS_PYTHON_EVALUATION, Error.VARIABLE_VALUE_UNKNOWN})


def _failed_import_severity(code: str) -> DiagnosticSeverity:
    """An import that needs Python where the analysis doesn't evaluate it or a value the analysis doesn't know is a
    warning, other failures errors."""
    return DiagnosticSeverity.WARNING if code in _ANALYSIS_LIMITS else DiagnosticSeverity.ERROR


def _failed_import_code(imp: Import, code: str, not_found: bool = False) -> str:
    """The code of a failed import whose error has `code`: an exception's class name or one of RobotCode's codes."""
    if not_found:
        return _NOT_FOUND_CODES.get(type(imp), code)
    if code in _ROBOTCODE_CODES:
        return code
    return _IMPORT_FAILED_CODES.get(type(imp), code)


@dataclass(frozen=True, slots=True)
class FailedImport:
    """An import whose resolution raised or whose library or variables documentation has errors.

    `name` and `base_dir` are what its file or module was looked up with: the import's name with its variables
    replaced, `None` when they couldn't be. `source` is the normalized path that lookup found, or `None` when it
    found nothing.
    """

    imp: Import
    base_dir: str
    name: Optional[str]
    source: Optional[str]

    @property
    def found(self) -> bool:
        """Whether the lookup found the file or module, so that only loading failed."""
        return self.source is not None


@dataclass(frozen=True, slots=True)
class ResolvedImports:
    """Result of import resolution (Phase 2).

    Contains all resolved library/resource/variables entries,
    the import→entry mapping, and collected diagnostics.
    """

    diagnostics: List[Diagnostic] = field(default_factory=list)
    import_entries: Dict[Import, LibraryEntry] = field(default_factory=dict)
    libraries: Dict[str, LibraryEntry] = field(default_factory=dict)
    resources: Dict[str, ResourceEntry] = field(default_factory=dict)
    variables_imports: Dict[str, VariablesEntry] = field(default_factory=dict)

    # Metadata of each resolved dependency, captured together with its doc at
    # resolve time (keys: "lib:{cache_key}", "res:{source}", "var:{cache_key}", see
    # _dependency_key; the import name when there is no meta).
    # A None value means the dependency was resolved but no trustworthy meta
    # exists — namespaces built from it must not be persisted.
    dependency_metas: Dict[str, Optional[Any]] = field(default_factory=dict)

    # The imports that failed, also those of imported resource files.
    failed_imports: List[FailedImport] = field(default_factory=list)


class ImportResolver:
    """Resolves all imports for a Robot Framework file.

    Follows Robot Framework's runtime pattern: iterate imports sequentially,
    dispatch by type, recurse into resources. Each type has its own method
    (_import_library, _import_resource, _import_variables) that handles
    creation, dedup, scope growth, and diagnostics in one place.

    Usage::

        resolver = ImportResolver(imports_manager, source, scope, sentinel)
        result = resolver.resolve(imports)
    """

    _logger = LoggingDescriptor()

    __slots__ = (
        "_base_dir",
        "_dependency_metas",
        "_diagnostics",
        "_failed_imports",
        "_import_entries",
        "_imports_manager",
        "_libraries",
        "_library_args",
        "_resources",
        "_scope",
        "_sentinel",
        "_source",
        "_source_id",
        "_store",
        "_variables",
        "_variables_imports",
    )

    def __init__(
        self,
        imports_manager: ImportsManager,
        source: str,
        scope: VariableScope,
        sentinel: Any = None,
    ) -> None:
        self._imports_manager = imports_manager
        self._source = source
        self._source_id = file_id(source)
        self._scope = scope
        self._sentinel = sentinel
        self._base_dir = str(Path(source).parent)

        self._libraries: Dict[str, LibraryEntry] = {}
        # the arguments of each entry in _libraries, resolved when it was imported
        self._library_args: Dict[str, Tuple[Any, ...]] = {}
        self._resources: Dict[str, ResourceEntry] = {}
        self._variables_imports: Dict[str, VariablesEntry] = {}
        self._import_entries: Dict[Import, LibraryEntry] = {}
        self._diagnostics: List[Diagnostic] = []
        self._store: Optional[ImportVariables] = None
        # the visible variables as a name-to-value dict for a loading process, collected until they change
        self._variables: Optional[Dict[str, Any]] = None
        self._dependency_metas: Dict[str, Optional[Any]] = {}
        self._failed_imports: List[FailedImport] = []

    def resolve(self, imports: Iterable[Import]) -> ResolvedImports:
        """Resolve all imports and return the result."""
        self._store = ImportVariables(
            str(self._imports_manager.root_folder),
            self._imports_manager.get_resolvable_command_line_variables(),
            self._imports_manager.python_evaluation,
        )
        # the built-in variables of the scope have no values, the store has its own
        self._store.add(
            (v.name, v.resolvable_value)
            for v in (
                *self._scope.command_line_variables,
                *self._scope.own_variables,
                *self._scope.imported_variables,
            )
        )
        self._import_default_libraries()
        self._handle_imports(imports, self._base_dir, top_level=True)
        return ResolvedImports(
            libraries=self._libraries,
            resources=self._resources,
            variables_imports=self._variables_imports,
            import_entries=self._import_entries,
            diagnostics=self._diagnostics,
            dependency_metas=self._dependency_metas,
            failed_imports=self._failed_imports,
        )

    # ------------------------------------------------------------------
    #  Helpers
    # ------------------------------------------------------------------

    def _visible_variables(self) -> Dict[str, Any]:
        """The visible variables for a loading process: those of the store once a name or an argument has needed it,
        with what resolving did to them, else those of the scope."""
        if self._variables is None:
            assert self._store is not None
            from_store = self._store.as_dict()
            self._variables = from_store if from_store is not None else self._scope.as_robot_variables()
        return self._variables

    def _add_variables(self, variables: Sequence[VariableDefinition]) -> None:
        """Add the variables an import brings, as Robot Framework does before the import's own imports."""
        assert self._store is not None
        self._scope.add_imported(variables)
        self._store.add((v.name, v.resolvable_value) for v in variables)
        self._variables = None

    def _resolve_name(self, imp: Import, setting: str, base_dir: str) -> str:
        """The name of `imp` with its variables replaced."""
        assert imp.name is not None
        assert self._store is not None
        if not contains_variable(imp.name, "$@&%"):
            return imp.name
        # resolving can resolve or remove variables of the store
        self._variables = None
        return self._store.replace_import_name(
            imp.name, setting, base_dir, self._imports_manager.python_evaluation_of(imp)
        )

    def _resolve_args(self, imp: Union[LibraryImport, VariablesImport], name: str, base_dir: str) -> Tuple[Any, ...]:
        """The arguments of `imp`, whose name is `name` with its variables replaced, with their variables replaced;
        one that can't be replaced stays as written, but fails the import of a variable file."""
        assert self._store is not None
        if not any(isinstance(arg, str) and contains_variable(arg, "$@&%") for arg in imp.args):
            return imp.args
        # Robot Framework replaces the variables of the arguments only of an import whose file or module it finds
        if self._imports_manager.find_import_source(imp, name, base_dir) is None:
            return imp.args
        self._variables = None
        python_evaluation = self._imports_manager.python_evaluation_of(imp)
        # Robot Framework replaces them before it imports a variable file, the arguments of a library while loading
        if isinstance(imp, VariablesImport):
            self._store.check_args(imp.args, "Variables", base_dir, python_evaluation)
        return self._store.replace_args(imp.args, base_dir, python_evaluation)

    def _record_failed_import(self, imp: Import, name: Optional[str], base_dir: str) -> None:
        found = self._imports_manager.find_import_source(imp, name, base_dir) if name is not None else None
        self._failed_imports.append(
            FailedImport(imp, base_dir, name, str(normalized_path(found)) if found is not None else None)
        )

    def _append_diagnostics(
        self,
        range: Range,
        message: str,
        severity: Optional[DiagnosticSeverity] = None,
        code: Union[int, str, None] = None,
        source: Optional[str] = None,
        related_information: Optional[List[DiagnosticRelatedInformation]] = None,
    ) -> None:
        self._diagnostics.append(
            Diagnostic(
                range=range,
                message=message,
                severity=severity,
                code=code,
                code_description=None,
                source=source,
                tags=None,
                related_information=related_information,
            )
        )

    def _related_info_from_entry(self, entry: LibraryEntry) -> Optional[List[DiagnosticRelatedInformation]]:
        """Build related_information pointing to where an entry was first imported."""
        if entry.import_source:
            return [
                DiagnosticRelatedInformation(
                    location=Location(
                        uri=str(Uri.from_path(entry.import_source)),
                        range=entry.import_range,
                    ),
                    message="",
                )
            ]
        return None

    # ------------------------------------------------------------------
    #  Default libraries (BuiltIn etc.)
    # ------------------------------------------------------------------

    def _import_default_libraries(self) -> None:
        with self._logger.measure_time(
            lambda: f"importing default libraries for {self._source}", context_name="import"
        ):
            for library in DEFAULT_LIBRARIES:
                try:
                    library_doc, meta = self._imports_manager.get_libdoc_for_resolved_library_import(
                        library, (), (), self._base_dir, self._visible_variables
                    )
                    self._dependency_metas[_dependency_key("lib", meta, library)] = meta
                    entry = LibraryEntry(
                        name=library_doc.name,
                        import_name=library,
                        library_doc=library_doc,
                        args=(),
                        alias=None,
                    )
                    self._libraries[entry.alias or entry.name or entry.import_name] = entry
                    self._library_args[entry.alias or entry.name or entry.import_name] = ()

                    for err in library_doc.errors or []:
                        self._append_diagnostics(
                            range=Range.zero(),
                            message=f"Can't import default library '{library}': {err.message}",
                            severity=DiagnosticSeverity.ERROR,
                            source="Robot",
                            code=err.type_name,
                        )
                except (SystemExit, KeyboardInterrupt):
                    raise
                except BaseException as e:
                    self._append_diagnostics(
                        range=Range.zero(),
                        message=f"Can't import default library '{library}': {str(e) or type(e).__name__}",
                        severity=DiagnosticSeverity.ERROR,
                        source="Robot",
                        code=type(e).__qualname__,
                    )

    # ------------------------------------------------------------------
    #  Import dispatch loop (RF-style: iterate, dispatch, recurse)
    # ------------------------------------------------------------------

    def _handle_imports(
        self,
        imports: Iterable[Import],
        base_dir: str,
        *,
        top_level: bool = False,
        source: Optional[str] = None,
        parent_import: Optional[Import] = None,
        parent_source: Optional[str] = None,
    ) -> None:
        with self._logger.measure_time(
            lambda: f"loading imports for {self._source if top_level else source}",
            context_name="import",
        ):
            for imp in imports:
                self._dispatch_import(
                    imp,
                    base_dir,
                    top_level=top_level,
                    source=source,
                    parent_import=parent_import,
                    parent_source=parent_source,
                )

    def _dispatch_import(
        self,
        imp: Import,
        base_dir: str,
        *,
        top_level: bool,
        source: Optional[str] = None,
        parent_import: Optional[Import] = None,
        parent_source: Optional[str] = None,
    ) -> None:
        """Dispatch a single import by type with shared error handling."""
        name: Optional[str] = None
        try:
            if isinstance(imp, LibraryImport):
                if imp.name is None:
                    raise _NameSpaceError("Library setting requires value.")
                name = self._resolve_name(imp, "Library", base_dir)
                self._import_library(imp, name, base_dir, top_level=top_level, parent_import=parent_import)
            elif isinstance(imp, ResourceImport):
                if imp.name is None:
                    raise _NameSpaceError("Resource setting requires value.")
                name = self._resolve_name(imp, "Resource", base_dir)
                self._import_resource(
                    imp,
                    name,
                    base_dir,
                    top_level=top_level,
                    source=source,
                    parent_import=parent_import,
                    parent_source=parent_source,
                )
            elif isinstance(imp, VariablesImport):
                if imp.name is None:
                    raise _NameSpaceError("Variables setting requires value.")
                name = self._resolve_name(imp, "Variables", base_dir)
                self._import_variables(imp, name, base_dir, top_level=top_level)
            else:
                raise _NameSpaceError("Unknown import type.")
        except (SystemExit, KeyboardInterrupt):
            raise
        except BaseException as e:
            self._record_failed_import(imp, name, base_dir)

            effective_source = parent_source if parent_source else source
            if top_level:
                self._append_diagnostics(
                    range=imp.range,
                    message=str(e),
                    severity=_failed_import_severity(type(e).__qualname__),
                    source=DIAGNOSTICS_SOURCE_NAME,
                    code=_failed_import_code(imp, type(e).__qualname__, isinstance(e, ImportNotFoundError)),
                )
            elif parent_import is not None:
                self._append_diagnostics(
                    range=parent_import.range,
                    message="Import definition contains errors.",
                    severity=_failed_import_severity(type(e).__qualname__),
                    source=DIAGNOSTICS_SOURCE_NAME,
                    code=Error.IMPORT_CONTAINS_ERRORS,
                    related_information=(
                        [
                            DiagnosticRelatedInformation(
                                location=Location(str(Uri.from_path(effective_source)), imp.range),
                                message=str(e),
                            ),
                        ]
                        if effective_source
                        else None
                    ),
                )

    # ------------------------------------------------------------------
    #  Type-specific import methods (like RF: _import_library etc.)
    # ------------------------------------------------------------------

    def _record_dependency_meta(self, key: str, meta: Optional[Any]) -> None:
        # A None meta keeps the namespace out of the namespace cache, so a later
        # import of the same name (other arguments, alias) must not replace it.
        if key in self._dependency_metas and self._dependency_metas[key] is None:
            return
        self._dependency_metas[key] = meta

    def _import_library(
        self,
        imp: LibraryImport,
        name: str,
        base_dir: str,
        *,
        top_level: bool,
        parent_import: Optional[Import] = None,
    ) -> None:
        assert imp.name is not None

        args = self._resolve_args(imp, name, base_dir)
        library_doc, meta = self._imports_manager.get_libdoc_for_resolved_library_import(
            name,
            imp.args,
            args,
            base_dir,
            self._visible_variables,
            sentinel=self._sentinel,
            python_evaluation=self._imports_manager.python_evaluation_of(imp),
        )
        self._record_dependency_meta(_dependency_key("lib", meta, imp.name), meta)
        if library_doc.errors:
            self._record_failed_import(imp, name, base_dir)
        entry = LibraryEntry(
            name=library_doc.name,
            import_name=imp.name,
            library_doc=library_doc,
            args=imp.args,
            alias=imp.alias,
        )
        entry.import_range = imp.range
        entry.import_source = imp.source
        entry.alias_range = imp.alias_range
        self._import_entries[imp] = entry

        # BuiltIn override check
        if top_level and entry.name == BUILTIN_LIBRARY_NAME and entry.alias is None:
            self._append_diagnostics(
                range=entry.import_range,
                message=f'Library "{entry}" is not imported, because it would override the "BuiltIn" library.',
                severity=DiagnosticSeverity.INFORMATION,
                source=DIAGNOSTICS_SOURCE_NAME,
                related_information=self._related_info_from_entry(entry),
                code=Error.LIBRARY_OVERRIDES_BUILTIN,
            )
            return

        # Dedup check
        already_imported = next(
            (
                e
                for e in self._libraries.values()
                if (
                    same_file_id(e.library_doc.source_id, entry.library_doc.source_id)
                    or (e.library_doc.source_id is None and entry.library_doc.source_id is None)
                )
                and e.library_doc.member_name == entry.library_doc.member_name
                and e.alias == entry.alias
                and e.args == entry.args
            ),
            None,
        )
        key = entry.alias or entry.name or entry.import_name
        if already_imported is None and key not in self._libraries:
            self._libraries[key] = entry
            self._library_args[key] = args
        elif already_imported is None:
            self._report_ignored_library(imp, entry, key, args, top_level=top_level, parent_import=parent_import)
        elif top_level and already_imported.library_doc.source:
            self._append_diagnostics(
                range=entry.import_range,
                message=f'Library "{entry}" already imported.',
                severity=DiagnosticSeverity.INFORMATION,
                source=DIAGNOSTICS_SOURCE_NAME,
                related_information=self._related_info_from_entry(already_imported),
                code=Error.LIBRARY_ALREADY_IMPORTED,
            )

        # Empty library warning
        if (
            top_level
            and entry.library_doc.errors is None
            and len(entry.library_doc.keywords) == 0
            and not bool(entry.library_doc.has_listener)
        ):
            self._append_diagnostics(
                range=imp.range,
                message=f"Imported library '{imp.name}' contains no keywords.",
                severity=DiagnosticSeverity.WARNING,
                source=DIAGNOSTICS_SOURCE_NAME,
                code=Error.LIBRARY_CONTAINS_NO_KEYWORDS,
            )

        if top_level:
            self._report_entry_errors(imp, entry)

    def _report_ignored_library(
        self,
        imp: LibraryImport,
        entry: LibraryEntry,
        key: str,
        args: Tuple[Any, ...],
        *,
        top_level: bool,
        parent_import: Optional[Import] = None,
    ) -> None:
        """Report a library import that is ignored because another import uses its name.

        Robot Framework warns about it since 7.4 when the earlier import is
        another library or the same library with other arguments. An import of
        a resource file is reported at the analyzed file's import of it.
        """
        if RF_VERSION < (7, 4) or not (top_level or (parent_import is not None and imp.source)):
            return

        earlier = self._libraries[key]
        # Robot Framework reports an import that fails to load as an error and never registers it
        if earlier.library_doc.errors or entry.library_doc.errors:
            return

        if earlier.name != entry.name:
            reason = f'another library with name "{key}" is already imported'
        elif self._library_args[key] != args:
            reason = f'library "{key}" is already imported with different arguments'
        else:
            return

        related = self._related_info_from_entry(earlier) or []
        if top_level:
            at = imp.range
            message = f'Library "{imp.name}" is not imported, because {reason}.'
        else:
            assert parent_import is not None
            assert imp.source
            at = parent_import.range
            message = f'Library "{imp.name}" in "{Path(imp.source).name}" is not imported, because {reason}.'
            ignored = Location(uri=str(Uri.from_path(imp.source)), range=imp.range)
            related.insert(0, DiagnosticRelatedInformation(location=ignored, message=""))

        self._append_diagnostics(
            range=at,
            message=message,
            severity=DiagnosticSeverity.WARNING,
            source=DIAGNOSTICS_SOURCE_NAME,
            related_information=related or None,
            code=Error.LIBRARY_IMPORT_IGNORED,
        )

    def _import_resource(
        self,
        imp: ResourceImport,
        name: str,
        base_dir: str,
        *,
        top_level: bool,
        source: Optional[str] = None,
        parent_import: Optional[Import] = None,
        parent_source: Optional[str] = None,
    ) -> None:
        assert imp.name is not None

        resource_doc, meta = self._imports_manager.get_resource_doc_for_resolved_resource_import(
            name, base_dir, sentinel=self._sentinel
        )
        if resource_doc.source is not None:
            # setdefault: on re-imports of the same resource the meta captured
            # with the first (analyzed) doc wins.
            self._dependency_metas.setdefault(f"res:{resource_doc.source}", meta)
        entry = ResourceEntry(
            name=resource_doc.name,
            import_name=imp.name,
            library_doc=resource_doc,
            imports=resource_doc.resource_imports,
            variables=resource_doc.resource_variables,
        )
        source_fid = entry.library_doc.source_id

        # Circular self-import check
        if same_file_id(self._source_id, source_fid):
            if parent_import:
                self._append_diagnostics(
                    range=parent_import.range,
                    message=f"Possible circular import detected, Resource file"
                    f"'{Path(self._source).name}' "
                    "might reference itself directly or through other resource files",
                    severity=DiagnosticSeverity.INFORMATION,
                    source=DIAGNOSTICS_SOURCE_NAME,
                    related_information=(
                        [
                            DiagnosticRelatedInformation(
                                location=Location(
                                    str(Uri.from_path(imp.source)),
                                    imp.range,
                                ),
                                message=f"'{Path(self._source).name}' is also imported here.",
                            )
                        ]
                        if imp.source
                        else None
                    ),
                    code=Error.POSSIBLE_CIRCULAR_IMPORT,
                )
            else:
                self._append_diagnostics(
                    range=imp.range,
                    message=f"Circular import detected, Resource file '{imp.name}' is importing itself",
                    severity=DiagnosticSeverity.INFORMATION,
                    source=DIAGNOSTICS_SOURCE_NAME,
                    code=Error.CIRCULAR_IMPORT,
                )
            return

        # Robot Framework refuses the file: the import keeps its entry for navigation, but nothing of the file
        # reaches the scope or the keyword lookup
        if resource_doc.import_error is not None:
            entry.import_range = imp.range
            entry.import_source = imp.source
            self._import_entries[imp] = entry
            raise DataError(resource_doc.import_error.message)

        # Already imported check
        already_imported = next(
            (
                v
                for v in self._resources.values()
                if v.library_doc.source_id is not None and same_file_id(v.library_doc.source_id, source_fid)
            ),
            None,
        )
        if already_imported is not None:
            # the statement keeps its own entry, like a repeated library or variables import
            entry.import_range = imp.range
            entry.import_source = imp.source
            self._import_entries[imp] = entry

            self._logger.debug(lambda: f"Resource '{imp.name}' already imported.", context_name="import")
            if top_level:
                self._append_diagnostics(
                    range=imp.range,
                    message=f"Resource '{imp.name}' already imported.",
                    severity=DiagnosticSeverity.INFORMATION,
                    source=DIAGNOSTICS_SOURCE_NAME,
                    related_information=self._related_info_from_entry(already_imported),
                    code=Error.RESOURCE_ALREADY_IMPORTED,
                )
            return

        # Register
        assert entry.library_doc.source is not None
        entry.import_range = imp.range
        entry.import_source = imp.source
        self._import_entries[imp] = entry
        self._resources[entry.library_doc.source] = entry

        # Scope growth from resource variables
        if entry.variables:
            self._add_variables(entry.variables)

        # Recurse into resource's imports (ALL types, like RF)
        try:
            self._handle_imports(
                entry.imports,
                str(Path(entry.library_doc.source).parent),
                source=entry.library_doc.source,
                parent_import=imp if top_level else parent_import,
                parent_source=parent_source if top_level else source,
            )
        except (SystemExit, KeyboardInterrupt):
            raise
        except BaseException as e:
            if top_level:
                self._append_diagnostics(
                    range=entry.import_range,
                    message=str(e) or type(entry).__name__,
                    severity=DiagnosticSeverity.ERROR,
                    source=DIAGNOSTICS_SOURCE_NAME,
                    code=type(e).__qualname__,
                )

        # Empty resource warning
        if (
            top_level
            and not entry.library_doc.errors
            and not entry.imports
            and not entry.variables
            and not entry.library_doc.keywords
        ):
            self._append_diagnostics(
                range=imp.range,
                message=f"Imported resource file '{imp.name}' is empty.",
                severity=DiagnosticSeverity.WARNING,
                source=DIAGNOSTICS_SOURCE_NAME,
                code=Error.RESOURCE_EMPTY,
            )

        if top_level:
            self._report_entry_errors(imp, entry)

    def _import_variables(self, imp: VariablesImport, name: str, base_dir: str, *, top_level: bool) -> None:
        assert imp.name is not None

        library_doc, meta = self._imports_manager.get_libdoc_for_resolved_variables_import(
            name,
            imp.args,
            self._resolve_args(imp, name, base_dir),
            base_dir,
            self._visible_variables,
            sentinel=self._sentinel,
            python_evaluation=self._imports_manager.python_evaluation_of(imp),
        )
        self._record_dependency_meta(_dependency_key("var", meta, imp.name), meta)
        if library_doc.errors:
            self._record_failed_import(imp, name, base_dir)
        entry = VariablesEntry(
            name=library_doc.name,
            import_name=imp.name,
            library_doc=library_doc,
            args=imp.args,
            variables=library_doc.variables,
        )
        entry.import_range = imp.range
        entry.import_source = imp.source
        self._import_entries[imp] = entry

        # Dedup check
        already_imported = next(
            (
                e
                for e in self._variables_imports.values()
                if (
                    same_file_id(e.library_doc.source_id, entry.library_doc.source_id)
                    or (e.library_doc.source_id is None and entry.library_doc.source_id is None)
                )
                and e.alias == entry.alias
                and e.args == entry.args
            ),
            None,
        )
        if already_imported is None and entry.library_doc is not None and entry.library_doc.source_or_origin:
            self._variables_imports[entry.library_doc.source_or_origin] = entry
            if entry.variables:
                self._add_variables(entry.variables)
        elif top_level and already_imported and already_imported.library_doc.source:
            self._append_diagnostics(
                range=entry.import_range,
                message=f'Variables "{entry}" already imported.',
                severity=DiagnosticSeverity.INFORMATION,
                source=DIAGNOSTICS_SOURCE_NAME,
                related_information=self._related_info_from_entry(already_imported),
                code=Error.VARIABLES_ALREADY_IMPORTED,
            )

        if top_level:
            self._report_entry_errors(imp, entry)

    # ------------------------------------------------------------------
    #  Shared error reporting for library_doc.errors
    # ------------------------------------------------------------------

    def _report_entry_errors(self, imp: Import, entry: LibraryEntry) -> None:
        """Report library_doc.errors for a resolved entry (top-level only)."""
        if entry.library_doc.source is not None and entry.library_doc.errors:
            if any(err.source and Path(err.source).is_absolute() for err in entry.library_doc.errors):
                self._append_diagnostics(
                    range=imp.range,
                    message="Import definition contains errors.",
                    severity=DiagnosticSeverity.ERROR,
                    source=DIAGNOSTICS_SOURCE_NAME,
                    related_information=[
                        DiagnosticRelatedInformation(
                            location=Location(
                                uri=str(Uri.from_path(err.source)),
                                range=Range(
                                    start=Position(
                                        line=(
                                            err.line_no - 1
                                            if err.line_no is not None
                                            else max(
                                                entry.library_doc.line_no,
                                                0,
                                            )
                                        ),
                                        character=0,
                                    ),
                                    end=Position(
                                        line=(
                                            err.line_no - 1
                                            if err.line_no is not None
                                            else max(
                                                entry.library_doc.line_no,
                                                0,
                                            )
                                        ),
                                        character=0,
                                    ),
                                ),
                            ),
                            message=err.message,
                        )
                        for err in entry.library_doc.errors
                        if err.source is not None
                    ],
                    code=Error.IMPORT_CONTAINS_ERRORS,
                )
            for err in filter(
                lambda e: e.source is None or not Path(e.source).is_absolute(),
                entry.library_doc.errors,
            ):
                self._append_diagnostics(
                    range=imp.range,
                    message=err.message,
                    severity=_failed_import_severity(err.type_name),
                    source=DIAGNOSTICS_SOURCE_NAME,
                    code=_failed_import_code(imp, err.type_name),
                )
        elif entry.library_doc.errors is not None:
            for err in entry.library_doc.errors:
                self._append_diagnostics(
                    range=imp.range,
                    message=err.message,
                    severity=_failed_import_severity(err.type_name),
                    source=DIAGNOSTICS_SOURCE_NAME,
                    code=_failed_import_code(imp, err.type_name),
                )

        if entry.library_doc.loaded_without_arguments:
            self._append_diagnostics(
                range=imp.range,
                message=(
                    f"Keywords of library '{entry.library_doc.name}' come from loading it without arguments, "
                    "because loading it with the import's arguments failed."
                ),
                severity=DiagnosticSeverity.INFORMATION,
                source=DIAGNOSTICS_SOURCE_NAME,
                code=Error.LIBRARY_LOADED_WITHOUT_ARGUMENTS,
            )
