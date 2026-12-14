import json
import os
import secrets
import string
from fastapi import FastAPI, Depends, HTTPException, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse, Response
from sqlalchemy.orm import Session

from datetime import datetime, timezone, timedelta
from typing import List

from sqlalchemy import text, func

import database
import models
import schemas
import licensing
import storage

# Versión de la política de tratamiento de datos que se acepta al crear
# (frontend/src/legal.js). Si la política cambia, se sube este número.
POLICY_VERSION = "2026-12-14"

models.Base.metadata.create_all(bind=database.engine)

# ── Columnas agregadas después de la primera versión ────────────────
#
# `create_all` solo crea tablas que faltan POR COMPLETO: si una tabla ya
# existe y el modelo gana una columna nueva, no la agrega. Sin esto,
# cualquier despliegue posterior al primero rompería en producción al
# consultar una columna que no está en la base — y encima en silencio,
# porque el arranque no falla, falla la primera petición.
#
# Por eso esto corre en CADA arranque y en los dos motores. Al agregar
# una columna nueva al modelo, agregarla también a esta lista.
LATE_COLUMNS = [
    ("songs", "source_type", "VARCHAR(10) DEFAULT 'embed'"),
    ("songs", "audio_data", "TEXT"),
    ("photos", "price", "INTEGER DEFAULT 0"),
    ("pets", "recipe_original", "TEXT"),
    ("pets", "recipe_redesign", "TEXT"),
    ("pets", "drawing_normal_redesign", "TEXT"),
    ("pets", "drawing_feliz_redesign", "TEXT"),
    ("pets", "drawing_enojado_redesign", "TEXT"),
    ("pets", "active_design", "VARCHAR(10) DEFAULT 'original'"),
    ("pets", "app_style", "VARCHAR(16)"),
    ("outfits", "recipe", "TEXT"),
    ("pets", "owner_token", "VARCHAR(40)"),
    ("pets", "profile", "TEXT"),
    ("letters", "kind", "VARCHAR(12) DEFAULT 'carta'"),
    ("letters", "open_at", "TIMESTAMP"),
    ("letters", "payload", "TEXT"),
    ("letters", "audio", "TEXT"),
    ("letters", "opened_at", "TIMESTAMP"),
    ("pets", "recipient_token", "VARCHAR(40)"),
    ("pets", "recipient_linked_at", "TIMESTAMP"),
    ("pets", "link_code", "VARCHAR(8)"),
    ("pets", "link_code_expires", "TIMESTAMP"),
    ("pets", "link_code_tries", "INTEGER DEFAULT 0"),
    ("pets", "consent_at", "TIMESTAMP"),
    ("pets", "consent_version", "VARCHAR(20)"),
    ("pets", "recipient_consent_at", "TIMESTAMP"),
]


def ensure_late_columns():
    is_sqlite = database.DATABASE_URL.startswith("sqlite")
    with database.engine.connect() as conn:
        for table, column, coltype in LATE_COLUMNS:
            if is_sqlite:
                # SQLite no admite ADD COLUMN IF NOT EXISTS: hay que mirar antes.
                existing = [r[1] for r in conn.execute(text(f"PRAGMA table_info({table})"))]
                if column in existing:
                    continue
                conn.execute(text(f"ALTER TABLE {table} ADD COLUMN {column} {coltype}"))
            else:
                # Postgres sí lo admite, así que es idempotente de por sí.
                conn.execute(text(f"ALTER TABLE {table} ADD COLUMN IF NOT EXISTS {column} {coltype}"))
        conn.commit()


ensure_late_columns()

app = FastAPI(title="Tamamochi API")

# Tope del cuerpo de una petición (se registra ANTES que CORS para que
# la respuesta 413 también lleve las cabeceras CORS y el navegador la lea). Los esquemas ya limitan cada campo,
# pero así un cuerpo gigante se corta antes de leerlo entero en memoria.
MAX_BODY_BYTES = int(os.getenv("MAX_BODY_MB", "50")) * 1024 * 1024


@app.middleware("http")
async def limit_body_size(request: Request, call_next):
    length = request.headers.get("content-length")
    if length and length.isdigit() and int(length) > MAX_BODY_BYTES:
        return JSONResponse(status_code=413, content={"detail": "demasiado-grande"})
    return await call_next(request)



# CORS: el frontend (Vite en :5173 en local, o el dominio de Netlify en
# producción) vive en otro origen que el backend, así que el navegador
# bloquea las peticiones sin estas cabeceras. En local abrimos todo; en
# producción pon ALLOWED_ORIGINS="https://tudominio.com" (separado por comas).
_origins_env = os.getenv("ALLOWED_ORIGINS", "").strip()
allow_origins = [o.strip() for o in _origins_env.split(",") if o.strip()] or ["*"]
app.add_middleware(
    CORSMiddleware,
    allow_origins=allow_origins,
    allow_credentials=False,
    allow_methods=["*"],
    allow_headers=["*"],
)

ALPHABET = string.ascii_lowercase + string.digits


def generate_slug(length=8):
    return "".join(secrets.choice(ALPHABET) for _ in range(length))


# Poner REQUIRE_ACCESS_KEY=0 desactiva el cobro (util en desarrollo).
# En produccion se deja activado: sin llave no se crea nada.
REQUIRE_ACCESS_KEY = os.getenv("REQUIRE_ACCESS_KEY", "1") != "0"


