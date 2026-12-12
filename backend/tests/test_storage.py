import asyncio

from app.storage import Store


def test_memory_versions_are_loaded_in_one_batch_and_current_is_selected():
    store = Store.__new__(Store)
    calls = []

    async def fake_request(method, table, *, params=None, payload=None):
        calls.append((table, params))
        if table == "memories":
            return [{"id": "mem-1", "title": "Casa", "current_version_no": 2}]
        if table == "memory_versions":
            return [
                {"memory_id": "mem-1", "version_no": 2, "content": "Actual", "is_sensitive": False},
                {"memory_id": "mem-1", "version_no": 1, "content": "Anterior", "is_sensitive": False},
            ]
        raise AssertionError(f"Unexpected table: {table}")

    store.request = fake_request
    result = asyncio.run(store.list_memories("user-1"))

    assert len(calls) == 2
    assert result[0]["current"]["content"] == "Actual"
    assert len(result[0]["versions"]) == 2


def test_journal_versions_are_loaded_in_one_batch_and_current_is_selected():
    store = Store.__new__(Store)
    calls = []

    async def fake_request(method, table, *, params=None, payload=None):
        calls.append((table, params))
        if table == "journal_entries":
            return [{"id": "entry-1", "title": "Crónica", "current_version_no": 1}]
        if table == "journal_versions":
            return [{"entry_id": "entry-1", "version_no": 1, "body": "Primera página", "is_sensitive": False}]
        raise AssertionError(f"Unexpected table: {table}")

    store.request = fake_request
    result = asyncio.run(store.list_journal("user-1"))

    assert len(calls) == 2
    assert result[0]["current"]["body"] == "Primera página"


def test_delete_all_journal_is_scoped_to_the_authenticated_owner():
    store = Store.__new__(Store)
    calls = []

    async def fake_request(method, table, *, params=None, payload=None):
        calls.append((method, table, params))
        return []

    store.request = fake_request
    asyncio.run(store.delete_all_journal("user-42"))

    assert calls == [("DELETE", "journal_entries", {"user_id": "eq.user-42"})]
