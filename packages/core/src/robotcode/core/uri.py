from __future__ import annotations

import os
import re
import sys
from dataclasses import astuple, dataclass, fields
from pathlib import Path
from typing import Any, Iterable, Iterator, Mapping, Optional, Union, overload
from urllib import parse

from .utils.path import normalized_path

_IS_WIN = sys.platform == "win32"

_RE_DRIVE_LETTER_PATH = re.compile(r"^\/[a-zA-Z]:")

_DEFAULT_SCHEME = "file"


class InvalidUriError(Exception):
    pass


@dataclass(frozen=True)
class PathMapping:
    """A root of the client's file URIs, such as `file://wsl.localhost/Ubuntu/`, and the local path it stands for,
    such as `/`."""

    client_root: str
    local_root: str


@dataclass(frozen=True)
class _ParsedPathMapping:
    client_root: str
    scheme: str
    netloc: str
    segments: tuple[str, ...]
    local_root: str


_path_mappings: list[_ParsedPathMapping] = []


def _segments(path: str) -> list[str]:
    return [s for s in path.split("/") if s]


def set_path_mappings(mappings: Iterable[PathMapping]) -> None:
    """Sets the path mappings of this process. A client URI below a client root becomes a path below its local root,
    and a path below a local root becomes a URI below its client root; the longest root wins."""
    parsed = []
    for m in mappings:
        client_root = m.client_root if m.client_root.endswith("/") else m.client_root + "/"
        parts = parse.urlparse(client_root)
        local_root = m.local_root.replace("\\", "/")
        if not local_root.endswith("/"):
            local_root += "/"
        parsed.append(
            _ParsedPathMapping(
                client_root,
                parts.scheme.lower(),
                parse.unquote(parts.netloc).lower(),
                tuple(s.lower() for s in _segments(parse.unquote(parts.path))),
                local_root,
            )
        )
    _path_mappings[:] = parsed


def _client_to_local(scheme: str, netloc: str, path: str) -> Optional[str]:
    segments = _segments(path)
    lowered = [s.lower() for s in segments]
    best: Optional[_ParsedPathMapping] = None
    for m in _path_mappings:
        if (
            m.scheme == scheme.lower()
            and m.netloc == netloc.lower()
            and tuple(lowered[: len(m.segments)]) == m.segments
            and (best is None or len(m.segments) > len(best.segments))
        ):
            best = m
    if best is None:
        return None
    return best.local_root + "/".join(segments[len(best.segments) :])


def _local_to_client(path: str) -> Optional[str]:
    best: Optional[_ParsedPathMapping] = None
    for m in _path_mappings:
        if (path + "/").startswith(m.local_root) and (best is None or len(m.local_root) > len(best.local_root)):
            best = m
    if best is None:
        return None
    return best.client_root + parse.quote(path[len(best.local_root) :])


@dataclass
class _Parts:
    scheme: str = _DEFAULT_SCHEME
    netloc: str = ""
    path: str = ""
    params: str = ""
    query: str = ""
    fragment: str = ""

    def __iter__(self) -> Iterator[str]:
        yield from astuple(self)

    def __hash__(self) -> int:
        return hash(
            (
                self.scheme,
                self.netloc,
                self.path,
                self.params,
                self.query,
                self.fragment,
            )
        )


