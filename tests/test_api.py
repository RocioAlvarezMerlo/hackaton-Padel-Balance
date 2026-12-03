import os

os.environ["STORE"] = "memory"

from fastapi.testclient import TestClient  # noqa: E402

from app.main import MemoryStore, create_app  # noqa: E402


def client():
    return TestClient(create_app(MemoryStore()))


def turno(id, cap=4, ppl=None, cancha=1):
    return {"id": id, "club": "tac", "dd": "Mié 2", "ini": "08:00", "cancha": cancha, "cap": cap, "ppl": ppl or []}


def test_estado_vacio_y_primer_guardado():
    c = client()
    assert c.get("/api/state").json() == {"version": 0, "changed": True, "shared": None, "users": {}}
    r = c.put("/api/state", json={"version": 0, "shared": {"turnos": []}, "users": {"nuevo": {"played": {"tac": 2}}}})
    assert r.status_code == 200 and r.json() == {"version": 1}
    s = c.get("/api/state").json()
    assert s["shared"] == {"turnos": []} and s["users"]["nuevo"]["played"]["tac"] == 2
    assert c.get("/api/state?since=1").json() == {"version": 1, "changed": False}


def test_guardado_concurrente_devuelve_la_version_nueva():
    c = client()
    c.put("/api/state", json={"version": 0, "shared": {"turnos": []}, "users": {}})
    r = c.put("/api/state", json={"version": 0, "shared": {"turnos": []}, "users": {}})
    assert r.status_code == 409 and r.json()["version"] == 1


def test_no_mas_jugadores_que_lugares():
    c = client()
    r = c.put("/api/state", json={"version": 0, "shared": {"turnos": [turno(1, cap=2, ppl=[{}, {}, {}])]}, "users": {}})
    assert r.status_code == 422


def test_no_jugador_repetido_ni_cancha_doble():
    c = client()
    rep = turno(1, ppl=[{"uid": "nuevo"}, {"uid": "nuevo"}])
    assert c.put("/api/state", json={"version": 0, "shared": {"turnos": [rep]}, "users": {}}).status_code == 422
    doble = [turno(1), turno(2)]
    assert c.put("/api/state", json={"version": 0, "shared": {"turnos": doble}, "users": {}}).status_code == 422
    assert c.put("/api/state", json={"version": 0, "shared": {"turnos": [turno(1), turno(2, cancha=2)]}, "users": {}}).status_code == 200


def test_cors_solo_para_github_pages():
    c = client()
    ok = c.options("/api/state", headers={"Origin": "https://rocioalvarezmerlo.github.io", "Access-Control-Request-Method": "PUT"})
    assert ok.headers.get("access-control-allow-origin") == "https://rocioalvarezmerlo.github.io"
    otro = c.options("/api/state", headers={"Origin": "https://otro.example", "Access-Control-Request-Method": "PUT"})
    assert "access-control-allow-origin" not in otro.headers


def test_usuario_desconocido_y_version_faltante():
    c = client()
    assert c.put("/api/state", json={"version": 0, "shared": {}, "users": {"intruso": {}}}).status_code == 422
    assert c.put("/api/state", json={"shared": {}, "users": {}}).status_code == 422
