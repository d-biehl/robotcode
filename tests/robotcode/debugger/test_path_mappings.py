import sys
from pathlib import PureWindowsPath
from typing import Iterator, List

import pytest

from robotcode.debugger.debugger import Debugger, PathMapping

pytestmark = pytest.mark.skipif(
    sys.platform == "win32", reason="the debuggee runs inside a WSL distribution, whose paths are POSIX paths"
)

# the pairs that the IntelliJ plugin sends for a run inside the WSL distribution "Ubuntu", the longest remote root first
WSL_PAIRS = [PathMapping("C:\\", "/mnt/c/"), PathMapping("\\\\wsl.localhost\\Ubuntu\\", "/")]


@pytest.fixture
def debugger() -> Iterator[Debugger]:
    debugger = Debugger.instance
    saved: List[PathMapping] = debugger.path_mappings
    try:
        yield debugger
    finally:
        debugger.path_mappings = saved


def test_files_inside_the_distribution_and_on_a_drive_get_the_ides_paths(debugger: Debugger) -> None:
    debugger.path_mappings = WSL_PAIRS

    assert str(debugger.map_path_to_client("/home/u/p/a.robot")) == "\\\\wsl.localhost\\Ubuntu\\home\\u\\p\\a.robot"
    assert str(debugger.map_path_to_client("/mnt/c/w/a.robot")) == "C:\\w\\a.robot"


def test_a_mapped_path_equals_a_breakpoint_path_of_the_ide_in_another_case(debugger: Debugger) -> None:
    debugger.path_mappings = WSL_PAIRS

    assert debugger.map_path_to_client("/home/u/p/a.robot") == PureWindowsPath(
        "\\\\WSL.localhost\\Ubuntu\\home\\u\\p\\a.robot"
    )


def test_the_first_pair_that_contains_a_path_wins(debugger: Debugger) -> None:
    debugger.path_mappings = list(reversed(WSL_PAIRS))

    assert str(debugger.map_path_to_client("/mnt/c/w/a.robot")) == "\\\\wsl.localhost\\Ubuntu\\mnt\\c\\w\\a.robot"