class Uri(Mapping[str, str]):
    _parts: _Parts

    @overload
    def __init__(self, uri_str: str): ...

    @overload
    def __init__(
        self,
        *,
        scheme: Optional[str] = None,
        netloc: Optional[str] = None,
        path: Optional[str] = None,
        params: Optional[str] = None,
        query: Optional[str] = None,
        fragment: Optional[str] = None,
    ): ...

    def __init__(
        self,
        uri_str: Optional[str] = None,
        *,
        scheme: Optional[str] = None,
        netloc: Optional[str] = None,
        path: Optional[str] = None,
        params: Optional[str] = None,
        query: Optional[str] = None,
        fragment: Optional[str] = None,
    ) -> None:
        super().__init__()

        if uri_str is not None:
            self._parts = _Parts(*parse.urlparse(uri_str))
        else:
            self._parts = _Parts()

        if scheme is not None:
            self._parts.scheme = scheme
        if netloc is not None:
            self._parts.netloc = netloc
        if path is not None:
            self._parts.path = path
        if params is not None:
            self._parts.params = params
        if query is not None:
            self._parts.query = query
        if fragment is not None:
            self._parts.fragment = fragment

        self._parts.scheme = self._parts.scheme or _DEFAULT_SCHEME

        self._path: Optional[Path] = None

    def __str__(self) -> str:
        return parse.urlunparse(tuple(self._parts))

    def __repr__(self) -> str:
        return f"{type(self).__name__}({parse.urlunparse(tuple(self._parts))!r})"

    def to_path(self) -> Path:
        if self._path is None:
            self._path = Path(self._to_path_str())

        return self._path

    def _to_path_str(self) -> str:
        """Returns the filesystem path of the given URI.
        Will handle UNC paths and normalize windows drive letters to lower-case. Also
        uses the platform specific path separator. Will *not* validate the path for
        invalid characters and semantics. Will *not* look at the scheme of this URI.
        """
        # scheme://netloc/path;parameters?query#fragment
        netloc = parse.unquote(self.netloc)
        path = parse.unquote(self.path)

        if self._parts.scheme not in ["file", "untitled"]:
            raise InvalidUriError(f"Invalid URI scheme '{self!s}'.")

        mapped = (
            _client_to_local(self._parts.scheme, netloc, path)
            if _path_mappings and self._parts.scheme == "file"
            else None
        )
        if mapped is not None:
            value = mapped

        elif netloc and self._parts.scheme == "file":
            # unc path: file://shares/c$/far/boo
            value = "//{}{}".format(netloc, path or "")

        elif _RE_DRIVE_LETTER_PATH.match(path):
            # windows drive letter: file:///C:/far/boo
            value = path[1].lower() + path[2:]

        else:
            # Other path
            value = path

        if _IS_WIN:
            return value.replace("/", "\\")

        return value

    @property
    def scheme(self) -> str:
        return self._parts.scheme

    @property
    def netloc(self) -> str:
        return self._parts.netloc

    @property
    def path(self) -> str:
        return self._parts.path

    @property
    def params(self) -> str:
        return self._parts.params

    @property
    def query(self) -> str:
        return self._parts.query

    @property
    def fragment(self) -> str:
        return self._parts.fragment

    @staticmethod
    def from_path(path: Union[str, Path, os.PathLike[str]]) -> Uri:
        if _path_mappings:
            mapped = _local_to_client(Path(path).as_posix())
            if mapped is not None:
                return Uri(mapped)

        result = Uri(Path(path).as_uri())

        result._parts.path = parse.quote(parse.unquote(result._parts.path))
        return result

    def __eq__(self, o: object) -> bool:
        if isinstance(o, type(self)):
            return o._parts == self._parts

        return super().__eq__(o)

    def __hash__(self) -> int:
        return hash((type(self), self._parts))

    def __getitem__(self, k: str) -> Any:
        if any(e for e in fields(self._parts) if e.name == k):
            return getattr(self._parts, k)
        raise KeyError(k)

    def __len__(self) -> int:
        return len(fields(self._parts))

    def __iter__(self) -> Iterator[str]:
        for f in fields(self._parts):
            yield f.name

    def normalized(self) -> Uri:
        if self.scheme == "file":
            return Uri.from_path(normalized_path(self.to_path()))

        return Uri(str(self))

    def change(
        self,
        *,
        scheme: Optional[str] = None,
        netloc: Optional[str] = None,
        path: Optional[str] = None,
        params: Optional[str] = None,
        query: Optional[str] = None,
        fragment: Optional[str] = None,
    ) -> Uri:
        return Uri(
            scheme=scheme if scheme is not None else self.scheme,
            netloc=netloc if netloc is not None else self.netloc,
            path=path if path is not None else self.path,
            params=params if params is not None else self.params,
            query=query if query is not None else self.query,
            fragment=fragment if fragment is not None else self.fragment,
        )
