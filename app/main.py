"""API de Padel Balance: guarda el estado compartido en Firestore y sirve la web.

Documentos en Firestore:
  meta/estado          versión actual del estado (control de concurrencia)
  clubes/tacuru        canchas, turnos, turnos fijos, precios y deudas del club
  usuarios/{id}        lo de cada jugador: partidos por club, avisos, ánimo, resultados
  push/{id}            suscripciones a avisos en el celular (ver app/push.py)
Cada documento guarda su contenido como JSON en el campo "data", porque Firestore
no admite listas dentro de listas y la app las usa (por ejemplo, el historial de ánimo).
"""
import json
import os
import time
from pathlib import Path

from fastapi import FastAPI, HTTPException, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse, JSONResponse

from app import push

WEB = Path(__file__).resolve().parent.parent  # la raíz del repo, o /srv en la imagen
# Solo estos archivos de la raíz se sirven como web: nada del código ni de la configuración.
WEB_FILES = {"manifest.webmanifest", "icon.svg", "icon-180.png", "icon-192.png", "icon-512.png"}
MAX_BYTES = 900_000  # cada documento de Firestore admite hasta 1 MiB
USER_IDS = {"nuevo", "habitual", "casa"}


class Conflict(Exception):
    """Otra persona guardó antes: el cliente tiene que recargar."""


class MemoryStore:
    """Almacenamiento en memoria, para las pruebas."""

    def __init__(self):
        self.version, self.shared, self.users = 0, None, {}
        self.push = {}

    def read(self):
        return self.version, self.shared, dict(self.users)

    def write(self, base, shared, users):
        if base != self.version:
            raise Conflict()
        self.shared = shared
        self.users.update(users)
        self.version += 1
        return self.version

    def add_sub(self, uid, sub):
        self.push[push.sub_id(sub["endpoint"])] = (uid, sub)

    def subs(self):
        return [(k, uid, sub) for k, (uid, sub) in self.push.items()]

    def del_sub(self, sid):
        self.push.pop(sid, None)


class FirestoreStore:
    def __init__(self, project):
        from google.cloud import firestore

        self.fs = firestore
        creds = None
        # Solo para probar en una computadora: usa el token de gcloud en lugar de las credenciales por defecto.
        if os.environ.get("LOCAL_ACCESS_TOKEN"):
            from google.oauth2.credentials import Credentials

            creds = Credentials(os.environ["LOCAL_ACCESS_TOKEN"])
        self.db = firestore.Client(project=project, credentials=creds)
        self.meta = self.db.collection("meta").document("estado")
        self.club = self.db.collection("clubes").document("tacuru")

    def read(self):
        meta = self.meta.get()
        if not meta.exists:
            return 0, None, {}
        club = self.club.get()
        users = {d.id: json.loads(d.get("data")) for d in self.db.collection("usuarios").stream()}
        return meta.get("version"), json.loads(club.get("data")) if club.exists else None, users

    def write(self, base, shared, users):
        tx = self.db.transaction()

        @self.fs.transactional
        def run(tx):
            meta = self.meta.get(transaction=tx)
            current = meta.get("version") if meta.exists else 0
            if current != base:
                raise Conflict()
            now = self.fs.SERVER_TIMESTAMP
            tx.set(self.club, {"nombre": "Club Tacurú", "data": json.dumps(shared, ensure_ascii=False), "actualizado": now})
            for uid, data in users.items():
                tx.set(self.db.collection("usuarios").document(uid), {"perfil": uid, "data": json.dumps(data, ensure_ascii=False), "actualizado": now})
            tx.set(self.meta, {"version": current + 1, "actualizado": now})
            return current + 1

        return run(tx)

    def add_sub(self, uid, sub):
        self.db.collection("push").document(push.sub_id(sub["endpoint"])).set({"uid": uid, "data": json.dumps(sub)})

    def subs(self):
        return [(d.id, d.get("uid"), json.loads(d.get("data"))) for d in self.db.collection("push").stream()]

    def del_sub(self, sid):
        self.db.collection("push").document(sid).delete()


def validate(shared, users):
    """Reglas de integridad que no dependen de quién escribe."""
    if not isinstance(shared, dict) or not isinstance(users, dict):
        raise HTTPException(422, "Formato inválido.")
    if set(users) - USER_IDS:
        raise HTTPException(422, "Usuario desconocido.")
    for blob in [shared, *users.values()]:
        if len(json.dumps(blob, ensure_ascii=False).encode()) > MAX_BYTES:
            raise HTTPException(413, "Los datos superan el tamaño permitido.")
    busy = set()
    for t in shared.get("turnos", []):
        ppl = t.get("ppl", [])
        if len(ppl) > t.get("cap", 0):
            raise HTTPException(422, f"El turno {t.get('id')} tiene más jugadores que lugares.")
        uids = [p["uid"] for p in ppl if p.get("uid")]
        if len(uids) != len(set(uids)):
            raise HTTPException(422, f"Hay un jugador repetido en el turno {t.get('id')}.")
        slot = (t.get("club"), t.get("dd"), t.get("ini"), t.get("cancha"))
        if slot in busy:
            raise HTTPException(422, "Hay dos turnos en la misma cancha y horario.")
        busy.add(slot)