def _claim_access_key(db: Session, raw_key: str, slug: str):
    """Comprueba y GASTA una llave. Devuelve el objeto o lanza HTTPException.

    El gasto se hace con un UPDATE condicional (`used_by_slug IS NULL`)
    en vez de leer-y-luego-escribir. Si dos personas envian la misma
    llave a la vez, la base solo deja pasar a una: la segunda ve 0 filas
    afectadas y recibe el error. Con leer-y-escribir las dos podrian
    pasar el chequeo antes de que ninguna escribiera.
    """
    normalized = licensing.normalize_key(raw_key or "")
    if not normalized:
        raise HTTPException(status_code=400, detail="clave-invalida")

    key_hash = licensing.hash_key(normalized)
    row = db.query(models.AccessKey).filter(models.AccessKey.key_hash == key_hash).first()
    if not row:
        raise HTTPException(status_code=400, detail="clave-invalida")
    if row.used_by_slug:
        raise HTTPException(status_code=409, detail="clave-usada")

    claimed = (db.query(models.AccessKey)
               .filter(models.AccessKey.key_hash == key_hash,
                       models.AccessKey.used_by_slug.is_(None))
               .update({"used_by_slug": slug, "used_at": datetime.now(timezone.utc)},
                       synchronize_session=False))
    if claimed != 1:
        raise HTTPException(status_code=409, detail="clave-usada")
    return row


@app.post("/api/access-keys/check")
def check_access_key(payload: schemas.AccessKeyCheck, db: Session = Depends(database.get_db)):
    """Dice si una llave sirve, SIN gastarla.

    Es solo para que el asistente avise pronto; la validacion de verdad
    vuelve a hacerse al crear la mascota. Nunca revela nada mas que
    valida/usada/invalida, asi que no sirve para descubrir llaves.
    """
    if not REQUIRE_ACCESS_KEY:
        return {"estado": "ok", "requerida": False}
    normalized = licensing.normalize_key(payload.key or "")
    if not normalized:
        return {"estado": "invalida", "requerida": True}
    row = db.query(models.AccessKey).filter(
        models.AccessKey.key_hash == licensing.hash_key(normalized)).first()
    if not row:
        return {"estado": "invalida", "requerida": True}
    if row.used_by_slug:
        return {"estado": "usada", "requerida": True}
    return {"estado": "ok", "requerida": True}


@app.get("/api/access-keys/required")
def access_key_required():
    return {"requerida": REQUIRE_ACCESS_KEY}


class _Media:
    """Guarda los data URL de una petición como archivos (storage.py) y,
    si la petición falla a mitad de camino, borra los que alcanzó a
    guardar para no dejar archivos huérfanos."""

    def __init__(self):
        self.saved = []

    def __call__(self, value):
        try:
            out = storage.store(value)
        except storage.MediaError as e:
            raise HTTPException(status_code=422, detail=f"archivo-{e}")
        if out is not value and storage.is_media_url(out):
            self.saved.append(out)
        return out

    def rollback(self):
        for url in self.saved:
            storage.discard(url)
        self.saved = []


@app.post("/api/pets", response_model=schemas.PetCreated)
def create_pet(payload: schemas.PetCreate, db: Session = Depends(database.get_db)):
    # Sin la autorización de tratamiento de datos no se crea nada (ni se
    # gasta la llave).
    if not payload.acepta_datos:
        raise HTTPException(status_code=400, detail="falta-autorizacion")

    slug = generate_slug()
    while db.query(models.Pet).filter(models.Pet.slug == slug).first():
        slug = generate_slug()

    # La llave se gasta ANTES de escribir nada mas. Si algo falla despues,
    # el rollback deshace tambien el gasto y la llave sigue sirviendo.
    if REQUIRE_ACCESS_KEY:
        _claim_access_key(db, payload.access_key, slug)

    media = _Media()
    try:
        pet = models.Pet(
            slug=slug,
            name=payload.name,
            creator_name=payload.creator_name,
            recipient_name=payload.recipient_name,
            drawing_normal=media(payload.drawing_normal),
            drawing_feliz=media(payload.drawing_feliz),
            drawing_enojado=media(payload.drawing_enojado),
            recipe_original=payload.recipe_original,
            app_style=payload.app_style,
            owner_token=secrets.token_urlsafe(18),
            profile=payload.profile,
            consent_at=_now(),
            consent_version=payload.version_politica or POLICY_VERSION,
        )
        db.add(pet)
        db.flush()

        for f in payload.food_preferences:
            db.add(models.FoodPreference(
                pet_id=pet.id, food_name=f.food_name,
                preference=f.preference, reaction_message=f.reaction_message,
                image=media(f.image),
            ))
        for p in payload.phrases:
            db.add(models.Phrase(pet_id=pet.id, category=p.category, text=p.text))
        for ph in payload.photos:
            db.add(models.Photo(pet_id=pet.id, url=media(ph.url), caption=ph.caption, used_for=ph.used_for, price=ph.price))
        for s in payload.songs:
            db.add(models.Song(
                pet_id=pet.id, title=s.title, source_type=s.source_type,
                embed_url=s.embed_url or "", audio_data=media(s.audio_data),
            ))
        for o in payload.outfits:
            db.add(models.Outfit(
                pet_id=pet.id, name=o.name, price=o.price,
                drawing_normal=media(o.drawing_normal), drawing_feliz=media(o.drawing_feliz),
                drawing_enojado=media(o.drawing_enojado),
                recipe=o.recipe,
            ))

        for d in payload.decor_items:
            db.add(models.DecorItem(
                pet_id=pet.id, name=d.name, description=d.description,
                price=d.price, image=media(d.image), ratio=d.ratio,
            ))

        for w in payload.whack_targets:
            db.add(models.WhackTarget(pet_id=pet.id, name=w.name, image=media(w.image)))

        db.commit()
    except Exception:
        db.rollback()
        media.rollback()
        raise
    db.refresh(pet)
    return pet


