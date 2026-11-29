"""Acceptance tests for the internal `--path-mapping` option with `robotcode discover`.

An IDE client passes its file URI roots and the local paths they stand for, so that `discover` reports and reads
locations in the client's form.
"""

import importlib
import json
import shutil
from pathlib import Path
from typing import Any, Iterator, List

import pytest
from click.testing import CliRunner as _ClickCliRunner

from robotcode.cli import robotcode as _robotcode_group
from robotcode.core.uri import set_path_mappings

from .conftest import SUITES_DIR, walk_test_items

CLIENT_ROOT = "file://client.example/share/"


@pytest.fixture(autouse=True)
def _reset_process_state(monkeypatch: pytest.MonkeyPatch) -> Iterator[None]:
    # the in-process runner keeps the documents that an earlier invocation read from stdin
    monkeypatch.setattr(importlib.import_module("robotcode.runner.cli.discover.discover"), "_stdin_data", None)
    yield
    set_path_mappings([])


@pytest.fixture
def suite_copy(tmp_path: Path) -> Path:
    folder = tmp_path / "suite"
    folder.mkdir()
    shutil.copy(SUITES_DIR / "flat.robot", folder / "flat.robot")
    return folder


def _discover(tmp_path: Path, *global_args: str, path: Path, stdin: str = "") -> Any:
    args = [
        "--no-color",
        "--no-pager",
        "--root",
        str(tmp_path),
        "--format",
        "json",
        *global_args,
        "discover",
        "--no-diagnostics",
        *(["--read-from-stdin"] if stdin else []),
        "all",
        str(path),
    ]
    result = _ClickCliRunner().invoke(_robotcode_group, args, input=stdin or None)
    assert result.exit_code == 0, f"{args}\n{result.stdout}\n{result.stderr}"
    return json.loads(result.stdout)


def _uris(item: Any) -> List[str]:
    found = [item["uri"]] if item.get("uri") else []
    for child in item.get("children") or []:
        found.extend(_uris(child))
    return found


def test_items_carry_the_client_uris(tmp_path: Path, suite_copy: Path) -> None:
    data = _discover(tmp_path, "--path-mapping", f"{CLIENT_ROOT}={tmp_path.as_posix()}/", path=suite_copy)

    uris = _uris(data["items"][0])
    assert uris
    assert all(uri.startswith(CLIENT_ROOT) for uri in uris), uris


def test_unsaved_document_under_its_client_uri_is_used(tmp_path: Path, suite_copy: Path) -> None:
    stdin = json.dumps({f"{CLIENT_ROOT}suite/flat.robot": "*** Test Cases ***\nUnsaved Test\n    No Operation\n"})

    data = _discover(tmp_path, "--path-mapping", f"{CLIENT_ROOT}={tmp_path.as_posix()}/", path=suite_copy, stdin=stdin)

    assert [leaf["name"] for leaf in walk_test_items(data["items"][0])] == ["Unsaved Test"]


def test_without_the_option_the_output_is_unchanged(tmp_path: Path, suite_copy: Path) -> None:
    mapped = _discover(tmp_path, "--path-mapping", f"{CLIENT_ROOT}={tmp_path.as_posix()}/", path=suite_copy)
    plain = _discover(tmp_path, path=suite_copy)

    assert not any(uri.startswith(CLIENT_ROOT) for uri in _uris(plain["items"][0]))
    assert len(_uris(plain["items"][0])) == len(_uris(mapped["items"][0]))


def test_value_without_equals_sign_is_a_usage_error(tmp_path: Path, suite_copy: Path) -> None:
    result = _ClickCliRunner().invoke(
        _robotcode_group, ["--path-mapping", "nonsense", "discover", "all", str(suite_copy)]
    )

    assert result.exit_code == 2
    assert "CLIENT_URI_ROOT=LOCAL_PATH_ROOT" in result.output
