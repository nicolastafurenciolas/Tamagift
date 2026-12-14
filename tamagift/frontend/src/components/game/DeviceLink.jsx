import React, { useEffect, useState } from 'react';
import { C, FONT } from '../../theme';
import { play } from '../../sound';
import { newLinkCode, linkWithCode } from '../../api';

// ─────────────────────────────────────────────────────────────────
// "Este celular", dentro de la ventana de Estilo.
//
// Solo el celular vinculado de quien recibe (y el de quien regaló) puede
// guardar la partida, el álbum y las respuestas (ver claimDevice en
// api.js). Aquí se vincula otro celular con un código de 6 dígitos que
// da el que ya está vinculado, y vale 15 minutos.
// ─────────────────────────────────────────────────────────────────

const box = { marginTop: 16, paddingTop: 12, borderTop: `1px dashed ${C.line}`, textAlign: 'left' };
const title = { fontFamily: FONT.display, fontSize: 14, fontWeight: 800, color: C.ink, margin: '0 0 4px' };
const small = { fontSize: 12, color: C.inkSoft, margin: '0 0 8px', lineHeight: 1.4 };

export default function DeviceLink({ slug, device, onLinked }) {
  const [code, setCode] = useState(null);
  const [left, setLeft] = useState(0);
  const [input, setInput] = useState('');
  const [state, setState] = useState('');

  useEffect(() => {
    if (!code) return undefined;
    const id = setInterval(() => setLeft((s) => {
      if (s <= 1) { setCode(null); return 0; }
      return s - 1;
    }), 1000);
    return () => clearInterval(id);
  }, [code]);

  async function makeCode() {
    play('pop');
    setState('cargando');
    const r = await newLinkCode(slug);
    if (!r) { setState('error'); return; }
    setCode(r.code);
    setLeft(r.expires_in);
    setState('');
  }

  async function useCode() {
    if (input.replace(/\D/g, '').length !== 6) { setState('incorrecto'); return; }
    play('pop');
    setState('cargando');
    const r = await linkWithCode(slug, input);
    if (r === 'ok') { onLinked(); return; }
    setState(r);
  }

  const policy = (
    <p style={{ ...small, margin: '10px 0 0' }}>
      <a href="/privacidad" target="_blank" rel="noopener noreferrer" style={{ color: C.inkSoft }}>Política de datos</a>
    </p>
  );

  if (device === 'owner') {
    return (
      <div style={box}>
        <p style={title}>Estás probando tu propio regalo</p>
        <p style={small}>Lo que hagas aquí se guarda en la partida de tu pareja.</p>
        {policy}
      </div>
    );
  }

  if (device === 'guest') {
    return (
      <div style={box}>
        <p style={title}>Este celular solo puede mirar</p>
        <p style={small}>
          Lo que juegues aquí no se guarda. En el celular donde juegas, abre Estilo y toca «Vincular otro celular»; escribe aquí el código.
        </p>
        <div style={{ display: 'flex', gap: 8 }}>
          <input
            value={input} onChange={(e) => { setInput(e.target.value.replace(/\D/g, '').slice(0, 6)); setState(''); }}
            inputMode="numeric" autoComplete="one-time-code" placeholder="000000" aria-label="Código de 6 dígitos"
            style={{ flex: 1, minWidth: 0, borderRadius: 12, border: `1.5px solid ${C.line}`, background: C.surface, color: C.ink, padding: '9px 11px', fontSize: 18, letterSpacing: 4, textAlign: 'center' }}
          />
          <button onClick={useCode} disabled={state === 'cargando'} className="pg-btn pg-btn-rose pg-focus" style={{ padding: '9px 16px', fontSize: 14 }}>Vincular</button>
        </div>
        {state === 'incorrecto' && <p style={{ ...small, color: C.rose, margin: '6px 0 0' }}>Ese código no es. Revisa los 6 números.</p>}
        {state === 'vencido' && <p style={{ ...small, color: C.rose, margin: '6px 0 0' }}>El código venció. Pide uno nuevo en el otro celular.</p>}
        {state === 'sin-conexion' && <p style={{ ...small, color: C.rose, margin: '6px 0 0' }}>No hay conexión. Inténtalo de nuevo.</p>}
        <p style={{ ...small, margin: '8px 0 0' }}>¿Perdiste el otro celular? Pídele a quien te regaló que toque «Desvincular celulares» en su rincón.</p>
        {policy}
      </div>
    );
  }

  if (device !== 'player') return policy;

  return (
    <div style={box}>
      <p style={title}>Jugar en otro celular</p>
      {code ? (
        <>
          <p style={small}>En el otro celular abre tu regalo, ve a Estilo y escribe este código:</p>
          <p style={{ fontFamily: FONT.display, fontSize: 30, fontWeight: 800, letterSpacing: 6, color: C.ink, margin: '0 0 4px', textAlign: 'center' }}>{code}</p>
          <p style={{ ...small, textAlign: 'center' }}>Vence en {Math.floor(left / 60)}:{String(left % 60).padStart(2, '0')}</p>
        </>
      ) : (
        <>
          <p style={small}>Tu partida se guarda en este celular. Para seguirla en otro, vincúlalo con un código.</p>
          <button onClick={makeCode} disabled={state === 'cargando'} className="pg-btn pg-btn-ghost pg-focus" style={{ padding: '9px 14px', fontSize: 13 }}>Vincular otro celular</button>
          {state === 'error' && <p style={{ ...small, color: C.rose, margin: '6px 0 0' }}>No se pudo. Revisa la conexión.</p>}
        </>
      )}
      {policy}
    </div>
  );
}