@app.get("/api/pets/{slug}", response_model=schemas.PetOut)
def get_pet(slug: str, db: Session = Depends(database.get_db)):
    pet = db.query(models.Pet).filter(models.Pet.slug == slug).first()
    if not pet:
        raise HTTPException(status_code=404, detail="Mascota no encontrada")
    return pet


@app.get("/api/pets/{slug}/manifest.json")
def get_manifest(slug: str, db: Session = Depends(database.get_db)):
    pet = db.query(models.Pet).filter(models.Pet.slug == slug).first()
    if not pet:
        raise HTTPException(status_code=404, detail="Mascota no encontrada")
    return {
        "name": pet.name,
        "short_name": pet.name[:12],
        "start_url": f"/p/{slug}",
        "display": "standalone",
        "background_color": "#FBF1EC",
        "theme_color": "#D8697F",
        "icons": [
            {"src": pet.drawing_normal, "sizes": "320x320", "type": "image/png"},
        ],
    }


@app.post("/api/pets/{slug}/feed", response_model=schemas.FeedResponse)
def feed_pet(slug: str, payload: schemas.FeedRequest, request: Request, db: Session = Depends(database.get_db)):
    pet = db.query(models.Pet).filter(models.Pet.slug == slug).first()
    if not pet:
        raise HTTPException(status_code=404, detail="Mascota no encontrada")
    _require_player(pet, request)

    # Comparación exacta sin distinguir mayúsculas. Antes era un ILIKE:
    # un nombre con "%" o "_" funcionaba como comodín y podía dar la
    # reacción de otra comida.
    food = (
        db.query(models.FoodPreference)
        .filter(models.FoodPreference.pet_id == pet.id,
                func.lower(models.FoodPreference.food_name) == payload.food_name.strip().lower())
        .first()
    )

    # Alimentar sube el HAMBRE y cambia el ánimo, pero NUNCA el amor.
    # El amor sólo sube bañando a la mascota o jugando minijuegos.
    if food and food.preference == models.PreferenceEnum.gusta:
        pet.current_mood = "feliz"
        pet.hunger_meter = min(100, pet.hunger_meter + 20)
        message = food.reaction_message
    elif food and food.preference == models.PreferenceEnum.no_gusta:
        pet.current_mood = "enojado"
        pet.hunger_meter = min(100, pet.hunger_meter + 5)
        message = food.reaction_message
    else:
        pet.current_mood = "normal"
        pet.hunger_meter = min(100, pet.hunger_meter + 10)
        message = "Ñam, gracias por la comida."

    db.commit()
    db.refresh(pet)
    return schemas.FeedResponse(
        mood=pet.current_mood,
        hunger_meter=pet.hunger_meter,
        love_meter=pet.love_meter,
        reaction_message=message,
    )


@app.post("/api/pets/{slug}/redesign", response_model=schemas.PetOut)
def redesign_pet(slug: str, payload: schemas.RedesignIn, request: Request, db: Session = Depends(database.get_db)):
    """Guarda un rediseño hecho por quien recibe el regalo.

    Solo hay DOS diseños posibles, nunca un historial: el original (que
    nunca se toca) y el rediseño (se sobreescribe si se rediseña de nuevo).
    La PRIMERA vez que se rediseña, el diseño original que se está por
    reemplazar queda guardado como un póster de recuerdo gratis.
    """
    pet = db.query(models.Pet).filter(models.Pet.slug == slug).first()
    if not pet:
        raise HTTPException(status_code=404, detail="Mascota no encontrada")
    _require_player(pet, request)

    # Pets creados antes de este feature nunca mandaron recipe_original:
    # se rellena con el recipe actual para no dejar el campo vacío.
    if not pet.recipe_original:
        pet.recipe_original = json.dumps(payload.recipe)

    if pet.recipe_redesign is None:
        db.add(models.Photo(
            pet_id=pet.id,
            url=pet.drawing_normal,
            caption="El diseño que te hizo tu pareja",
            used_for=models.PhotoUseEnum.poster,
        ))

    media = _Media()
    old = [pet.drawing_normal_redesign, pet.drawing_feliz_redesign, pet.drawing_enojado_redesign]
    try:
        pet.recipe_redesign = json.dumps(payload.recipe)
        pet.drawing_normal_redesign = media(payload.drawing_normal)
        pet.drawing_feliz_redesign = media(payload.drawing_feliz)
        pet.drawing_enojado_redesign = media(payload.drawing_enojado)
        pet.active_design = "redesign"
        db.commit()
    except Exception:
        db.rollback()
        media.rollback()
        raise
    # El rediseño anterior se reemplaza (nunca hay historial): sus
    # archivos ya no los usa nadie.
    for url in old:
        storage.discard(url)
    db.refresh(pet)
    return pet


