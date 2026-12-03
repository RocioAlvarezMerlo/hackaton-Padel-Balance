"""Avisos al celular (Web Push).

Cuándo se manda uno:
- Cuando a un jugador le aparece en la campana un aviso nuevo con texto para el celular
  (campo "push": {"t": título, "b": texto}). Los arma la app: turno nuevo en tus horarios libres,
  alguien se suma o se baja de tu turno, se canceló un turno.
- Recordatorios para moverse: Cloud Scheduler llama a /api/push/remind en horario laboral.

La clave privada VAPID se lee de Secret Manager (variable VAPID_PEM). Sin ella el push queda
apagado y el resto de la app sigue igual.
"""
import base64
import hashlib
import json
import logging
from concurrent.futures import ThreadPoolExecutor
from urllib.parse import urlparse

log = logging.getLogger("push")

# Solo se manda a los servicios de push de los navegadores: el servidor nunca le pega a una URL cualquiera.
PUSH_HOSTS = ("fcm.googleapis.com", "push.services.mozilla.com", "notify.windows.com", "push.apple.com")
CLAIM_SUB = "https://padel-balance-3kcu3qpm7a-rj.a.run.app"

TIPS = [
    ("Pausa activa", "Llevás un rato sentada. Pará 3 minutos y estirá cuello, hombros y espalda."),
    ("Caminá un poco", "Si tu próxima llamada no necesita pantalla, atendela caminando."),
    ("Escaleras", "Usá las escaleras en vez del ascensor: un par de pisos activan piernas y corazón."),
    ("Estirá las piernas", "Dos minutos de estiramiento de caderas y piernas compensan las horas sentada."),
]


def sub_id(endpoint):
    return hashlib.sha256(endpoint.encode()).hexdigest()[:32]


def valid_sub(sub):
    """Una suscripción del navegador: endpoint https de un servicio de push conocido y sus dos claves."""
    if not isinstance(sub, dict):
        return False
    url, keys = sub.get("endpoint"), sub.get("keys")
    if not isinstance(url, str) or len(url) > 1000 or not isinstance(keys, dict):
        return False
    u = urlparse(url)
    host = u.hostname or ""
    if u.scheme != "https" or not any(host == h or host.endswith("." + h) for h in PUSH_HOSTS):
        return False
    return all(isinstance(keys.get(k), str) and 0 < len(keys[k]) <= 200 for k in ("p256dh", "auth"))


def new_pushes(old_users, new_users):
    """Avisos nuevos con texto para el celular: (uid, título, texto)."""
    out = []
    for uid, u in (new_users or {}).items():
        seen = {a.get("id") for a in ((old_users or {}).get(uid) or {}).get("av", []) if isinstance(a, dict)}
        for a in (u or {}).get("av", []):
            p = isinstance(a, dict) and a.get("id") not in seen and a.get("push")
            if isinstance(p, dict) and p.get("t"):
                out.append((uid, str(p["t"])[:80], str(p.get("b", ""))[:200]))
    return out


class Sender:
    def __init__(self, pem):
        from cryptography.hazmat.primitives.serialization import Encoding, PublicFormat, load_pem_private_key
        from py_vapid import Vapid02

        # Tolera BOM y saltos de Windows. Si falla, el error no repite la clave: los mensajes de cryptography la citan.
        try:
            key = load_pem_private_key(pem.lstrip("﻿").replace("\r", "").strip().encode(), password=None)
        except Exception:
            raise RuntimeError("VAPID_PEM no es una clave PEM válida.") from None
        self.vapid = Vapid02(private_key=key)
        raw = self.vapid.public_key.public_bytes(Encoding.X962, PublicFormat.UncompressedPoint)
        self.public_key = base64.urlsafe_b64encode(raw).rstrip(b"=").decode()

    def send(self, sub, title, body):
        """Devuelve False si la suscripción ya no existe (el navegador la dio de baja)."""
        from pywebpush import WebPushException, webpush

        try:
            webpush(sub, json.dumps({"t": title, "b": body}), vapid_private_key=self.vapid,
                    vapid_claims={"sub": CLAIM_SUB}, timeout=5, ttl=3600)
        except WebPushException as e:
            code = getattr(e.response, "status_code", None)
            if code in (404, 410):
                return False
            log.warning("push falló con estado %s", code)
        except Exception as e:  # noqa: BLE001 — un aviso que falla no puede tirar el guardado
            log.warning("push falló: %s", type(e).__name__)
        return True


def deliver(store, sender, items):
    """Manda cada (uid, título, texto) a todos los celulares de ese jugador. Borra las suscripciones vencidas."""
    if not sender or not items:
        return 0
    by_uid = {}
    for sid, uid, sub in store.subs():
        by_uid.setdefault(uid, []).append((sid, sub))
    jobs = [(sid, sub, t, b) for uid, t, b in items for sid, sub in by_uid.get(uid, [])]
    with ThreadPoolExecutor(max_workers=8) as ex:
        alive = list(ex.map(lambda j: sender.send(j[1], j[2], j[3]), jobs))
    for (sid, *_), ok in zip(jobs, alive):
        if not ok:
            store.del_sub(sid)
    log.info("push: %d avisos, %d envíos", len(items), len(jobs))
    return len(jobs)
