import sys
from pathlib import Path
from typing import Iterator

import pytest

from robotcode.core.uri import PathMapping, Uri, set_path_mappings

POSIX_ONLY = pytest.mark.skipif(
    sys.platform == "win32", reason="the local side of these round trips is a POSIX path, as inside WSL"
)

WSL = PathMapping("file://wsl.localhost/Ubuntu/", "/")
WSL_DOLLAR = PathMapping("file://wsl$/Ubuntu/", "/")
DRIVE_C = PathMapping("file:///C:/", "/mnt/c/")


@pytest.fixture(autouse=True)
def _reset_path_mappings() -> Iterator[None]:
    yield
    set_path_mappings([])


def test_client_uri_of_the_distribution_maps_to_its_path() -> None:
    set_path_mappings([WSL])

    assert Uri("file://wsl.localhost/Ubuntu/home/u/p/a.robot").to_path().as_posix() == "/home/u/p/a.robot"


def test_path_maps_to_the_client_uri_of_the_distribution() -> None:
    set_path_mappings([WSL])

    assert str(Uri.from_path("/home/u/p/a.robot")) == "file://wsl.localhost/Ubuntu/home/u/p/a.robot"


def test_wsl_dollar_root_keeps_its_prefix() -> None:
    set_path_mappings([WSL_DOLLAR])

    assert Uri("file://wsl$/Ubuntu/home/u/a.robot").to_path().as_posix() == "/home/u/a.robot"
    assert str(Uri.from_path("/home/u/a.robot")) == "file://wsl$/Ubuntu/home/u/a.robot"


def test_client_root_is_compared_without_case() -> None:
    set_path_mappings([WSL])

    assert Uri("file://WSL.localhost/ubuntu/home/u/a.robot").to_path().as_posix() == "/home/u/a.robot"


@pytest.mark.parametrize("uri", ["file:///c:/work/a.robot", "file:///C:/work/a.robot", "file:///c%3A/work/a.robot"])
def test_drive_uri_maps_below_the_mount_folder(uri: str) -> None:
    set_path_mappings([WSL, DRIVE_C])

    assert Uri(uri).to_path().as_posix() == "/mnt/c/work/a.robot"


def test_path_below_the_mount_folder_maps_to_the_drive_uri() -> None:
    set_path_mappings([WSL, DRIVE_C])

    assert str(Uri.from_path("/mnt/c/work/a.robot")) == "file:///C:/work/a.robot"


def test_longest_local_root_wins() -> None:
    set_path_mappings([WSL, DRIVE_C])

    assert str(Uri.from_path("/mnt/c/x")) == "file:///C:/x"
    assert str(Uri.from_path("/mnt/cx/y")) == "file://wsl.localhost/Ubuntu/mnt/cx/y"


def test_space_is_percent_encoded() -> None:
    set_path_mappings([WSL])

    assert str(Uri.from_path("/home/u/robot project/a.robot")) == (
        "file://wsl.localhost/Ubuntu/home/u/robot%20project/a.robot"
    )
    assert Uri("file://wsl.localhost/Ubuntu/home/u/robot%20project/a.robot").to_path().as_posix() == (
        "/home/u/robot project/a.robot"
    )


def test_uri_outside_every_client_root_is_not_mapped() -> None:
    set_path_mappings([WSL])

    assert Uri("file://wsl.localhost/Debian/home/u/a.robot").to_path().as_posix() == (
        "//wsl.localhost/Debian/home/u/a.robot"
    )


def test_without_mappings_nothing_changes() -> None:
    assert Uri("file://wsl.localhost/Ubuntu/home/u/a.robot").to_path().as_posix() == (
        "//wsl.localhost/Ubuntu/home/u/a.robot"
    )
    assert Uri.from_path(Path(__file__)).to_path() == Uri(Path(__file__).as_uri()).to_path()


@POSIX_ONLY
def test_without_mappings_from_path_is_unchanged_on_posix() -> None:
    assert str(Uri.from_path("/home/u/robot project/a.robot")) == "file:///home/u/robot%20project/a.robot"
    assert Uri("file:///home/u/a.robot").to_path() == Path("/home/u/a.robot")


@POSIX_ONLY
@pytest.mark.parametrize(
    "uri",
    [
        "file://wsl.localhost/Ubuntu/home/u/p/a.robot",
        "file://wsl.localhost/Ubuntu/home/u/robot%20project/a.robot",
        "file:///C:/work/a.robot",
    ],
)
def test_normalized_round_trip(uri: str) -> None:
    set_path_mappings([WSL, DRIVE_C])

    assert str(Uri(uri).normalized()) == uri


@POSIX_ONLY
def test_normalized_round_trip_writes_the_drive_as_the_client_does() -> None:
    set_path_mappings([WSL, DRIVE_C])

    assert str(Uri("file:///c:/work/a.robot").normalized()) == "file:///C:/work/a.robot"
