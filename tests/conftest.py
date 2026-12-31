"""Tests never contact FBR, never use a law that the app downloaded on this computer, and never touch the mistakes in the real MongoDB."""
from itertools import count
from types import SimpleNamespace

import pytest

from src import local_mode, memory, news, slip_model, updates


class FakeCollection:
    """The few MongoDB calls that src/memory.py makes, on a list."""
    def __init__(self):
        self.rows, self.ids = [], count(1)
        self.database = SimpleNamespace(client=SimpleNamespace(admin=SimpleNamespace(command=lambda name: None)))

    def _match(self, query):
        return [r for r in self.rows if all(r.get(k) == v for k, v in query.items())]

    def replace_one(self, query, document, upsert):
        for row in self._match(query):
            self.rows.remove(row)
        self.rows.append({"_id": next(self.ids), **document})

    def find(self, query):
        return SimpleNamespace(sort=lambda key, way: sorted(self._match(query), key=lambda r: r[key], reverse=way < 0))

    def delete_one(self, query):
        self.rows.remove(self._match(query)[0])


@pytest.fixture(autouse=True)
def no_updates(monkeypatch, tmp_path):
    monkeypatch.setattr(updates, "FOLDER", tmp_path / "updates")
    monkeypatch.setattr(updates, "check_daily", lambda: None)
    monkeypatch.setattr(news, "check_daily", lambda: None)


@pytest.fixture(autouse=True)
def mongo(monkeypatch, tmp_path):
    """An empty database, and no models learned on this computer."""
    found = FakeCollection()
    monkeypatch.setattr(memory, "_connect", lambda uri: found)
    monkeypatch.setitem(memory._down, "until", 0.0)
    monkeypatch.setattr(local_mode, "LEARNED", tmp_path / "learned" / "model.npz")
    monkeypatch.setattr(slip_model, "LEARNED", tmp_path / "learned" / "slip_model.npz")
    clear = lambda: (local_mode._load.cache_clear(), slip_model._weights.cache_clear())
    clear()
    yield found
    clear()
