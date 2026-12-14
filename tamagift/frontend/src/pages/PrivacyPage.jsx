import React from 'react';
import { C, FONT } from '../theme';
import { RESPONSABLE, VERSION, isPlaceholder } from '../legal';

// Política de tratamiento de datos personales (Ley 1581 de 2012).
// Borrador: ver legal.js.

function Dato({ v }) {
  if (!isPlaceholder(v)) return <strong>{v}</strong>;
  return <strong style={{ color: '#B3261E', background: '#FDECEA', padding: '0 4px', borderRadius: 4 }}>{v}</strong>;
}

const h2 = { fontFamily: FONT.display, fontSize: 18, fontWeight: 800, color: C.ink, margin: '22px 0 6px' };
const p = { fontSize: 14.5, lineHeight: 1.55, color: C.ink, margin: '0 0 10px' };
const li = { fontSize: 14.5, lineHeight: 1.55, color: C.ink, marginBottom: 4 };

export default function PrivacyPage() {
  const R = RESPONSABLE;
  return (
    <div style={{ minHeight: '100vh', background: C.paper, padding: '28px 18px 60px' }}>
      <article style={{ maxWidth: 680, margin: '0 auto', background: C.surface, borderRadius: 18, padding: '24px 20px', boxShadow: '0 2px 0 rgba(58,42,62,0.08)' }}>
        <h1 style={{ fontFamily: FONT.display, fontSize: 26, fontWeight: 800, color: C.ink, margin: '0 0 4px' }}>
          Política de tratamiento de datos personales
        </h1>
        <p style={{ ...p, color: C.inkSoft, fontSize: 13 }}>Tamamochi · versión {VERSION} · vigente desde esa fecha.</p>

        <h2 style={h2}>1. Quién es responsable de tus datos</h2>
        <p style={p}>
          <Dato v={R.nombre} />, identificado con <Dato v={R.documento} />, con domicilio en <Dato v={R.ciudad} />.
          Correo: <Dato v={R.correo} />. Teléfono: <Dato v={R.telefono} />.
          Este mismo canal atiende consultas, reclamos y solicitudes sobre tus datos.
        </p>

        <h2 style={h2}>2. Qué datos se guardan</h2>
        <ul>
          <li style={li}><b>De quien regala:</b> los nombres que escribe (el suyo y el de su pareja), el diseño de la mascota, frases, gustos y fechas de su pareja, fotos, canciones o audios que sube, cartas y notas de voz que manda después.</li>
          <li style={li}><b>De quien recibe:</b> su partida (monedas, cuarto, progreso), las fotos que toma en el álbum del juego, sus respuestas, preguntas y canjes, y la fecha en que abrió el regalo por última vez (solo el día).</li>
          <li style={li}><b>Técnicos:</b> una llave aleatoria guardada en el navegador para saber qué dispositivo puede guardar la partida. No usamos cookies de publicidad ni rastreadores propios. Si el regalo usa canciones de YouTube o Spotify, esos servicios cargan su reproductor y pueden poner sus propias cookies, según sus políticas.</li>
        </ul>
        <p style={p}>
          Las fotos de personas y las notas de voz pueden contener <b>datos sensibles</b> (imagen y voz). Subirlas es opcional: el juego funciona sin ellas.
          No es obligatorio responder preguntas sobre datos sensibles.
        </p>

        <h2 style={h2}>3. Para qué se usan</h2>
        <ul>
          <li style={li}>Armar el regalo y mostrárselo solo a quien tenga el link.</li>
          <li style={li}>Que quien regala siga mandando cartas y vea lo que su pareja le responde.</li>
          <li style={li}>Guardar la partida para no perderla al cambiar de celular.</li>
          <li style={li}>Atender soporte (por ejemplo, una llave de acceso que no funciona).</li>
        </ul>
        <p style={p}>No vendemos ni compartimos tus datos con terceros para publicidad, ni los usamos para entrenar inteligencia artificial.</p>

        <h2 style={h2}>4. Autorización</h2>
        <p style={p}>
          <b>Quien regala</b> autoriza el tratamiento al marcar la casilla del último paso antes de crear el regalo, y declara que tiene permiso de las personas que aparecen en las fotos y audios que sube (incluida su pareja).
          <b> Quien recibe</b> lo autoriza al tocar «Toca para abrir tu regalo», donde se le informa de esta política. Cada regalo guarda la fecha y la versión de la política aceptada.
          El servicio no está dirigido a menores de 18 años.
        </p>

        <h2 style={h2}>5. Tus derechos</h2>
        <p style={p}>Como titular puedes, en cualquier momento y sin costo:</p>
        <ul>
          <li style={li}>Conocer, actualizar y rectificar tus datos.</li>
          <li style={li}>Pedir prueba de la autorización que diste.</li>
          <li style={li}>Saber qué uso se les ha dado.</li>
          <li style={li}>Revocar la autorización y pedir que se borren (supresión).</li>
          <li style={li}>Presentar quejas ante la Superintendencia de Industria y Comercio (SIC), después de haber hecho tu reclamo con nosotros.</li>
        </ul>

        <h2 style={h2}>6. Cómo ejercerlos</h2>
        <ul>
          <li style={li}><b>Quien regala</b> puede borrar el regalo completo (fotos, audios, cartas, respuestas, álbum y partida) desde su rincón, en «Borrar el regalo y sus datos». Es inmediato y no se puede deshacer.</li>
          <li style={li}><b>Quien recibe</b> puede borrar las fotos de su álbum desde el juego, y pedir que se borre el resto escribiendo a <Dato v={R.correo} />.</li>
          <li style={li}><b>Consultas:</b> se responden en máximo 10 días hábiles (prorrogables 5 más, avisándote).</li>
          <li style={li}><b>Reclamos</b> (corrección, supresión, revocatoria): se responden en máximo 15 días hábiles (prorrogables 8 más, avisándote). Incluye tu nombre, el link del regalo o su nombre, lo que pides y cómo contactarte.</li>
        </ul>

        <h2 style={h2}>7. Dónde se guardan y por cuánto tiempo</h2>
        <p style={p}>
          Los datos se guardan en servidores de proveedores de nube (alojamiento de la página, del servidor y de la base de datos y archivos), que pueden estar fuera de Colombia, por ejemplo en Estados Unidos.
          Estos proveedores actúan como encargados y solo guardan la información para prestar el servicio.
          Los datos se conservan mientras el regalo exista. Si quien regala lo borra, se eliminan de inmediato de la base de datos y de los archivos; las copias de seguridad del proveedor se sobrescriben en sus ciclos normales.
        </p>

        <h2 style={h2}>8. Seguridad</h2>
        <p style={p}>
          El link de cada regalo es aleatorio y difícil de adivinar. Solo el celular vinculado de quien recibe puede guardar su partida o borrar sus fotos, y solo quien regala (con su llave) puede escribir cartas o borrar el regalo.
          Las llaves de acceso no se guardan tal cual, sino como un resumen (hash) del que no se pueden recuperar. Aun así, <b>quien tenga el link puede ver el regalo</b>: compártelo solo con tu pareja.
        </p>

        <h2 style={h2}>9. Cambios</h2>
        <p style={p}>Si esta política cambia de forma importante, lo avisaremos en la aplicación antes de aplicar el cambio.</p>
      </article>
    </div>
  );
}
