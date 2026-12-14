"""Saca de la base las fotos, dibujos y audios guardados como texto.

Los regalos creados antes de storage.py tienen sus imágenes y audios
como data URL (base64) dentro de las filas. Este script los pasa a
archivos (al mismo lugar que usa el servidor: MEDIA_BACKEND) y deja en
la base solo la ruta /media/…  Se puede correr varias veces: lo que ya
es una ruta no se toca.

Uso (con las mismas variables de entorno que el servidor):
    python migrate_media.py            # muestra cuánto movería, sin tocar nada
    python migrate_media.py --aplicar  # lo hace
"""
import sys

import database
import models
import storage

COLUMNS = [
    (models.Pet, ["drawing_normal", "drawing_feliz", "drawing_enojado",
                  "drawing_normal_redesign", "drawing_feliz_redesign", "drawing_enojado_redesign"]),
    (models.FoodPreference, ["image"]),
    (models.Photo, ["url"]),
    (models.Song, ["audio_data"]),
    (models.Outfit, ["drawing_normal", "drawing_feliz", "drawing_enojado"]),
    (models.DecorItem, ["image"]),
    (models.WhackTarget, ["image"]),
    (models.Letter, ["photo", "audio"]),
    (models.Reply, ["photo"]),
    (models.Snapshot, ["image", "thumb"]),
]


def main(apply):
    db = database.SessionLocal()
    moved = skipped = 0
    size = 0
    try:
        for model, cols in COLUMNS:
            for row in db.query(model).yield_per(50):
                for col in cols:
                    v = getattr(row, col)
                    if not isinstance(v, str) or not v.startswith("data:"):
                        continue
                    size += len(v)
                    if not apply:
                        moved += 1
                        continue
                    try:
                        setattr(row, col, storage.store(v))
                        moved += 1
                    except storage.MediaError as e:
                        skipped += 1
                        print(f"  se deja como está: {model.__tablename__}.{col} id={row.id} ({e})")
            if apply:
                db.commit()
    finally:
        db.close()
    verb = "Movidos" if apply else "Se moverían"
    print(f"{verb}: {moved} archivos (~{size / 1_000_000:.1f} MB de texto en la base). Sin mover: {skipped}.")
    if not apply:
        print("Para hacerlo de verdad: python migrate_media.py --aplicar")


if __name__ == "__main__":
    main("--aplicar" in sys.argv)
