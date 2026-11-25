import pytest

from tests.support import Task


@pytest.fixture(autouse=True)
def isolated_home(tmp_path, monkeypatch):
    directory = tmp_path / "home"
    directory.mkdir()
    monkeypatch.setenv("HOME", str(directory))
    monkeypatch.setenv("GIT_CONFIG_NOSYSTEM", "1")


@pytest.fixture
def task(tmp_path):
    return Task(tmp_path / "project")


@pytest.fixture
def direct(tmp_path):
    t = Task(tmp_path / "project", mode="bug-review", scope=["stock.py"])
    t.direct()
    return t
