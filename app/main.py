"""API de Padel Balance: guarda el estado compartido en Firestore y sirve la web.

Documentos en Firestore:
  meta/estado          versión actual del estado (control de concurrencia)
  clubes/tacuru        canchas, turnos, turnos fijos, precios y deudas del club
  usuarios/{id}        lo de cada jugador: partidos por club, avisos, ánimo, resultados
Cada documento guarda su contenido como JSON en el campo "data", porque Firestore
no admite listas dentro de listas y la app las usa (por ejemplo, el historial de ánimo).
"""
import json
import os
from pathlib import Path

from fastapi import FastAPI, HTTPException, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse, JSONResponse
from fastapi.staticfiles import StaticFiles

WEB = Path(__file__).resolve().parent.parent / "web"
MAX_BYTES = 900_000  # cada documento de Firestore admite hasta 1 MiB
USER_IDS = {"nuevo", "habitual", "casa"}


class Conflict(Exception):
    """Otra persona guardó antes: el cliente tiene que recargar."""


class MemoryStore:
    """Almacenamiento en memoria, para las pruebas."""

    def __init__(self):
        self.version, self.shared, self.users = 0, None, {}

    def read(self):
        return self.version, self.shared, dict(self.users)

    def write(self, base, shared, users):
        if base != self.version:
            raise Conflict()
        self.shared = shared
        self.users.update(users)
        self.version += 1
        return self.version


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


def create_app(store):
    app = FastAPI(title="Padel Balance")
    # La versión de presentación vive en GitHub Pages y usa esta misma API.
    app.add_middleware(
        CORSMiddleware,
        allow_origins=["https://rocioalvarezmerlo.github.io"],
        allow_methods=["GET", "PUT"],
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
        try:
            version = store.write(base, shared, users)
        except Conflict:
            v, s, u = store.read()
            return JSONResponse({"version": v, "changed": True, "shared": s, "users": u}, status_code=409)
        return {"version": version}

    # Cloud Run reserva /healthz, por eso el chequeo va en /api/health.
    @app.get("/api/health")
    def health():
        return {"ok": True}

    @app.get("/")
    @app.get("/club")
    def index():
        return FileResponse(WEB / "index.html")

    if WEB.exists():
        app.mount("/", StaticFiles(directory=WEB), name="web")
    return app


store = MemoryStore() if os.environ.get("STORE") == "memory" else FirestoreStore(os.environ.get("GOOGLE_CLOUD_PROJECT", "padel-balance"))
app = create_app(store)
