"""Pruebas de los arreglos del 14/12/2026 (ver expediente-proyecto/):

1. Datos personales: sin autorización no se crea el regalo; queda
   registrado quién aceptó y cuándo; quien regaló puede borrarlo todo.
2. Quien tiene el link NO puede borrar fotos ni pisar la partida: solo el
   celular vinculado de quien recibe (o quien regaló).
4. Fotos y audios fuera de la base: en la fila queda /media/…, el archivo
   se sirve, se borra con lo que lo usa, y no se aceptan tipos peligrosos.

Corre sola, con base y carpeta temporales:

    python test_seguridad.py
"""
import base64
import json
import os

from _testutil import setup_env

_tmp = setup_env()

from fastapi.testclient import TestClient  # noqa: E402
import main  # noqa: E402
import models  # noqa: E402
import database  # noqa: E402
import storage  # noqa: E402

client = TestClient(main.app)
PNG = "data:image/png;base64,iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAQAAAC1HAwCAAAAC0lEQVR42mNkYAAAAAYAAjCB0C8AAAAASUVORK5CYII="
JPG = "data:image/jpeg;base64," + base64.b64encode(b"\xff\xd8\xff" + b"x" * 300).decode()
MEDIA = os.environ["MEDIA_DIR"]


def files():
    return sorted(f for f in os.listdir(MEDIA) if not f.startswith(".")) if os.path.isdir(MEDIA) else []


def new_pet(**extra):
    body = {"name": "Luna", "drawing_normal": PNG, "drawing_feliz": PNG, "drawing_enojado": PNG,
            "acepta_datos": True, **extra}
    r = client.post("/api/pets", json=body)
    assert r.status_code == 200, r.text
    return r.json()


def P(token):
    return {"X-Player-Token": token}


def consentimiento():
    before = files()
    r = client.post("/api/pets", json={"name": "X", "drawing_normal": PNG, "drawing_feliz": PNG, "drawing_enojado": PNG})
    assert r.status_code == 400 and r.json()["detail"] == "falta-autorizacion", r.text
    assert files() == before, "sin autorización no se guarda ningún archivo"
    pet = new_pet(version_politica="2026-12-14")
    with database.SessionLocal() as db:
        row = db.query(models.Pet).filter(models.Pet.slug == pet["slug"]).first()
        assert row.consent_at is not None and row.consent_version == "2026-12-14"
        assert row.recipient_consent_at is None
    print("ok: autorización de datos")


