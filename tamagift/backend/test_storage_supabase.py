"""storage.py con MEDIA_BACKEND=supabase, contra un servidor falso que
imita la API de Supabase Storage (subir, leer, borrar). No usa una cuenta
real: comprueba que las peticiones salen bien armadas (ruta, clave,
tipo) y que los errores se manejan.

    python test_storage_supabase.py
"""
import base64
import importlib
import os
import threading
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

BUCKET = "tamamochi-media"
KEY = "clave-de-prueba"
objects = {}
seen = []


class Fake(BaseHTTPRequestHandler):
    def log_message(self, *a):
        pass

    def _key(self):
        prefix = f"/storage/v1/object/{BUCKET}/"
        assert self.path.startswith(prefix), self.path
        assert self.headers["Authorization"] == f"Bearer {KEY}" and self.headers["apikey"] == KEY
        return self.path[len(prefix):]

    def do_POST(self):
        k = self._key()
        seen.append(("POST", k, self.headers["Content-Type"]))
        objects[k] = self.rfile.read(int(self.headers["Content-Length"]))
        self.send_response(200)
        self.end_headers()
        self.wfile.write(b'{"Key":"x"}')

    def do_GET(self):
        k = self._key()
        if k not in objects:
            self.send_response(400)   # así contesta Supabase un objeto que no existe
            self.end_headers()
            return
        self.send_response(200)
        self.end_headers()
        self.wfile.write(objects[k])

    def do_DELETE(self):
        k = self._key()
        objects.pop(k, None)
        self.send_response(200)
        self.end_headers()


def run():
    srv = ThreadingHTTPServer(("127.0.0.1", 0), Fake)
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    os.environ.update(MEDIA_BACKEND="supabase", SUPABASE_URL=f"http://127.0.0.1:{srv.server_port}",
                      SUPABASE_SERVICE_KEY=KEY, SUPABASE_BUCKET=BUCKET)
    import storage
    importlib.reload(storage)

    jpg = b"\xff\xd8\xff" + b"y" * 100
    url = storage.store("data:image/jpeg;base64," + base64.b64encode(jpg).decode())
    assert storage.is_media_url(url), url
    key = url[len("/media/"):]
    assert seen[-1] == ("POST", key, "image/jpeg"), seen
    assert storage.read(key) == jpg
    assert storage.read("0" * 32 + ".png") is None
    storage.discard(url)
    assert key not in objects and storage.read(key) is None
    storage.discard(url)   # borrar dos veces no rompe
    srv.shutdown()
    print("ok: Supabase Storage (servidor falso)")


if __name__ == "__main__":
    run()
