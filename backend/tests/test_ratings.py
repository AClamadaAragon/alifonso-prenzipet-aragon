import asyncio

from fastapi.testclient import TestClient

from app.auth import AuthenticatedUser, current_user
from app.main import app
from app.storage import Store


def fake_store(rows, mine, calls):
    store = Store.__new__(Store)

    async def fake_request(method, table, *, params=None, payload=None, prefer=None):
        calls.append((method, table, params, payload, prefer))
        assert table == "ratings"
        if method == "POST":
            return [payload]
        return mine if params and "user_id" in params else rows

    store.request = fake_request
    return store


def test_rating_summary_average_count_and_my_vote():
    calls = []
    store = fake_store([{"shields": 5}, {"shields": 4}, {"shields": 4}], [{"shields": 4}], calls)
    result = asyncio.run(store.rating_summary("user-1"))
    assert result == {"average": 4.3, "count": 3, "my_shields": 4}
    # Mi voto se filtra por el usuario autenticado; la media no expone votantes.
    assert calls[1][2]["user_id"] == "eq.user-1"
    assert calls[0][2] == {"select": "shields", "limit": "10000"}


def test_rating_summary_without_votes():
    store = fake_store([], [], [])
    assert asyncio.run(store.rating_summary("user-1")) == {
        "average": None, "count": 0, "my_shields": None}


def test_set_rating_upserts_one_vote_per_user():
    calls = []
    store = fake_store([{"shields": 5}], [{"shields": 5}], calls)
    result = asyncio.run(store.set_rating("user-9", 5))
    method, table, params, payload, prefer = calls[0]
    assert (method, table) == ("POST", "ratings")
    assert params == {"on_conflict": "user_id"}
    assert payload == {"user_id": "user-9", "shields": 5}
    assert "resolution=merge-duplicates" in prefer
    assert result["my_shields"] == 5


def test_rating_endpoints_require_valid_shields(monkeypatch):
    app.dependency_overrides[current_user] = lambda: AuthenticatedUser(id="user-1", email="a@b.c")

    async def fake_set(self, user_id, shields):
        return {"average": float(shields), "count": 1, "my_shields": shields}

    monkeypatch.setattr(Store, "__init__", lambda self: None)
    monkeypatch.setattr(Store, "set_rating", fake_set)
    try:
        client = TestClient(app)
        assert client.put("/api/rating", json={"shields": 5}).json()["my_shields"] == 5
        assert client.put("/api/rating", json={"shields": 0}).status_code == 422
        assert client.put("/api/rating", json={"shields": 6}).status_code == 422
    finally:
        app.dependency_overrides.clear()