def scheduler_verifier(audience, email):
    """Verifica el token OIDC que manda Cloud Scheduler. Sin configuración, nadie pasa."""
    if not audience or not email:
        return None
    from google.auth.transport import requests as greq
    from google.oauth2 import id_token

    def verify(token):
        try:
            info = id_token.verify_oauth2_token(token, greq.Request(), audience=audience)
        except Exception:  # noqa: BLE001
            return False
        return info.get("email") == email and info.get("email_verified") is True

    return verify


def create_app(store, sender=None, verify=None):
    app = FastAPI(title="Padel Balance")
    # La versión de presentación vive en GitHub Pages y usa esta misma API.
    app.add_middleware(
        CORSMiddleware,
        allow_origins=["https://rocioalvarezmerlo.github.io"],
        allow_methods=["GET", "PUT", "POST"],
        allow_headers=["Content-Type"],
    )

    @app.get("/api/state")
    def get_state(since: int = -1):
        version, shared, users = store.read()
        if since == version:
            return {"version": version, "changed": False}
        return {"version": version, "changed": True, "shared": shared, "users": users}

    @app.put("/api/state")
    async def put_state(request: Request):
        body = await request.json()
        base, shared, users = body.get("version"), body.get("shared"), body.get("users", {})
        if not isinstance(base, int):
            raise HTTPException(422, "Falta la versión.")
        validate(shared, users)
        _, _, old_users = store.read()
        try:
            version = store.write(base, shared, users)
        except Conflict:
            v, s, u = store.read()
            return JSONResponse({"version": v, "changed": True, "shared": s, "users": u}, status_code=409)
        push.deliver(store, sender, push.new_pushes(old_users, users))
        return {"version": version}

    @app.get("/api/push/key")
    def push_key():
        if not sender:
            raise HTTPException(503, "Los avisos al celular no están configurados.")
        return {"key": sender.public_key}

    @app.post("/api/push/subscribe")
    async def push_subscribe(request: Request):
        if not sender:
            raise HTTPException(503, "Los avisos al celular no están configurados.")
        body = await request.json()
        uid, sub = body.get("uid"), body.get("sub")
        if uid not in USER_IDS or not push.valid_sub(sub):
            raise HTTPException(422, "Suscripción inválida.")
        store.add_sub(uid, {"endpoint": sub["endpoint"], "keys": {k: sub["keys"][k] for k in ("p256dh", "auth")}})
        return {"ok": True}

    # Cloud Scheduler la llama en horario laboral con un token OIDC de su cuenta de servicio.
    @app.post("/api/push/remind")
    def push_remind(request: Request):
        if not sender or not verify:
            raise HTTPException(503, "Los recordatorios no están configurados.")
        auth = request.headers.get("authorization", "")
        if not auth.startswith("Bearer ") or not verify(auth[7:]):
            raise HTTPException(403, "No autorizado.")
        t, b = push.TIPS[int(time.time() // 7200) % len(push.TIPS)]  # cambia de consejo en cada llamada de 2 h
        sent = push.deliver(store, sender, [(uid, t, b) for uid in USER_IDS])
        return {"sent": sent}

    # Cloud Run reserva /healthz, por eso el chequeo va en /api/health.
    @app.get("/api/health")
    def health():
        return {"ok": True}

    @app.get("/")
    @app.get("/club")
    def index():
        # Sin caché: así el celular siempre trae la versión nueva de la app.
        return FileResponse(WEB / "index.html", headers={"Cache-Control": "no-cache"})

    @app.get("/sw.js")
    def service_worker():
        return FileResponse(WEB / "sw.js", media_type="text/javascript", headers={"Cache-Control": "no-cache"})

    @app.get("/{name}")
    def web_file(name: str):
        if name not in WEB_FILES:
            raise HTTPException(404)
        return FileResponse(WEB / name)

    return app


store = MemoryStore() if os.environ.get("STORE") == "memory" else FirestoreStore(os.environ.get("GOOGLE_CLOUD_PROJECT", "padel-balance"))
# La clave privada VAPID llega de Secret Manager como variable de entorno; nunca se loguea.
sender = push.Sender(os.environ["VAPID_PEM"]) if os.environ.get("VAPID_PEM") else None
app = create_app(store, sender, scheduler_verifier(os.environ.get("REMIND_AUDIENCE"), os.environ.get("SCHEDULER_SA")))
