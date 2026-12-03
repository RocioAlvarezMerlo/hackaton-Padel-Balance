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


class FakeSender:
    public_key = "clave-publica"

    def __init__(self):
        self.sent = []

    def send(self, sub, title, body):
        self.sent.append((sub["endpoint"], title))
        return "vencida" not in sub["endpoint"]


SUB = {"endpoint": "https://fcm.googleapis.com/fcm/send/abc", "keys": {"p256dh": "p", "auth": "a"}}


def push_client(verify=None):
    store, sender = MemoryStore(), FakeSender()
    return TestClient(create_app(store, sender, verify)), store, sender


def test_push_sin_configurar_responde_503():
    c = client()
    assert c.get("/api/push/key").status_code == 503
    assert c.post("/api/push/subscribe", json={"uid": "nuevo", "sub": SUB}).status_code == 503


def test_suscripcion_solo_a_servicios_de_push_conocidos():
    c, store, _ = push_client()
    assert c.get("/api/push/key").json() == {"key": "clave-publica"}
    assert c.post("/api/push/subscribe", json={"uid": "nuevo", "sub": SUB}).status_code == 200
    malo = {**SUB, "endpoint": "https://intranet.example/fcm.googleapis.com"}
    assert c.post("/api/push/subscribe", json={"uid": "nuevo", "sub": malo}).status_code == 422
    assert c.post("/api/push/subscribe", json={"uid": "intruso", "sub": SUB}).status_code == 422
    assert len(store.subs()) == 1


def test_aviso_nuevo_con_texto_llega_al_celular_de_ese_jugador():
    c, store, sender = push_client()
    c.post("/api/push/subscribe", json={"uid": "nuevo", "sub": SUB})
    vencida = {**SUB, "endpoint": "https://fcm.googleapis.com/fcm/send/vencida"}
    c.post("/api/push/subscribe", json={"uid": "nuevo", "sub": vencida})
    c.post("/api/push/subscribe", json={"uid": "habitual", "sub": {**SUB, "endpoint": "https://fcm.googleapis.com/fcm/send/mica"}})
    users = {"nuevo": {"av": [{"id": "viejo"}]}}
    c.put("/api/state", json={"version": 0, "shared": {"turnos": []}, "users": users})
    assert sender.sent == []
    users = {"nuevo": {"av": [{"id": "j1", "push": {"t": "Mica se sumó a tu turno", "b": "Faltan 2."}}, {"id": "viejo"}]}}
    c.put("/api/state", json={"version": 1, "shared": {"turnos": []}, "users": users})
    assert sorted(t for _, t in sender.sent) == ["Mica se sumó a tu turno"] * 2
    assert len(store.subs()) == 2  # la vencida se borró


def test_recordatorio_solo_con_token_de_cloud_scheduler():
    c, _, sender = push_client(verify=lambda tok: tok == "bueno")
    c.post("/api/push/subscribe", json={"uid": "casa", "sub": SUB})
    assert c.post("/api/push/remind").status_code == 403
    assert c.post("/api/push/remind", headers={"Authorization": "Bearer malo"}).status_code == 403
    r = c.post("/api/push/remind", headers={"Authorization": "Bearer bueno"})
    assert r.status_code == 200 and r.json() == {"sent": 1} and len(sender.sent) == 1
    assert push_client()[0].post("/api/push/remind", headers={"Authorization": "Bearer bueno"}).status_code == 503


def test_web_sirve_la_app_y_nada_del_codigo():
    c = client()
    assert c.get("/").status_code == 200 and c.get("/club").status_code == 200
    assert c.get("/sw.js").status_code == 200 and c.get("/manifest.webmanifest").status_code == 200
    for name in ("requirements.txt", "Dockerfile", "README.md", "cloudbuild.yaml"):
        assert c.get(f"/{name}").status_code == 404
