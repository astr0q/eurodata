import pytest

from eurodata import http


@pytest.fixture(autouse=True)
def private_cache(tmp_path, monkeypatch):
    """No test reads or writes the user's real cache."""
    monkeypatch.setattr(http, "CACHE_DIR", tmp_path / "cache")
