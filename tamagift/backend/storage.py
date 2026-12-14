"""Fotos, dibujos y audios FUERA de la base de datos.

Antes cada imagen y cada audio se guardaba como texto (data URL en
base64) dentro de su fila: una mascota pesaba 2-3 MB en la base, el plan
gratis de Supabase alcanzaba para unas 150-250 mascotas, y cada vez que
se abría el regalo viajaban todos esos megas en la respuesta.

Ahora el navegador sigue mandando data URLs (no cambia nada en el
asistente ni en el juego), pero al recibirlos el servidor los guarda como
archivos y en la base queda solo una ruta corta: `/media/<clave>.<ext>`.

- La ruta es RELATIVA a propósito: el frontend la pide a su propio
  dominio y Netlify la reenvía al backend (ver netlify.toml). Así las
  imágenes son del mismo origen que la página y se pueden dibujar en un
  canvas (rompecabezas, fotos del álbum) sin "ensuciarlo".
- La clave es aleatoria (128 bits): no se puede adivinar ni recorrer.
- Dónde quedan los archivos (MEDIA_BACKEND):
    "local"    → carpeta MEDIA_DIR (por defecto ./media). Para desarrollo,
                 o en producción con un disco persistente (volumen).
    "supabase" → Supabase Storage, en un bucket PRIVADO. Hace falta
                 SUPABASE_URL, SUPABASE_SERVICE_KEY y SUPABASE_BUCKET.
                 El backend lo sirve haciendo de intermediario, así el
                 bucket nunca queda público.
- Solo se aceptan imágenes raster y audio. Nada de SVG ni HTML: se
  servirían desde el dominio del juego y podrían ejecutar código.
"""
import base64
import binascii
import os
import re
import uuid
import urllib.error
import urllib.request
from pathlib import Path

MEDIA_PREFIX = "/media/"

BACKEND = os.getenv("MEDIA_BACKEND", "local").strip().lower()
MEDIA_DIR = Path(os.getenv("MEDIA_DIR", "./media"))
SUPABASE_URL = os.getenv("SUPABASE_URL", "").rstrip("/")
SUPABASE_KEY = os.getenv("SUPABASE_SERVICE_KEY", "")
SUPABASE_BUCKET = os.getenv("SUPABASE_BUCKET", "tamamochi-media")

# tipo → extensión. Lo que no esté aquí se rechaza.
ALLOWED = {
    "image/png": "png",
    "image/jpeg": "jpg",
    "image/webp": "webp",
    "image/gif": "gif",
    "audio/mpeg": "mp3",
    "audio/mp3": "mp3",
    "audio/mp4": "m4a",
    "audio/x-m4a": "m4a",
    "audio/aac": "aac",
    "audio/ogg": "ogg",
    "audio/webm": "webm",
    "audio/wav": "wav",
    "audio/x-wav": "wav",
    "audio/wave": "wav",
}
EXT_TYPE = {
    "png": "image/png", "jpg": "image/jpeg", "webp": "image/webp", "gif": "image/gif",
    "mp3": "audio/mpeg", "m4a": "audio/mp4", "aac": "audio/aac", "ogg": "audio/ogg",
    "webm": "audio/webm", "wav": "audio/wav",
}

_DATA_URL = re.compile(r"^data:([a-z0-9.+/-]+)(?:;[a-z0-9=._+-]+)*;base64,", re.I)
_KEY = re.compile(r"^[0-9a-f]{32}\.(png|jpg|webp|gif|mp3|m4a|aac|ogg|webm|wav)$")


class MediaError(ValueError):
    pass


def is_media_url(v):
    return isinstance(v, str) and v.startswith(MEDIA_PREFIX) and bool(_KEY.match(v[len(MEDIA_PREFIX):]))


def valid_key(key):
    return bool(_KEY.match(key or ""))


def content_type(key):
    return EXT_TYPE.get(key.rsplit(".", 1)[-1], "application/octet-stream")


def _decode(data_url):
    m = _DATA_URL.match(data_url)
    if not m:
        raise MediaError("no-es-data-url")
    mime = m.group(1).lower()
    ext = ALLOWED.get(mime)
    if not ext:
        raise MediaError("tipo-no-permitido")
    try:
        raw = base64.b64decode(data_url[m.end():], validate=False)
    except (binascii.Error, ValueError):
        raise MediaError("base64-invalido")
    if not raw:
        raise MediaError("vacio")
    return raw, ext


# ── Los dos lugares donde pueden vivir los archivos ─────────────────

def _sb_request(method, key, data=None, ctype=None):
    if not (SUPABASE_URL and SUPABASE_KEY):
        raise RuntimeError("Falta SUPABASE_URL o SUPABASE_SERVICE_KEY para MEDIA_BACKEND=supabase")
    url = f"{SUPABASE_URL}/storage/v1/object/{SUPABASE_BUCKET}/{key}"
    req = urllib.request.Request(url, data=data, method=method)
    req.add_header("Authorization", f"Bearer {SUPABASE_KEY}")
    req.add_header("apikey", SUPABASE_KEY)
    if ctype:
        req.add_header("Content-Type", ctype)
        req.add_header("x-upsert", "true")
    return urllib.request.urlopen(req, timeout=30)


def _write(key, raw):
    if BACKEND == "supabase":
        with _sb_request("POST", key, raw, content_type(key)):
            pass
        return
    MEDIA_DIR.mkdir(parents=True, exist_ok=True)
    tmp = MEDIA_DIR / f".{key}.tmp"
    tmp.write_bytes(raw)
    tmp.replace(MEDIA_DIR / key)


def read(key):
    """Bytes del archivo, o None si no existe."""
    if not valid_key(key):
        return None
    if BACKEND == "supabase":
        try:
            with _sb_request("GET", key) as r:
                return r.read()
        except urllib.error.HTTPError as e:
            if e.code in (400, 404):
                return None
            raise
    p = MEDIA_DIR / key
    return p.read_bytes() if p.is_file() else None


def _remove(key):
    if BACKEND == "supabase":
        try:
            with _sb_request("DELETE", key):
                pass
        except urllib.error.HTTPError as e:
            if e.code not in (400, 404):
                raise
        return
    p = MEDIA_DIR / key
    if p.is_file():
        p.unlink()


# ── Lo que usa main.py ──────────────────────────────────────────────

def store(value):
    """Si `value` es un data URL, lo guarda como archivo y devuelve su
    ruta `/media/…`. Cualquier otra cosa (None, "", una ruta ya guardada,
    un link) vuelve tal cual."""
    if not isinstance(value, str) or not value.startswith("data:"):
        return value
    raw, ext = _decode(value)
    key = f"{uuid.uuid4().hex}.{ext}"
    _write(key, raw)
    return MEDIA_PREFIX + key


def discard(value):
    """Borra el archivo de una ruta `/media/…` (lo demás lo ignora).
    Nunca lanza: si no se pudo borrar, queda huérfano, no rompe nada."""
    if not is_media_url(value):
        return
    try:
        _remove(value[len(MEDIA_PREFIX):])
    except Exception:
        pass
