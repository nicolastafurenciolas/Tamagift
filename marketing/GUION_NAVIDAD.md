# Tamamochi · Anuncio de Navidad "Un videojuego que no se acaba"

Videos (vertical 1080×1920, 30 fps, 33 s, con sonido):
- `marketing/work/build/Tamamochi_Navidad.mp4`: voz, música y efectos. **Es el que se sube.**
- `marketing/work/build/Tamamochi_Navidad_sin_musica.mp4`: solo voz y efectos, para ponerle en la app un sonido en tendencia.
- `marketing/work/build/portada_navidad.png`: portada.

Para rehacerlo, desde `marketing/work/scripts`:
1. `python voz.py navidad`: la locución, con los tiempos de cada palabra.
2. `python comp.py navidad`: la imagen. El montaje sigue a la voz; los cortes están en `edl.py` y las tomas en `takes_n.py`.
3. `python audio.py navidad`: música, efectos, mezcla y unión con el video.

## 1. El video de referencia (Mimo Gift, Instagram, 2/12/2026)

**Números (al 13/12):** ~20 mil likes y 227 comentarios en 11 días. El video dura 32 s.

### Cómo lo vendieron

1. **Gancho en forma de pregunta, con la promesa entera:** "¿Sabías que puedes crear un videojuego para tu pareja en 5 minutos?" En el primer segundo ya se ve un juego con los nombres de la pareja ("La aventura Sofi & Diego").
2. **Grabación de pantalla, rápida y de corrido:** recorren los 6 pasos del formulario (nombres, cómo se ven, 3 recuerdos con foto, preguntas que solo ustedes saben, carta y pregunta sorpresa). El mensaje es que es fácil y no necesitas saber nada.
3. **Voz en off y subtítulos palabra por palabra**, con las palabras clave en amarillo, al ritmo de la voz.
4. **Un momento para compartir:** "el NO se escapa", la pregunta "¿Pasas la Navidad conmigo?" con un botón "No" que huye. Es un chiste que ya conoce todo el mundo.
5. **Cero riesgo:** "lo pruebas gratis antes de pagar", "se lo mandas por WhatsApp", "funciona en cualquier celular".
6. **Hecho para la fecha:** todo gira en torno a Navidad, a tres semanas del 24.
7. **No muestran el precio**, y los comentarios se llenan de "¿Precio?", "Info", "Yo quiero". Esos comentarios empujan el video en el algoritmo.

### Su punto débil (lo dice un comentario)

"Lo único malo es que no te llega la respuesta final, así que no sabes lo que responde."

Además, su juego se acaba: se juega una vez, en 2 minutos, y termina.

## 2. Qué cambiamos y por qué nos debería ir mejor

| Ellos | Nosotros |
|---|---|
| Un juego que se acaba en 2 minutos | **Un videojuego que no se acaba**: una mascota que vive en su celular |
| Quien regala no sabe qué respondió ella | **Tú ves lo que te responde**, en tu rincón ("Ana te escribió…") |
| El regalo termina al abrirlo | **Le sigues mandando cosas**: tu mochi la visita en persona con tus cartas |
| Personaje genérico de pixel | Su mascota, su estilo, sus gustos, sus fotos y hasta lo que no le gusta |

**Lo que copiamos porque funciona:**
- el gancho en pregunta ("¿Sabías que…?");
- la voz en off con subtítulos palabra por palabra y palabras resaltadas;
- la duración (~30 s);
- mostrar el armado rápido ("10 min");
- el tema de Navidad.

**Lo que mejoramos:**
- **Abrimos con lo más emocional**, el abrazo de los dos mochis en el cuarto navideño, en vez de una pantalla de título.
- **El momento para compartir es tierno, no un chiste.** Tu mochi toca la puerta con tu carta, ella responde y tú lo ves. Eso es lo que nadie más tiene.
- **El gancho ya dice la diferencia:** "que no se acaba".
- **Un chiste corto para que se ría:** si ella odia el brócoli, su mascota también.
- **Sonido hecho a la medida:** cada acción suena (timbre, carta, teclas, "boing"), y la música entra completa justo cuando ella abre el regalo.

## 3. Guion (33 s, el montaje sigue a la voz)

Cada corte cae en la palabra que lo nombra. Los subtítulos aparecen palabra por palabra cuando se dicen, en frases cortas, con las palabras clave en amarillo.

| Imagen | Voz (y subtítulo) |
|---|---|
| Cuarto navideño: el mochi de Juan abraza a Bombón y suben corazones | ¿Sabías que puedes regalarle **un videojuego**… que **no se acaba?** |
| La caja de regalo se abre (destello) y aparece su cuarto de Navidad de noche | Ella abre **su regalo**… y adentro hay **un mundo hecho solo para ella** |
| Armado: diseñador → estilos → gustos (Studio Ghibli) → fotos. Etiqueta **TÚ LO ARMAS · 10 MIN** | Lo armas en **diez minutos:** diseñas **su mascota**, eliges **su estilo**, le cuentas **lo que le gusta**, y subes **sus fotos** |
| Le da brócoli y Bombón pone cara de asco: "¡Puaj! Igualita a ti". Etiqueta **ELLA LO VIVE** | Y si ella odia **el brócoli**… **su mascota también** |
| Timbre: el mochi de Juan llega con la carta de Navidad; ella escribe "¡Te amo! Nos vemos el 24" | Pero no se acaba ahí: tu mochi la visita **en persona**, le lleva **tus cartas**… y ella **te responde** |
| El rincón de Juan con acercamiento a "Ana te escribió…". Etiqueta **TU CELULAR** | Y tú… **ves lo que te responde** |
| Logo, los dos mochis, precio ~~$50.000~~ $25.000, "Regálaselo esta Navidad 🎄" y "Link en el perfil 👆" | Tamamochi. Esta semana, a mitad de precio. Regálaselo esta Navidad. |

