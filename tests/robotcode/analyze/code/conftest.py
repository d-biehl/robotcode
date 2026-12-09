from typing import Iterator

import pytest


@pytest.fixture(scope="module")
def analysis_cache_of_the_module(tmp_path_factory: pytest.TempPathFactory) -> Iterator[None]:
    """One analysis cache for the tests of a module, so that Robot Framework's own libraries such as `BuiltIn` are
    loaded once per module and not in every test.

    The files a test writes are not cached, as they are younger than 2 seconds, so each test still analyzes its own
    project.
    """
    with pytest.MonkeyPatch.context() as monkeypatch:
        monkeypatch.setenv("ROBOTCODE_CACHE_DIR", str(tmp_path_factory.mktemp("analysis-cache")))
        yield