@app.post("/api/pets/{slug}/design", response_model=schemas.PetOut)
def set_active_design(slug: str, payload: schemas.ActiveDesignIn, request: Request, db: Session = Depends(database.get_db)):
    """Alterna cuál de los dos diseños se muestra. No cobra nada: el pago de
    1000 monedas ya se validó y descontó en el cliente antes de rediseñar."""
    pet = db.query(models.Pet).filter(models.Pet.slug == slug).first()
    if not pet:
        raise HTTPException(status_code=404, detail="Mascota no encontrada")
    _require_player(pet, request)
    if payload.active_design == "redesign" and pet.recipe_redesign is None:
        raise HTTPException(status_code=400, detail="todavia no hay rediseno")

    pet.active_design = payload.active_design
    db.commit()
    db.refresh(pet)
    return pet


# ── Buzón: lo que quien regaló sigue mandando ──────────────────────
# Cartas, notas, paquetes, notas de voz y cartas con fecha (ver
# PLAN_REGALO_VIVO.md). El juego las reparte de a poco; acá solo se
# guardan y se cuida que una carta con fecha no se lea antes de tiempo.

LETTERS_PER_DAY = 15
REPLIES_PER_DAY = 20


def _now():
    return datetime.now(timezone.utc).replace(tzinfo=None)


def _pet_or_404(db, slug):
    pet = db.query(models.Pet).filter(models.Pet.slug == slug).first()
    if not pet:
        raise HTTPException(status_code=404, detail="Mascota no encontrada")
    return pet


def _can_write(db, pet, auth):
    """¿Es quien regaló? Con la llave del buzón, o con la llave de acceso
    que creó esta mascota (sirve también para los regalos de antes del
    buzón, que no tienen llave de buzón)."""
    if auth.token and pet.owner_token and secrets.compare_digest(auth.token, pet.owner_token):
        return True
    normalized = licensing.normalize_key(auth.access_key or "")
    if normalized:
        row = db.query(models.AccessKey).filter(models.AccessKey.key_hash == licensing.hash_key(normalized)).first()
        if row and row.used_by_slug == pet.slug:
            return True
    return False


def _same(a, b):
    return bool(a and b and secrets.compare_digest(str(a), str(b)))


def _is_player(pet, request: Request, player=None, owner=None):
    """¿Puede escribir en la partida de quien recibe? Su dispositivo
    vinculado (cabecera X-Player-Token) o quien regaló (X-Owner-Token,
    que también juega su regalo para probarlo). `player` / `owner` sirven
    para el guardado, que los manda en el cuerpo."""
    player = request.headers.get("x-player-token") or player
    owner = request.headers.get("x-owner-token") or owner
    return _same(player, pet.recipient_token) or _same(owner, pet.owner_token)


def _require_player(pet, request: Request, player=None, owner=None):
    if not _is_player(pet, request, player, owner):
        raise HTTPException(status_code=403, detail="sin-permiso")


def _iso(dt):
    return dt.isoformat() if dt else None


def _parse_when(v):
    """Fecha u hora ISO del navegador → datetime UTC sin zona."""
    if not v:
        return None
    try:
        d = datetime.fromisoformat(v.replace("Z", "+00:00"))
    except ValueError:
        raise HTTPException(status_code=400, detail="fecha-invalida")
    if d.tzinfo:
        d = d.astimezone(timezone.utc).replace(tzinfo=None)
    return d


def _letter_out(l, with_media, giver=False):
    locked = bool(l.open_at and l.open_at > _now()) and not giver
    return schemas.LetterOut(
        id=l.id, kind=l.kind or "carta",
        text="" if locked else l.text,
        has_photo=bool(l.photo) and not locked,
        photo=l.photo if (with_media and not locked) else None,
        has_audio=bool(l.audio) and not locked,
        audio=l.audio if (with_media and not locked) else None,
        payload=None if locked else l.payload,
        open_at=_iso(l.open_at), locked=locked, opened_at=_iso(l.opened_at),
        created_at=_iso(l.created_at),
    )


@app.post("/api/pets/{slug}/mailbox/check")
def check_mailbox(slug: str, payload: schemas.MailboxAuth, db: Session = Depends(database.get_db)):
    pet = _pet_or_404(db, slug)
    return {"ok": _can_write(db, pet, payload)}


@app.post("/api/pets/{slug}/letters", response_model=schemas.LetterOut)
def send_letter(slug: str, payload: schemas.LetterIn, db: Session = Depends(database.get_db)):
    pet = _pet_or_404(db, slug)
    if not _can_write(db, pet, payload):
        raise HTTPException(status_code=403, detail="sin-permiso")
    if not payload.text.strip() and not payload.photo and not payload.audio and not payload.payload:
        raise HTTPException(status_code=400, detail="vacia")
    if payload.kind == "voz" and not payload.audio:
        raise HTTPException(status_code=400, detail="falta-audio")
    if payload.kind == "paquete" and not payload.payload:
        raise HTTPException(status_code=400, detail="falta-paquete")
    since = _now() - timedelta(days=1)
    recent = db.query(models.Letter).filter(models.Letter.pet_id == pet.id, models.Letter.created_at >= since).count()
    if recent >= LETTERS_PER_DAY:
        raise HTTPException(status_code=429, detail="muchas-cartas")
    media = _Media()
    try:
        letter = models.Letter(
            pet_id=pet.id, text=payload.text.strip(), photo=media(payload.photo or None),
            kind=payload.kind, open_at=_parse_when(payload.open_at),
            payload=payload.payload or None, audio=media(payload.audio or None),
        )
        db.add(letter)
        db.commit()
    except Exception:
        db.rollback()
        media.rollback()
        raise
    db.refresh(letter)
    return _letter_out(letter, False, giver=True)