def permisos():
    pet = new_pet()
    slug, owner = pet["slug"], pet["owner_token"]
    # Con solo el link, nada se escribe.
    blocked = [
        ("post", f"/api/pets/{slug}/feed", {"food_name": "pizza"}),
        ("post", f"/api/pets/{slug}/style", {"app_style": "neon"}),
        ("post", f"/api/pets/{slug}/snapshots", {"image": JPG, "thumb": JPG}),
        ("post", f"/api/pets/{slug}/replies", {"kind": "carta", "text": "hola"}),
        ("post", f"/api/pets/{slug}/design", {"active_design": "original"}),
    ]
    for m, url, body in blocked:
        assert getattr(client, m)(url, json=body).status_code == 403, url
    r = client.post(f"/api/pets/{slug}/save", content=json.dumps({"data": {"coins": 1}, "rev": 0}), headers={"Content-Type": "text/plain"})
    assert r.status_code == 403, r.text
    # Leer sí: el link abre el regalo en cualquier celular.
    assert client.get(f"/api/pets/{slug}").status_code == 200
    assert client.get(f"/api/pets/{slug}/save").status_code == 200

    # El primer celular que lo abre queda vinculado.
    tok = client.post(f"/api/pets/{slug}/claim", json={}).json()["token"]
    with database.SessionLocal() as db:
        assert db.query(models.Pet).filter(models.Pet.slug == slug).first().recipient_consent_at is not None
    # Un segundo celular no.
    assert client.post(f"/api/pets/{slug}/claim", json={}).status_code == 409
    # El vinculado confirma su llave.
    assert client.post(f"/api/pets/{slug}/claim", json={}, headers=P(tok)).json()["token"] == tok

    snap = client.post(f"/api/pets/{slug}/snapshots", json={"image": JPG, "thumb": JPG}, headers=P(tok))
    assert snap.status_code == 200, snap.text
    sid = snap.json()["id"]
    # Un desconocido con el link no puede borrar la foto; quien recibe sí.
    assert client.delete(f"/api/pets/{slug}/snapshots/{sid}").status_code == 403
    assert client.delete(f"/api/pets/{slug}/snapshots/{sid}", headers={"X-Player-Token": "inventada"}).status_code == 403
    assert client.post(f"/api/pets/{slug}/style", json={"app_style": "neon"}, headers=P(tok)).status_code == 200
    r = client.post(f"/api/pets/{slug}/save", content=json.dumps({"data": {"coins": 5}, "rev": 0, "player": tok}), headers={"Content-Type": "text/plain"})
    assert r.status_code == 200, r.text
    # Quien regaló también puede jugar su regalo.
    assert client.post(f"/api/pets/{slug}/feed", json={"food_name": "pizza"}, headers={"X-Owner-Token": owner}).status_code == 200
    # La llave de un regalo no sirve en otro.
    other = new_pet()
    assert client.post(f"/api/pets/{other['slug']}/style", json={"app_style": "neon"}, headers=P(tok)).status_code == 403
    assert client.delete(f"/api/pets/{slug}/snapshots/{sid}", headers=P(tok)).status_code == 200
    print("ok: solo quien recibe escribe")

    # Otro celular de quien recibe, con código.
    assert client.post(f"/api/pets/{slug}/link-code").status_code == 403
    code = client.post(f"/api/pets/{slug}/link-code", headers=P(tok)).json()["code"]
    assert len(code) == 6 and code.isdigit()
    wrong = "000000" if code != "000000" else "111111"
    assert client.post(f"/api/pets/{slug}/claim", json={"code": wrong}).status_code == 403
    assert client.post(f"/api/pets/{slug}/claim", json={"code": code}).json()["token"] == tok
    # El código se usa una sola vez.
    assert client.post(f"/api/pets/{slug}/claim", json={"code": code}).status_code == 410
    # 5 intentos fallidos lo anulan (no se puede adivinar).
    code = client.post(f"/api/pets/{slug}/link-code", headers=P(tok)).json()["code"]
    bad = [c for c in ("000000", "111111", "222222", "333333", "444444", "555555") if c != code][:5]
    for c in bad:
        client.post(f"/api/pets/{slug}/claim", json={"code": c})
    assert client.post(f"/api/pets/{slug}/claim", json={"code": code}).status_code == 410
    print("ok: vincular otro celular")

    # Quien regaló desvincula: la llave vieja deja de servir y el próximo
    # celular que abre el regalo queda vinculado. La partida sigue.
    assert client.post(f"/api/pets/{slug}/recipient/reset", json={}).status_code == 403
    assert client.post(f"/api/pets/{slug}/recipient/reset", json={"token": owner}).json() == {"ok": True}
    assert client.post(f"/api/pets/{slug}/style", json={"app_style": "pixel"}, headers=P(tok)).status_code == 403
    rc = client.post(f"/api/pets/{slug}/rincon", json={"token": owner}).json()
    assert rc["recipient_linked"] is False
    new_tok = client.post(f"/api/pets/{slug}/claim", json={}, headers=P(tok)).json()["token"]
    assert new_tok != tok
    assert client.get(f"/api/pets/{slug}/save").json()["data"] == {"coins": 5}
    assert client.post(f"/api/pets/{slug}/rincon", json={"token": owner}).json()["recipient_linked"] is True
    print("ok: desvincular")


