"""Lo que comparten los archivos test_*.py.

- `setup_env()`: base de datos y carpeta de archivos temporales, sin
  cobro. Va ANTES de `import main`.
- `GiftClient`: un cliente de prueba que hace de celular de quien regaló.
  Al crear una mascota marca la casilla de la política de datos y guarda
  su llave del buzón, que después manda en X-Owner-Token (con ella quien
  regaló también puede jugar su regalo). Las pruebas de quién puede
  escribir qué, sin esa ayuda, están en test_seguridad.py.
"""
import os
import re
import tempfile


def setup_env():
    tmp = tempfile.mkdtemp()
    os.environ["DATABASE_URL"] = "sqlite:///" + os.path.join(tmp, "prueba.db").replace("\\", "/")
    os.environ["REQUIRE_ACCESS_KEY"] = "0"
    os.environ["MEDIA_BACKEND"] = "local"
    os.environ["MEDIA_DIR"] = os.path.join(tmp, "media")
    return tmp


def same_file(client, url, data_url):
    """¿La ruta /media/… sirve exactamente los bytes de ese data URL?"""
    import base64
    if not (isinstance(url, str) and url.startswith("/media/")):
        return False
    r = client.get(url)
    return r.status_code == 200 and r.content == base64.b64decode(data_url.split(",", 1)[1])


def GiftClient(app):
    from fastapi.testclient import TestClient

    class _GiftClient(TestClient):
        def __init__(self, app):
            super().__init__(app)
            self.owner = {}

        def request(self, method, url, **kw):
            url = str(url)
            if method.upper() == "POST" and url == "/api/pets" and isinstance(kw.get("json"), dict):
                kw["json"] = {"acepta_datos": True, **kw["json"]}
            m = re.match(r"/api/pets/([^/?]+)/", url)
            if m and m.group(1) in self.owner:
                headers = dict(kw.get("headers") or {})
                headers.setdefault("X-Owner-Token", self.owner[m.group(1)])
                kw["headers"] = headers
            r = super().request(method, url, **kw)
            if url == "/api/pets" and r.status_code == 200:
                self.owner[r.json()["slug"]] = r.json()["owner_token"]
            return r

    return _GiftClient(app)
