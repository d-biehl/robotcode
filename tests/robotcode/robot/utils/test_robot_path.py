"""Tests that the files of imports are looked up as Robot Framework looks them up."""

from pathlib import Path

import pytest

from robotcode.robot.utils.robot_path import ImportNotFoundError, find_file_ex


def test_an_absolute_path_is_normalized(tmp_path: Path) -> None:
    (tmp_path / "sub").mkdir()
    (tmp_path / "k.resource").write_text("", encoding="utf-8")

    assert find_file_ex(f"{tmp_path / 'sub'}/../k.resource") == str(tmp_path / "k.resource")


def test_a_relative_path_is_found_from_the_base_directory(tmp_path: Path) -> None:
    (tmp_path / "sub").mkdir()
    (tmp_path / "k.resource").write_text("", encoding="utf-8")

    assert find_file_ex("../k.resource", str(tmp_path / "sub")) == str(tmp_path / "k.resource")


def test_a_missing_file_names_the_path_as_written(tmp_path: Path) -> None:
    with pytest.raises(ImportNotFoundError, match=r"Resource file 'missing\.resource' does not exist\."):
        find_file_ex("missing.resource", str(tmp_path), "Resource")


def test_a_file_in_a_directory_added_to_the_python_path_later_is_found(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    (tmp_path / "base").mkdir()
    (tmp_path / "lib").mkdir()
    (tmp_path / "lib" / "MyLib.py").write_text("", encoding="utf-8")
    with pytest.raises(ImportNotFoundError):
        find_file_ex("MyLib.py", str(tmp_path / "base"), "Library")

    monkeypatch.syspath_prepend(str(tmp_path / "lib"))

    assert find_file_ex("MyLib.py", str(tmp_path / "base"), "Library") == str(tmp_path / "lib" / "MyLib.py")