## 4. Sonido

- **Voz:** voz neuronal gratuita de Microsoft Edge (`es-CO-SalomeNeural`, colombiana, un poco más rápida que lo normal), limpiada con ecualizador y compresor. Cada frase se revisó con un reconocedor de voz: "Y tú ves" se entendía como "¿Esto es?", y por eso quedó "Y tú… ves". Para cambiar la voz, `python voz.py muestras` genera cinco voces para comparar (en `marketing/work/audio/muestras`) y `python voz.py navidad es-MX-DaliaNeural` usa otra.
- **Música:** original, hecha por código, sin derechos de terceros: caja musical, cascabeles, pad, bajo y bombo suave a 105 bpm, en Do mayor. Antes del regalo suena solo la caja musical; la base completa entra justo cuando ella abre la caja. Baja sola cuando habla la voz y se corta un instante en "su mascota también" para que el chiste pegue.
- **Efectos:** barrido en cada cambio de escena, toques en la pantalla, magia al abrir el regalo, timbre "din-don" cuando llega el mochi, papel de la carta, teclas mientras ella escribe, "boing" de asco con el brócoli, notificación cuando él ve la respuesta, destellos con el logo y caja registradora con el precio.
- **Volumen:** −14 LUFS, el que piden TikTok e Instagram, sin saturar.

## 5. Pensado para TikTok e Instagram

- **Zonas seguras:** todo lo que hay que leer está entre x 60–900 y y 190–1480 (en 1080×1920). Así no lo tapan las pestañas de arriba, la columna de botones de la derecha (like, comentar, compartir) ni el usuario, la descripción y la música de abajo. Por eso el celular y los textos están corridos un poco a la izquierda. La parte de abajo del celular (los botones del juego) puede quedar tapada sin que se pierda nada.
- **Subtítulos quemados**, con contorno oscuro grueso para que se lean sobre cualquier fondo. **Desactiva los subtítulos automáticos** de la app para que no salgan dos veces.
- **Primer segundo:** abre con movimiento (el abrazo con corazones) y la pregunta ya escribiéndose. Nada de pantalla de título.

### Al subirlo

- **TikTok:** sube `Tamamochi_Navidad.mp4`. Si quieres un sonido en tendencia, sube mejor `Tamamochi_Navidad_sin_musica.mp4`, agrega el sonido y bájalo a ~10–15 % para que la voz mande. Portada: `portada_navidad.png`.
- **Instagram Reels:** igual. La portada lleva el texto en el centro, así que se ve bien también en el recorte de la cuadrícula del perfil.
- **Hora:** de 7 a 10 p. m. En los primeros 30–60 minutos, responde todos los comentarios, porque eso lo empuja.

### Texto de la publicación (TikTok)

> El regalo de Navidad para tu pareja que NO se acaba 🎄🎮 Le armas su mascota, su mundo y sus gustos en 10 min… y después le sigues mandando cartas que su mochi le lleva en persona 💌
> Comenta MOCHI y te paso el link 👇
> #regaloparaminovia #regalodenavidad #regalosoriginales #parejas #navidad2026 #regaloparaminovio #videojuego #kawaii

### Texto de la publicación (Instagram)

> ¿Ya tienes el regalo de Navidad? 🎄
> Tamamochi es un videojuego que armas para tu pareja en 10 minutos: su mascota, su estilo, sus gustos y sus fotos.
> Y no se acaba cuando lo abre: tu mochi la visita con tus cartas y tú ves lo que te responde 💌
> 🎁 Esta semana a mitad de precio: $25.000 COP.
> Comenta MOCHI y te mando el link por DM 👇
> #regaloparaminovia #regalosoriginales #regalodenavidad #parejasenamoradas #navidad #colombia #kawaii #regalospersonalizados

## 6. Ideas para probar

- **"Comenta MOCHI":** es lo que llenó de comentarios el video de ellos. Solo sirve si alguien responde los mensajes, o con una respuesta automática.
- **Precio en pantalla:** lo dejé porque el 50 % de lanzamiento convence. La alternativa es esconderlo, como ellos, para que pregunten en los comentarios. Vale la pena probar una versión de cada uno.
- **Prueba gratis:** "pruébalo antes de pagar" les funcionó mucho. Si Tamamochi tiene vista previa gratis, conviene decirlo.
- **Fecha:** quedan 11 días para el 24. Mientras antes salga, mejor.