# Las cartas, sin fotos ni audios (pesan): `after` devuelve solo las más
# nuevas que esa. Las cerradas (con fecha) vienen sin contenido.
@app.get("/api/pets/{slug}/letters", response_model=List[schemas.LetterOut])
def list_letters(slug: str, after: int = 0, db: Session = Depends(database.get_db)):
    pet = _pet_or_404(db, slug)
    rows = (db.query(models.Letter).filter(models.Letter.pet_id == pet.id, models.Letter.id > after)
            .order_by(models.Letter.id.asc()).limit(50).all())
    return [_letter_out(l, False) for l in rows]


@app.get("/api/pets/{slug}/letters/{letter_id}", response_model=schemas.LetterOut)
def get_letter(slug: str, letter_id: int, db: Session = Depends(database.get_db)):
    pet = _pet_or_404(db, slug)
    letter = db.query(models.Letter).filter(models.Letter.pet_id == pet.id, models.Letter.id == letter_id).first()
    if not letter:
        raise HTTPException(status_code=404, detail="Carta no encontrada")
    return _letter_out(letter, True)


@app.post("/api/pets/{slug}/letters/{letter_id}/opened", response_model=schemas.LetterOut)
def mark_letter_opened(slug: str, letter_id: int, request: Request, db: Session = Depends(database.get_db)):
    """Quien recibe abrió la carta: quien regaló lo ve en su rincón."""
    pet = _pet_or_404(db, slug)
    _require_player(pet, request)
    letter = db.query(models.Letter).filter(models.Letter.pet_id == pet.id, models.Letter.id == letter_id).first()
    if not letter:
        raise HTTPException(status_code=404, detail="Carta no encontrada")
    if letter.open_at and letter.open_at > _now():
        raise HTTPException(status_code=409, detail="todavia-cerrada")
    if not letter.opened_at:
        letter.opened_at = _now()
        db.commit()
        db.refresh(letter)
    return _letter_out(letter, False)


@app.put("/api/pets/{slug}/profile")
def save_profile(slug: str, payload: schemas.ProfileIn, db: Session = Depends(database.get_db)):
    pet = _pet_or_404(db, slug)
    if not _can_write(db, pet, payload):
        raise HTTPException(status_code=403, detail="sin-permiso")
    pet.profile = payload.profile
    db.commit()
    return {"profile": pet.profile}


# ── Lo que quien recibe le manda de vuelta ──────────────────────────

def _reply_out(r, with_photo=False):
    return schemas.ReplyOut(
        id=r.id, kind=r.kind, text=r.text, has_photo=bool(r.photo),
        photo=r.photo if with_photo else None, ref=r.ref, answer=r.answer,
        done=bool(r.done_at), seen=bool(r.seen_at), created_at=_iso(r.created_at),
    )


@app.post("/api/pets/{slug}/replies", response_model=schemas.ReplyOut)
def send_reply(slug: str, payload: schemas.ReplyIn, request: Request, db: Session = Depends(database.get_db)):
    pet = _pet_or_404(db, slug)
    _require_player(pet, request)
    if not (payload.text or "").strip() and not payload.photo and not payload.ref:
        raise HTTPException(status_code=400, detail="vacia")
    since = _now() - timedelta(days=1)
    recent = db.query(models.Reply).filter(models.Reply.pet_id == pet.id, models.Reply.created_at >= since).count()
    if recent >= REPLIES_PER_DAY:
        raise HTTPException(status_code=429, detail="muchas")
    media = _Media()
    try:
        r = models.Reply(pet_id=pet.id, kind=payload.kind, text=(payload.text or "").strip() or None,
                         photo=media(payload.photo or None), ref=payload.ref)
        db.add(r)
        db.commit()
    except Exception:
        db.rollback()
        media.rollback()
        raise
    db.refresh(r)
    return _reply_out(r)


# El juego pregunta por respuestas a sus preguntas y cupones cumplidos.
@app.get("/api/pets/{slug}/replies", response_model=List[schemas.ReplyOut])
def list_replies(slug: str, db: Session = Depends(database.get_db)):
    pet = _pet_or_404(db, slug)
    rows = (db.query(models.Reply).filter(models.Reply.pet_id == pet.id)
            .order_by(models.Reply.id.desc()).limit(80).all())
    return [_reply_out(r) for r in rows]


@app.get("/api/pets/{slug}/replies/{reply_id}", response_model=schemas.ReplyOut)
def get_reply(slug: str, reply_id: int, db: Session = Depends(database.get_db)):
    pet = _pet_or_404(db, slug)
    r = db.query(models.Reply).filter(models.Reply.pet_id == pet.id, models.Reply.id == reply_id).first()
    if not r:
        raise HTTPException(status_code=404, detail="no-existe")
    return _reply_out(r, True)