def archivos():
    song = "data:audio/mpeg;base64," + base64.b64encode(b"ID3" + b"\0" * 64).decode()
    pet = new_pet(photos=[{"url": JPG, "used_for": "poster"}], songs=[{"source_type": "upload", "audio_data": song}],
                  decor_items=[{"name": "vinilo", "image": PNG, "price": 10}])
    slug, owner = pet["slug"], pet["owner_token"]
    got = client.get(f"/api/pets/{slug}").json()
    urls = [got["drawing_normal"], got["photos"][0]["url"], got["songs"][0]["audio_data"], got["decor_items"][0]["image"]]
    assert all(storage.is_media_url(u) for u in urls), urls
    # La fila ya no trae megas de base64.
    assert len(json.dumps(got)) < 4000, len(json.dumps(got))
    r = client.get(got["photos"][0]["url"])
    assert r.status_code == 200 and r.headers["content-type"] == "image/jpeg"
    assert r.content == base64.b64decode(JPG.split(",", 1)[1])
    assert r.headers["x-content-type-options"] == "nosniff"
    assert client.get(got["songs"][0]["audio_data"]).headers["content-type"] == "audio/mpeg"
    # El manifest usa la ruta (relativa al backend, que la sirve).
    assert client.get(f"/api/pets/{slug}/manifest.json").json()["icons"][0]["src"] == got["drawing_normal"]
    # Nada de SVG/HTML: se servirían desde el dominio del juego.
    svg = "data:image/svg+xml;base64," + base64.b64encode(b"<svg onload='alert(1)'/>").decode()
    assert client.post("/api/pets", json={"name": "X", "drawing_normal": svg, "drawing_feliz": PNG,
                                          "drawing_enojado": PNG, "acepta_datos": True}).status_code == 422
    # Rutas inventadas o que intentan salir de la carpeta.
    assert client.get("/media/..%2F..%2Fmain.py").status_code == 404
    assert client.get("/media/" + "0" * 32 + ".png").status_code == 404

    # Rediseño: el anterior se borra, el original queda (es el póster de recuerdo).
    tok = client.post(f"/api/pets/{slug}/claim", json={}).json()["token"]
    recipe = {"body": "mochi"}
    first = client.post(f"/api/pets/{slug}/redesign", json={"recipe": recipe, "drawing_normal": PNG, "drawing_feliz": PNG, "drawing_enojado": PNG}, headers=P(tok)).json()
    old = first["drawing_normal_redesign"]
    assert client.get(old).status_code == 200
    second = client.post(f"/api/pets/{slug}/redesign", json={"recipe": recipe, "drawing_normal": PNG, "drawing_feliz": PNG, "drawing_enojado": PNG}, headers=P(tok)).json()
    assert second["drawing_normal_redesign"] != old and client.get(old).status_code == 404
    assert client.get(got["drawing_normal"]).status_code == 200

    # Cartas, respuestas y álbum también van a archivos.
    letter = client.post(f"/api/pets/{slug}/letters", json={"text": "hola", "photo": PNG, "token": owner}).json()
    full = client.get(f"/api/pets/{slug}/letters/{letter['id']}").json()
    assert storage.is_media_url(full["photo"])
    reply = client.post(f"/api/pets/{slug}/replies", json={"kind": "foto", "photo": JPG}, headers=P(tok)).json()
    assert storage.is_media_url(client.get(f"/api/pets/{slug}/replies/{reply['id']}").json()["photo"])
    client.post(f"/api/pets/{slug}/snapshots", json={"image": JPG, "thumb": JPG}, headers=P(tok))
    print("ok: fotos y audios fuera de la base")

    # Borrar el regalo: se va todo, archivos incluidos.
    other_files = set(files())
    mine = set(u[len("/media/"):] for u in main._pet_media(database.SessionLocal(), database.SessionLocal().query(models.Pet).filter(models.Pet.slug == slug).first()))
    assert mine and mine <= other_files
    assert client.post(f"/api/pets/{slug}/delete", json={}).status_code == 403
    assert client.post(f"/api/pets/{slug}/delete", json={"token": tok}).status_code == 403
    r = client.post(f"/api/pets/{slug}/delete", json={"token": owner})
    assert r.status_code == 200 and r.json()["archivos"] == len(mine), r.text
    assert client.get(f"/api/pets/{slug}").status_code == 404
    assert not (mine & set(files())), "quedaron archivos del regalo borrado"
    with database.SessionLocal() as db:
        for model in (models.Letter, models.Reply, models.Snapshot, models.GameSave, models.Photo, models.Song):
            assert db.query(model).filter(model.pet_id.in_(
                db.query(models.Pet.id).filter(models.Pet.slug == slug))).count() == 0
    print("ok: borrar el regalo y sus datos")


def migracion():
    # Un regalo de antes: data URLs dentro de la fila.
    with database.SessionLocal() as db:
        pet = models.Pet(slug="viejo123", name="Vieja", drawing_normal=PNG, drawing_feliz=PNG, drawing_enojado=PNG)
        db.add(pet)
        db.flush()
        db.add(models.Photo(pet_id=pet.id, url=JPG, used_for=models.PhotoUseEnum.poster))
        db.commit()
    import migrate_media
    migrate_media.main(apply=False)
    with database.SessionLocal() as db:
        assert db.query(models.Pet).filter(models.Pet.slug == "viejo123").first().drawing_normal == PNG
    migrate_media.main(apply=True)
    got = client.get("/api/pets/viejo123").json()
    assert storage.is_media_url(got["drawing_normal"]) and storage.is_media_url(got["photos"][0]["url"])
    assert client.get(got["photos"][0]["url"]).status_code == 200
    migrate_media.main(apply=True)   # otra vez: no toca nada
    assert client.get("/api/pets/viejo123").json()["drawing_normal"] == got["drawing_normal"]
    print("ok: migración de regalos viejos")


if __name__ == "__main__":
    consentimiento()
    permisos()
    archivos()
    migracion()
