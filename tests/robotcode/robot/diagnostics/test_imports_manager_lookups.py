"""Tests that the imports manager looks up the file of an import whose name has its variables replaced as it looks up
a name written out."""

from pathlib import Path
from typing import Any, Iterator, Type

import pytest
from pytest_mock import MockerFixture

from robotcode.core.documents_manager import DocumentsManager
from robotcode.robot.diagnostics.entities import Import, LibraryImport, ResourceImport, VariablesImport
from robotcode.robot.diagnostics.imports_manager import ImportsManager


@pytest.fixture
def imports_manager(tmp_path: Path, mocker: MockerFixture) -> Iterator[ImportsManager]:
    manager = ImportsManager(
        DocumentsManager(), None, mocker.MagicMock(), tmp_path, {}, [], None, [], [], [], [], tmp_path
    )
    yield manager

    manager.data_cache.close()


def _import(import_type: Type[Import], name: str) -> Any:
    return import_type(
        line_no=1, col_offset=0, end_line_no=1, end_col_offset=10, source=None, name=name, name_token=None
    )


@pytest.mark.parametrize(
    ("import_type", "file"),
    [
        pytest.param(ResourceImport, "k.resource", id="resource file"),
        pytest.param(LibraryImport, "MyLib.py", id="library file"),
        pytest.param(VariablesImport, "vars.py", id="variable file"),
    ],
)
def test_a_path_with_dot_dot_is_the_normalized_file(
    imports_manager: ImportsManager, tmp_path: Path, import_type: Type[Import], file: str
) -> None:
    (tmp_path / "tests").mkdir()
    (tmp_path / file).write_text("", encoding="utf-8")
    # `${CURDIR}/../<file>` in tests/suite.robot
    name = f"{tmp_path / 'tests'}/../{file}"

    assert imports_manager.find_import_source(_import(import_type, file), name, str(tmp_path / "tests")) == str(
        tmp_path / file
    )
