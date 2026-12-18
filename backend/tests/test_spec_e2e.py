"""Extremo a extremo local con usuario simulado: memoria, diario, modos,
valoración y herramientas del agente (sin Supabase ni red)."""
import asyncio
import uuid

import pytest
from fastapi.testclient import TestClient

import app.main as main
import app.agent as agent
from app.auth import AuthenticatedUser, current_user
from app.personality import instructions_for_mode

USER = AuthenticatedUser(id=str(uuid.uuid4()), email=None)


class FakeStore:
    """Store en memoria con la misma interfaz que el de Supabase."""
    data = {"memories": {}, "journal": {}, "conversations": {}, "messages": [],
            "ratings": {}, "preferences": {"language": "auto"}}

    async def create_conversation(self, user_id, title):
        cid = str(uuid.uuid4())
        self.data["conversations"][cid] = {"id": cid, "user_id": user_id, "title": title}
        return self.data["conversations"][cid]

    async def get_conversation(self, user_id, cid):
        return self.data["conversations"][cid]

    async def add_message(self, user_id, cid, role, content):
        self.data["messages"].append({"role": role, "content": content})

    async def list_messages(self, user_id, cid, limit):
        return list(reversed(self.data["messages"][-limit:]))

    async def list_memories(self, user_id):
        return [m for m in self.data["memories"].values() if m["user_id"] == user_id]

    async def create_memory(self, user_id, title, content, sensitive, consented_at):
        mid = str(uuid.uuid4())
        self.data["memories"][mid] = {
            "id": mid, "user_id": user_id, "title": title, "current_version_no": 1,
            "versions": [{"version_no": 1, "content": content, "is_sensitive": sensitive}],
            "current": {"version_no": 1, "content": content, "is_sensitive": sensitive}}
        return mid

    async def add_memory_version(self, user_id, mid, content, sensitive, consented_at):
        m = self.data["memories"][mid]
        no = m["current_version_no"] + 1
        m["versions"].append({"version_no": no, "content": content, "is_sensitive": sensitive})
        m["current_version_no"] = no
        m["current"] = m["versions"][-1]
        return no

    async def select_memory_version(self, user_id, mid, version_no):
        m = self.data["memories"].get(mid)
        if not m:
            return False
        m["current"] = next(v for v in m["versions"] if v["version_no"] == version_no)
        m["current_version_no"] = version_no
        return True

    async def delete_memory(self, user_id, mid):
        self.data["memories"].pop(mid, None)

    async def delete_all_memories(self, user_id):
        self.data["memories"] = {k: v for k, v in self.data["memories"].items()
                                 if v["user_id"] != user_id}

    async def list_journal(self, user_id):
        return [e for e in self.data["journal"].values() if e["user_id"] == user_id]

    async def create_journal(self, user_id, category, title, body, sensitive, consented_at):
        eid = str(uuid.uuid4())
        self.data["journal"][eid] = {
            "id": eid, "user_id": user_id, "category": category, "title": title,
            "current_version_no": 1,
            "versions": [{"version_no": 1, "body": body, "is_sensitive": sensitive}],
            "current": {"version_no": 1, "body": body, "is_sensitive": sensitive}}
        return eid

    async def add_journal_version(self, user_id, eid, body, sensitive, consented_at):
        e = self.data["journal"][eid]
        no = e["current_version_no"] + 1
        e["versions"].append({"version_no": no, "body": body, "is_sensitive": sensitive})
        e["current_version_no"] = no
        e["current"] = e["versions"][-1]
        return no

    async def select_journal_version(self, user_id, eid, version_no):
        return eid in self.data["journal"]

    async def delete_journal(self, user_id, eid):
        self.data["journal"].pop(eid, None)

    async def delete_all_journal(self, user_id):
        self.data["journal"] = {k: v for k, v in self.data["journal"].items()
                                if v["user_id"] != user_id}

    async def get_preferences(self, user_id):
        return dict(self.data["preferences"])

    async def rating_summary(self, user_id):
        rows = list(self.data["ratings"].values())
        return {"average": round(sum(rows) / len(rows), 1) if rows else None,
                "count": len(rows), "my_shields": self.data["ratings"].get(user_id)}

    async def set_rating(self, user_id, shields):
        self.data["ratings"][user_id] = shields
        return await self.rating_summary(user_id)


