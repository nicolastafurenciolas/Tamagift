import React, { useState } from 'react';
import { C, FONT } from '../../theme';
import { play } from '../../sound';
import { resetRecipient, deletePetForever } from '../../api';

// ─────────────────────────────────────────────────────────────────
// Rincón › "Privacidad y datos".
//
// - Desvincular los celulares de quien recibe: si cambió de celular, o
//   si el regalo lo abrió primero otra persona (el link se filtró). El
//   próximo celular que lo abra queda vinculado; la partida no se pierde.
// - Borrar el regalo y TODOS sus datos (derecho de supresión, Ley 1581).
//   Pide escribir el nombre de la mascota para confirmar.
// ─────────────────────────────────────────────────────────────────

const p = { fontSize: 12.5, color: C.inkSoft, margin: '0 0 8px', lineHeight: 1.45 };
const h = { fontFamily: FONT.display, fontSize: 13.5, fontWeight: 800, color: C.ink, margin: '0 0 4px' };

export default function PrivacyControls({ slug, auth, linked, names }) {
  const [resetState, setResetState] = useState('');
  const [confirm, setConfirm] = useState('');
  const [delState, setDelState] = useState('');
  const petName = names.pet || '';
  const canDelete = petName && confirm.trim().toLowerCase() === petName.trim().toLowerCase();

  async function reset() {
    play('pop');
    setResetState('cargando');
    const r = await resetRecipient(slug, auth);
    setResetState(r === true ? 'ok' : r === 'sin-permiso' ? 'sin-permiso' : 'error');
  }

  async function del() {
    if (!canDelete) return;
    setDelState('cargando');
    const r = await deletePetForever(slug, auth);
    if (r === true) { setDelState('ok'); return; }
    setDelState(r === 'sin-permiso' ? 'sin-permiso' : 'error');
  }

  if (delState === 'ok') {
    return <p style={{ ...p, color: C.ink }}>Listo: el regalo y todos sus datos se borraron. El link ya no abre nada.</p>;
  }

  return (
    <div style={{ display: 'flex', flexDirection: 'column', gap: 14 }}>
      <div>
        <p style={h}>Celulares de {names.to}</p>
        <p style={p}>
          {linked
            ?`Solo el celular donde ${names.to} abrió el regalo puede guardar su partida y su álbum. Si cambió de celular, o si alguien más lo abrió primero, desvincúlalo: el próximo que lo abra quedará vinculado. No se pierde nada.`
            : `Todavía ningún celular abrió el regalo.`}
        </p>
        {resetState === 'ok' ? (
          <p style={{ ...p, color: C.ink }}>Desvinculado. Pídele a {names.to} que abra el regalo ahora.</p>
        ) : (
          <button onClick={reset} disabled={resetState === 'cargando' || !linked} className="pg-btn pg-btn-ghost pg-focus" style={{ padding: '8px 14px', fontSize: 13, opacity: linked ? 1 : 0.55 }}>
            Desvincular celulares
          </button>
        )}
        {resetState === 'error' && <p style={{ ...p, color: C.rose, margin: '6px 0 0' }}>No se pudo. Revisa la conexión.</p>}
      </div>

      <div style={{ borderTop: `1px dashed ${C.line}`, paddingTop: 12 }}>
        <p style={h}>Borrar el regalo y sus datos</p>
        <p style={p}>
          Borra para siempre a {petName}, las fotos, audios, cartas, respuestas, el álbum y la partida de {names.to}. No se puede deshacer y la llave de acceso no se recupera.
          Escribe <b>{petName}</b> para confirmar.
        </p>
        <div style={{ display: 'flex', gap: 8 }}>
          <input
            value={confirm} onChange={(e) => setConfirm(e.target.value)} aria-label="Nombre de la mascota para confirmar"
            style={{ flex: 1, minWidth: 0, borderRadius: 12, border: `1.5px solid ${C.line}`, background: C.surface, color: C.ink, padding: '8px 10px', fontSize: 14 }}
          />
          <button onClick={del} disabled={!canDelete || delState === 'cargando'} className="pg-btn pg-btn-rose pg-focus" style={{ padding: '8px 14px', fontSize: 13, opacity: canDelete ? 1 : 0.5 }}>
            {delState === 'cargando' ? 'Borrando…' : 'Borrar'}
          </button>
        </div>
        {delState === 'error' && <p style={{ ...p, color: C.rose, margin: '6px 0 0' }}>No se pudo borrar. Revisa la conexión e inténtalo de nuevo.</p>}
        {delState === 'sin-permiso' && <p style={{ ...p, color: C.rose, margin: '6px 0 0' }}>Tu llave no sirve para este regalo.</p>}
        <p style={{ ...p, margin: '10px 0 0' }}>
          <a href="/privacidad" target="_blank" rel="noopener noreferrer" style={{ color: C.inkSoft }}>Política de datos</a>
        </p>
      </div>
    </div>
  );
}