@app.post("/api/pets/{slug}/replies/{reply_id}/answer", response_model=schemas.ReplyOut)
def answer_reply(slug: str, reply_id: int, payload: schemas.ReplyAnswerIn, db: Session = Depends(database.get_db)):
    pet = _pet_or_404(db, slug)
    if not _can_write(db, pet, payload):
        raise HTTPException(status_code=403, detail="sin-permiso")
    r = db.query(models.Reply).filter(models.Reply.pet_id == pet.id, models.Reply.id == reply_id).first()
    if not r:
        raise HTTPException(status_code=404, detail="no-existe")
    if payload.answer is not None and payload.answer.strip():
        r.answer = payload.answer.strip()
    if payload.done and not r.done_at:
        r.done_at = _now()
    r.seen_at = r.seen_at or _now()
    db.commit()
    db.refresh(r)
    return _reply_out(r)


@app.post("/api/pets/{slug}/rincon", response_model=schemas.RinconOut)
def rincon(slug: str, payload: schemas.MailboxAuth, db: Session = Depends(database.get_db)):
    """Todo lo que ve quien regaló en su rincón, de una vez. Marca como
    vistas las respuestas nuevas de quien recibe."""
    pet = _pet_or_404(db, slug)
    if not _can_write(db, pet, payload):
        raise HTTPException(status_code=403, detail="sin-permiso")
    letters = (db.query(models.Letter).filter(models.Letter.pet_id == pet.id)
               .order_by(models.Letter.id.desc()).limit(120).all())
    replies = (db.query(models.Reply).filter(models.Reply.pet_id == pet.id)
               .order_by(models.Reply.id.desc()).limit(120).all())
    out_replies = [_reply_out(r) for r in replies]
    recipient_linked = bool(pet.recipient_token)
    now = _now()
    for r in replies:
        if not r.seen_at:
            r.seen_at = now
    save = db.query(models.GameSave).filter(models.GameSave.pet_id == pet.id).first()
    db.commit()
    active = pet.recipe_redesign if pet.active_design == "redesign" and pet.recipe_redesign else pet.recipe_original
    return schemas.RinconOut(
        slug=pet.slug, name=pet.name, creator_name=pet.creator_name, recipient_name=pet.recipient_name,
        recipe=active, app_style=pet.app_style, profile=pet.profile, created_at=_iso(pet.created_at),
        last_seen_day=save.updated_at.date().isoformat() if save and save.updated_at else None,
        recipient_linked=recipient_linked,
        letters=[_letter_out(l, False, giver=True) for l in letters],
        replies=out_replies,
    )


# ── Álbum de fotos ──────────────────────────────────────────────────

SNAPSHOTS_PER_DAY = 30
SNAPSHOTS_MAX = 120   # al pasarse, se borran las más viejas


def _snap_out(s, full=False):
    return schemas.SnapshotOut(
        id=s.id, thumb=s.thumb, image=s.image if full else None, caption=s.caption,
        created_at=s.created_at.isoformat() if s.created_at else None,
    )


@app.post("/api/pets/{slug}/snapshots", response_model=schemas.SnapshotOut)
def add_snapshot(slug: str, payload: schemas.SnapshotIn, request: Request, db: Session = Depends(database.get_db)):
    pet = _pet_or_404(db, slug)
    _require_player(pet, request)
    since = datetime.now(timezone.utc).replace(tzinfo=None) - timedelta(days=1)
    q = db.query(models.Snapshot).filter(models.Snapshot.pet_id == pet.id)
    if q.filter(models.Snapshot.created_at >= since).count() >= SNAPSHOTS_PER_DAY:
        raise HTTPException(status_code=429, detail="muchas-fotos")
    media = _Media()
    pruned = []
    try:
        snap = models.Snapshot(pet_id=pet.id, image=media(payload.image), thumb=media(payload.thumb),
                               caption=(payload.caption or "").strip() or None)
        db.add(snap)
        db.flush()
        extra = q.count() - SNAPSHOTS_MAX
        if extra > 0:
            for old in q.order_by(models.Snapshot.id.asc()).limit(extra).all():
                pruned += [old.image, old.thumb]
                db.delete(old)
        db.commit()
    except Exception:
        db.rollback()
        media.rollback()
        raise
    for url in pruned:
        storage.discard(url)
    db.refresh(snap)
    return _snap_out(snap)


# El álbum: miniaturas, de la más nueva a la más vieja.
@app.get("/api/pets/{slug}/snapshots", response_model=List[schemas.SnapshotOut])
def list_snapshots(slug: str, db: Session = Depends(database.get_db)):
    pet = _pet_or_404(db, slug)
    rows = db.query(models.Snapshot).filter(models.Snapshot.pet_id == pet.id).order_by(models.Snapshot.id.desc()).limit(SNAPSHOTS_MAX).all()
    return [_snap_out(s) for s in rows]


@app.get("/api/pets/{slug}/snapshots/{snap_id}", response_model=schemas.SnapshotOut)
def get_snapshot(slug: str, snap_id: int, db: Session = Depends(database.get_db)):
    pet = _pet_or_404(db, slug)
    snap = db.query(models.Snapshot).filter(models.Snapshot.pet_id == pet.id, models.Snapshot.id == snap_id).first()
    if not snap:
        raise HTTPException(status_code=404, detail="Foto no encontrada")
    return _snap_out(snap, full=True)