@pytest.fixture()
def client(monkeypatch):
    FakeStore.data = {"memories": {}, "journal": {}, "conversations": {},
                      "messages": [], "ratings": {}, "preferences": {"language": "auto"}}
    monkeypatch.setattr(main, "Store", FakeStore)
    monkeypatch.setattr(agent, "Store", FakeStore)
    main.app.dependency_overrides[current_user] = lambda: USER
    yield TestClient(main.app)
    main.app.dependency_overrides.clear()


def test_memoria_guardar_consultar_corregir_borrar(client):
    r = client.post("/api/memories", json={"title": "Casa", "content": "Vivo en Uesca"})
    assert r.status_code == 200
    mid = r.json()["id"]
    assert client.get("/api/memories").json()[0]["current"]["content"] == "Vivo en Uesca"
    r = client.post(f"/api/memories/{mid}/versions", json={"content": "Vivo en Uesca, cerca del parque"})
    assert r.json()["version_no"] == 2
    mem = client.get("/api/memories").json()[0]
    assert len(mem["versions"]) == 2  # la anterior se conserva
    assert client.delete(f"/api/memories/{mid}").status_code == 200
    assert client.get("/api/memories").json() == []


def test_dato_delicado_exige_consentimiento(client):
    r = client.post("/api/memories", json={"title": "Salud", "content": "x", "sensitive": True})
    assert r.status_code == 400
    r = client.post("/api/memories", json={"title": "Salud", "content": "x",
                                           "sensitive": True, "consent": True})
    assert r.status_code == 200


def test_diario_categorias_y_borrado(client):
    for cat in ["personal_chronicle", "projects", "learning", "discoveries", "special_moments"]:
        r = client.post("/api/journal", json={"category": cat, "title": cat, "body": "Entrada"})
        assert r.status_code == 200
    assert len(client.get("/api/journal").json()) == 5
    assert client.post("/api/journal", json={"category": "otra", "title": "x", "body": "y"}).status_code == 422
    assert client.delete("/api/journal").status_code == 200
    assert client.get("/api/journal").json() == []


def test_tres_modos_distintos():
    texts = {m: instructions_for_mode(m) for m in ["conversation", "explorer", "learning"]}
    assert len(set(texts.values())) == 3
    assert "explorador" in texts["explorer"].lower()
    assert "aprendizaje" in texts["learning"].lower()


def test_valoracion_escudos(client):
    assert client.put("/api/rating", json={"shields": 5}).json()["my_shields"] == 5
    assert client.put("/api/rating", json={"shields": 4}).json()["count"] == 1
    assert client.put("/api/rating", json={"shields": 6}).status_code == 422


def test_agente_herramientas_memoria_y_diario(monkeypatch):
    FakeStore.data = {"memories": {}, "journal": {}, "conversations": {},
                      "messages": [], "ratings": {}, "preferences": {"language": "auto"}}
    monkeypatch.setattr(agent, "Store", FakeStore)

    class Call:
        def __init__(self, name, args):
            self.id = "c1"
            self.function = type("F", (), {"name": name, "arguments": args})()

    script = [
        ("", [Call("save_everyday_memory", '{"title":"Perra","content":"Se llama Ara"}')]),
        ("Guardado, Jose.", []),
        ("", [Call("list_memories", "{}")]),
        ("Recuerdo que tu perra se llama Ara.", []),
        ("", [Call("write_prince_diary",
                   '{"category":"projects","title":"Alifonso vivo","body":"Hoy nací en Render"}')]),
        ("Apuntado en el Diario del Príncipe.", []),
    ]

    async def fake_complete(instructions, items, tools=None, max_tokens=700, revisar_aragones=False):
        return script.pop(0)

    async def fake_fuentes(message, mode):
        return ""

    monkeypatch.setattr(agent, "complete", fake_complete)
    monkeypatch.setattr(agent, "bloque_fuentes_completo", fake_fuentes)
    out = asyncio.run(agent.run_agent("Recuerda que mi perra se llama Ara",
                                      "conversation", "es", [], USER.id))
    assert out == "Guardado, Jose."
    out = asyncio.run(agent.run_agent("¿Qué recuerdas?", "conversation", "es", [], USER.id))
    assert "Ara" in out
    out = asyncio.run(agent.run_agent("Apunta en tu diario que hoy naciste",
                                      "conversation", "es", [], USER.id))
    assert "Diario" in out
    assert len(FakeStore.data["memories"]) == 1
    assert len(FakeStore.data["journal"]) == 1
