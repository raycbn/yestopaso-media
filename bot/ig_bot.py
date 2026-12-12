#!/usr/bin/env python3
"""Bot de comentarios de Instagram de @yestopaso (API oficial «Instagram API with Instagram Login»).

Cada ejecución:
  1. Lee los Reels/posts de los últimos 7 días.
  2. Busca comentarios que contengan «parte 2» o «final» (sin importar mayúsculas, tildes ni espacios).
  3. Si aún no tienen respuesta de @yestopaso: responde en público y manda un mensaje privado
     (respuesta privada a comentario, permitida por Instagram hasta 7 días después del comentario).

No guarda estado: si un comentario ya tiene una respuesta nuestra, se salta.
Necesita la variable de entorno IG_TOKEN (secreto de GitHub). Solo usa la biblioteca estándar.
"""
import datetime as dt
import json
import os
import sys
import unicodedata
import urllib.error
import urllib.parse
import urllib.request

API = "https://graph.instagram.com/v21.0"
TOKEN = os.environ.get("IG_TOKEN", "").strip()
DRY = os.environ.get("DRY_RUN") == "1"

REGLAS = [
    ("parte2", "¡Apuntado! Te escribo por privado 👀",
     "¡Gracias por comentar! 👀 Si la parte 2 aún no ha salido, llega en unas horas al perfil de @yestopaso, "
     "y si ya salió, la tienes ahí. Activa las notificaciones de la cuenta para que no se te escape ninguna 🔔"),
    ("final", "¡Apuntado! Te escribo por privado 👀",
     "¡Gracias por comentar! 👀 Si el final aún no ha salido, llega en las próximas horas al perfil de @yestopaso, "
     "y si ya salió, lo tienes ahí. Activa las notificaciones de la cuenta para no perderte la próxima historia 🔔"),
]


def norm(t):
    t = unicodedata.normalize("NFD", t or "").encode("ascii", "ignore").decode().lower()
    return "".join(ch for ch in t if ch.isalnum())


def call(method, path, params=None, body=None):
    params = dict(params or {})
    params["access_token"] = TOKEN
    url = f"{API}/{path}?{urllib.parse.urlencode(params)}"
    data = None
    headers = {}
    if body is not None:
        data = json.dumps(body).encode()
        headers["Content-Type"] = "application/json"
    req = urllib.request.Request(url, data=data, method=method, headers=headers)
    try:
        with urllib.request.urlopen(req, timeout=30) as r:
            return json.loads(r.read() or b"{}")
    except urllib.error.HTTPError as e:
        msg = e.read().decode(errors="replace")
        print(f"ERROR {method} {path}: {e.code} {msg[:300]}", file=sys.stderr)
        return None


def main():
    if not TOKEN:
        # Sin token todavía: no es un fallo, el bot queda en espera hasta que se añada el secreto IG_TOKEN.
        print("::notice::IG_TOKEN aún no configurado; el bot no hace nada hasta que se añada el secreto.")
        return 0
    me = call("GET", "me", {"fields": "user_id,username"})
    if not me:
        return 1
    my_id, my_name = str(me.get("user_id") or me.get("id")), me.get("username", "").lower()
    print(f"Cuenta: @{my_name}")
    since = dt.datetime.now(dt.timezone.utc) - dt.timedelta(days=7)
    media = call("GET", "me/media", {"fields": "id,timestamp,caption", "limit": 25}) or {}
    hechos = 0
    for m in media.get("data", []):
        ts = dt.datetime.strptime(m["timestamp"], "%Y-%m-%dT%H:%M:%S%z")
        if ts < since:
            continue
        comments = call("GET", f"{m['id']}/comments",
                        {"fields": "id,text,username,timestamp,from,replies{username,from}", "limit": 50}) or {}
        for c in comments.get("data", []):
            if (c.get("username") or "").lower() == my_name:
                continue
            txt = norm(c.get("text"))
            regla = next((r for r in REGLAS if r[0] in txt), None)
            if not regla:
                continue
            replies = (c.get("replies") or {}).get("data", [])
            if any((r.get("username") or "").lower() == my_name for r in replies):
                continue
            print(f"→ @{c.get('username')}: {c.get('text')!r} en {m['id']}")
            if DRY:
                continue
            ok1 = call("POST", f"{c['id']}/replies", {"message": regla[1]})
            ok2 = call("POST", "me/messages", body={"recipient": {"comment_id": c["id"]},
                                                     "message": {"text": regla[2]}})
            print(f"   respuesta pública: {'ok' if ok1 else 'fallo'} · privado: {'ok' if ok2 else 'fallo'}")
            hechos += 1
    print(f"Respondidos: {hechos}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