@app.delete("/api/pets/{slug}/snapshots/{snap_id}")
def delete_snapshot(slug: str, snap_id: int, request: Request, db: Session = Depends(database.get_db)):
    pet = _pet_or_404(db, slug)
    _require_player(pet, request)
    snap = db.query(models.Snapshot).filter(models.Snapshot.pet_id == pet.id, models.Snapshot.id == snap_id).first()
    if not snap:
        raise HTTPException(status_code=404, detail="Foto no encontrada")
    files = [snap.image, snap.thumb]
    db.delete(snap)
    db.commit()
    for url in files:
        storage.discard(url)
    return {"ok": True}


# ── Partida guardada ────────────────────────────────────────────────

def _save_out(row):
    if not row:
        return schemas.GameSaveOut()
    return schemas.GameSaveOut(data=json.loads(row.data), rev=row.rev, saved_at=row.saved_at or 0)


@app.get("/api/pets/{slug}/save", response_model=schemas.GameSaveOut)
def get_save(slug: str, db: Session = Depends(database.get_db)):
    pet = db.query(models.Pet).filter(models.Pet.slug == slug).first()
    if not pet:
        raise HTTPException(status_code=404, detail="Mascota no encontrada")
    return _save_out(db.query(models.GameSave).filter(models.GameSave.pet_id == pet.id).first())


# POST y no PUT, y el cuerpo se lee a mano: así el navegador lo puede
# mandar como texto plano, sin la consulta previa de CORS, y también con
# `keepalive` al cerrar la pestaña (lo que no se guardó al irse, se
# perdía).
@app.post("/api/pets/{slug}/save", response_model=schemas.GameSaveOut)
async def post_save(slug: str, request: Request, db: Session = Depends(database.get_db)):
    try:
        payload = schemas.GameSaveIn.model_validate_json(await request.body())
    except ValueError:
        raise HTTPException(status_code=422, detail="datos")
    pet = db.query(models.Pet).filter(models.Pet.slug == slug).first()
    if not pet:
        raise HTTPException(status_code=404, detail="Mascota no encontrada")
    _require_player(pet, request, payload.player, payload.owner)

    data = json.dumps(payload.data)
    now = datetime.now(timezone.utc)
    row = db.query(models.GameSave).filter(models.GameSave.pet_id == pet.id).first()
    if row is None:
        db.add(models.GameSave(pet_id=pet.id, data=data, rev=1, saved_at=payload.saved_at, updated_at=now))
        try:
            db.commit()
        except Exception:
            # Dos dispositivos guardaron por primera vez a la vez: gana el
            # primero y el otro recibe su versión, igual que abajo.
            db.rollback()
            row = db.query(models.GameSave).filter(models.GameSave.pet_id == pet.id).first()
            return JSONResponse(status_code=409, content={"detail": "conflicto", **_save_out(row).model_dump()})
        return schemas.GameSaveOut(rev=1, saved_at=payload.saved_at)

    # Guardado condicional (como al gastar una llave): solo se escribe si
    # nadie guardó desde la versión que tenía este dispositivo.
    new_rev = payload.rev + 1
    changed = (db.query(models.GameSave)
               .filter(models.GameSave.pet_id == pet.id, models.GameSave.rev == payload.rev)
               .update({"data": data, "rev": new_rev, "saved_at": payload.saved_at, "updated_at": now},
                       synchronize_session=False))
    db.commit()
    if changed != 1:
        db.refresh(row)
        return JSONResponse(status_code=409, content={"detail": "conflicto", **_save_out(row).model_dump()})
    # Sin devolver la partida: el dispositivo ya la tiene.
    return schemas.GameSaveOut(rev=new_rev, saved_at=payload.saved_at)


@app.post("/api/pets/{slug}/style", response_model=schemas.StyleIn)
def set_style(slug: str, payload: schemas.StyleIn, request: Request, db: Session = Depends(database.get_db)):
    """Guarda el estilo visual que eligió quien recibe el regalo, para
    que lo vea igual desde cualquier dispositivo."""
    pet = db.query(models.Pet).filter(models.Pet.slug == slug).first()
    if not pet:
        raise HTTPException(status_code=404, detail="Mascota no encontrada")
    _require_player(pet, request)
    pet.app_style = payload.app_style
    db.commit()
    return schemas.StyleIn(app_style=pet.app_style)


# ── Dispositivos de quien recibe ────────────────────────────────────
# Ver Pet.recipient_token. El juego llama a /claim al abrir el regalo en
# un dispositivo que todavía no tiene llave.

LINK_CODE_MINUTES = 15
LINK_CODE_TRIES = 5


@app.post("/api/pets/{slug}/claim", response_model=schemas.ClaimOut)
def claim_recipient(slug: str, payload: schemas.ClaimIn, request: Request, db: Session = Depends(database.get_db)):
    pet = _pet_or_404(db, slug)
    now = _now()

    # Este dispositivo ya está vinculado: solo se confirma.
    current = request.headers.get("x-player-token")
    if _same(current, pet.recipient_token):
        return schemas.ClaimOut(token=current)

    if payload.code:
        # Otro celular de quien recibe, con el código que le dio el primero.
        # Un código vale 15 minutos y 5 intentos: no se puede adivinar.
        if not pet.link_code or not pet.recipient_token or (pet.link_code_expires and pet.link_code_expires < now):
            raise HTTPException(status_code=410, detail="codigo-vencido")
        if not _same(payload.code.strip(), pet.link_code):
            pet.link_code_tries = (pet.link_code_tries or 0) + 1
            if pet.link_code_tries >= LINK_CODE_TRIES:
                pet.link_code = None
            db.commit()
            raise HTTPException(status_code=403, detail="codigo-incorrecto")
        token = pet.recipient_token
        pet.link_code = None
        db.commit()
        return schemas.ClaimOut(token=token)

    # Primer dispositivo: gana el primero (UPDATE condicional, como las
    # llaves de acceso). Abrir el regalo cuenta como aceptar la política
    # de datos: la pantalla de apertura lo dice junto al botón.
    token = secrets.token_urlsafe(18)
    claimed = (db.query(models.Pet)
               .filter(models.Pet.id == pet.id, models.Pet.recipient_token.is_(None))
               .update({"recipient_token": token, "recipient_linked_at": now, "recipient_consent_at": now},
                       synchronize_session=False))
    db.commit()
    if claimed != 1:
        raise HTTPException(status_code=409, detail="ya-vinculado")
    return schemas.ClaimOut(token=token)


@app.post("/api/pets/{slug}/link-code", response_model=schemas.LinkCodeOut)
def new_link_code(slug: str, request: Request, db: Session = Depends(database.get_db)):
    """Código de 6 dígitos para vincular otro celular de quien recibe."""
    pet = _pet_or_404(db, slug)
    _require_player(pet, request)
    if not pet.recipient_token:
        raise HTTPException(status_code=409, detail="sin-vincular")
    pet.link_code = f"{secrets.randbelow(1_000_000):06d}"
    pet.link_code_expires = _now() + timedelta(minutes=LINK_CODE_MINUTES)
    pet.link_code_tries = 0
    db.commit()
    return schemas.LinkCodeOut(code=pet.link_code, expires_in=LINK_CODE_MINUTES * 60)


@app.post("/api/pets/{slug}/recipient/reset")
def reset_recipient(slug: str, payload: schemas.MailboxAuth, db: Session = Depends(database.get_db)):
    """Quien regaló desvincula los dispositivos de su pareja (cambió de
    celular, o lo abrió primero otra persona). El próximo dispositivo que
    abra el regalo queda vinculado. La partida no se pierde."""
    pet = _pet_or_404(db, slug)
    if not _can_write(db, pet, payload):
        raise HTTPException(status_code=403, detail="sin-permiso")
    pet.recipient_token = None
    pet.recipient_linked_at = None
    pet.link_code = None
    db.commit()
    return {"ok": True}


def _pet_media(db, pet):
    """Todas las rutas /media/… de una mascota (para borrarlas)."""
    urls = [pet.drawing_normal, pet.drawing_feliz, pet.drawing_enojado,
            pet.drawing_normal_redesign, pet.drawing_feliz_redesign, pet.drawing_enojado_redesign]
    urls += [f.image for f in pet.food_preferences]
    urls += [p.url for p in pet.photos]
    urls += [s.audio_data for s in pet.songs]
    for o in pet.outfits:
        urls += [o.drawing_normal, o.drawing_feliz, o.drawing_enojado]
    urls += [d.image for d in pet.decor_items]
    urls += [w.image for w in pet.whack_targets]
    for l in db.query(models.Letter).filter(models.Letter.pet_id == pet.id):
        urls += [l.photo, l.audio]
    urls += [r.photo for r in db.query(models.Reply).filter(models.Reply.pet_id == pet.id)]
    for s in db.query(models.Snapshot).filter(models.Snapshot.pet_id == pet.id):
        urls += [s.image, s.thumb]
    # Sin repetir: el póster de recuerdo del rediseño usa el mismo archivo
    # que el dibujo original.
    return list(dict.fromkeys(u for u in urls if storage.is_media_url(u)))


@app.post("/api/pets/{slug}/delete")
def delete_pet(slug: str, payload: schemas.MailboxAuth, db: Session = Depends(database.get_db)):
    """Derecho de supresión (Ley 1581): quien regaló borra el regalo y
    TODO lo que tiene (fotos, audios, cartas, respuestas, álbum, partida).
    No se puede deshacer. La llave de acceso sigue gastada."""
    pet = _pet_or_404(db, slug)
    if not _can_write(db, pet, payload):
        raise HTTPException(status_code=403, detail="sin-permiso")
    files = _pet_media(db, pet)
    for model in (models.Letter, models.Reply, models.Snapshot, models.GameSave):
        db.query(model).filter(model.pet_id == pet.id).delete(synchronize_session=False)
    db.delete(pet)
    db.commit()
    for url in files:
        storage.discard(url)
    return {"ok": True, "archivos": len(files)}


# ── Archivos (fotos, dibujos, audios) ───────────────────────────────

@app.get("/media/{key}")
def get_media(key: str):
    data = storage.read(key)
    if data is None:
        raise HTTPException(status_code=404, detail="no-existe")
    return Response(content=data, media_type=storage.content_type(key), headers={
        # La clave nunca cambia de contenido. "private": que ningún
        # intermediario se quede con una copia (si se borra, se borra).
        "Cache-Control": "private, max-age=31536000, immutable",
        "X-Content-Type-Options": "nosniff",
        "Content-Security-Policy": "default-src 'none'; sandbox",
        "Access-Control-Allow-Origin": "*",
    })
