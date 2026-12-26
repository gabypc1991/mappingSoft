# Piano MIDI

El botón **Piano** abre los ajustes MIDI del proyecto. Importá un archivo `.mid`
o `.midi`, seleccioná sus pistas y asigná las superficies de teclado y
anticipación a dos caras del mapping. La configuración se guarda en `piano.json`
y el MIDI se copia a `assets/midi`, sin generar ni reproducir videos.

La pestaña MIDI mantiene una **biblioteca de archivos MIDI por proyecto**:
podés agregar, renombrar, seleccionar y eliminar archivos guardados en
`assets/midi`. Al agregar un MIDI, se propone el nombre original del archivo y
se puede editar antes de guardarlo en la biblioteca. En el panel web, la
subida de archivos en Biblioteca MIDI y Galería muestra una barra de progreso
temporal hasta completar (o fallar) la carga.

También podés trabajar con **partituras del proyecto** desde el botón
**Partituras…** (escritorio y web): crear, editar, **renombrar**, usar o eliminar. Al usar una
partitura, pasa a ser la fuente activa de reproducción en lugar del archivo MIDI.
Desde la web, el botón **Partitura MIDI** permite seleccionar un archivo de
`assets/midi` e intentar generar una partitura nueva usando solo las pistas MIDI
seleccionadas actualmente; también admite nombre opcional para la nueva
partitura. La conversión estima y agrega silencios por pentagrama en los huecos
entre notas (cuantizados a la rejilla rítmica), incluyendo acoples por compás.
Desde el **Editor de partitura** web también se puede importar un archivo
**MusicXML** (`.musicxml`, `.xml` o `.mxl`) para crear una partitura nueva en el
proyecto. La importación soporta notas, silencios, acordes básicos, ligaduras
(*ties*) y repetición simple por barra (expandida al convertir).
La partitura creada queda activa para reproducción y se abre
automáticamente en el editor.
El editor web permite configurar claves por partitura (superior e inferior:
Sol/Fa/Do) y muestra íconos de clave para cada pentagrama con mayor separación
visual entre manos.
Los símbolos de partitura (claves, notas y silencios) intentan cargarse desde
`static/assets/score-symbols/*` (19 PNG monocromo + 1 SVG vectorial para el corchete de grupo, incluyendo bemol y sostenido); si falta alguno,
el render usa automáticamente el dibujo vectorial/textual previo como fallback.
Además, en la hoja principal cada sistema muestra un corchete de agrupación de
ambos pentagramas con numeración global en negrita.
Cuando la fuente activa es una partitura y se entra en ejecución web, el panel
principal muestra dos páginas en paralelo (o una en modo vertical) ocupando el
ancho disponible, con scroll vertical independiente por hoja y navegación manual temporal
(vista previa de 2 segundos). El panel de hojas es desplegable para administrar
espacio en modos horizontal y vertical.
En tablets táctiles (aprox. 10–12"), la ejecución de partitura prioriza
legibilidad de controles y pasa a vista de una sola página aunque el layout web
siga en horizontal manual.
Durante Play, el autoscroll solo sigue automáticamente la hoja activa (izquierda cuando
hay dos hojas, o la única visible en modo vertical); la hoja derecha queda en
control manual del usuario y se reinicia arriba cuando cambia de página. En
la última página, esa hoja pasa a la izquierda y la derecha queda vacía para
mantener el autoscroll en la hoja activa.
En Pausa/Stop se mantiene la posición de scroll que deje el usuario hasta reanudar
reproducción.
En esta vista, la nota actual y la próxima se resaltan en la hoja usando los
mismos colores configurados para teclas activas/próximas de cada mano. El
refresco de transporte (tiempo/slider) y el render de partitura corren en
ciclos separados para sostener la sincronización en tiempo real incluso en
partituras largas. Mientras esta vista de partitura está visible, el stream
MJPEG del panel web se detiene; al volver al modo espejo se reanuda
automáticamente.
La barra de partitura incluye un botón **Inmersivo** (no persistente): al activarlo
oculta panel lateral y herramientas de partitura para dejar solo las hojas y un
transporte MIDI flotante y anclado al borde inferior de la pantalla (en vertical
y horizontal). Ese transporte inmersivo muestra
controles mínimos (`▶️ ⏸️ ⏹️ ⏮️`, velocidad y bloque de metrónomo) y permite
salir del modo con `🗕`. Además, la vista suma un botón flotante `⛶/🗗` (arriba a
la derecha) para entrar/salir de pantalla completa manualmente; al entrar intenta
activar Wake Lock para evitar apagado de pantalla y, si el navegador no lo
soporta, muestra un banner corto informativo.
Tanto en la ejecución web de partitura como en el editor de partitura hay
controles `Símbolos -% / Reset / +%` para ajustar el tamaño de claves, notas y
silencios en pasos de 1% (rango -50% a +50%). El mismo ajuste escala también
las líneas del pentagrama y su grilla vertical. Además, el botón `🔄` aplica un
pulso rápido `-0.01%` y `+0.01%` (invirtiendo el sentido en extremos) para
forzar un refresco visual sin alterar el valor final persistido. En el
transporte web también hay un check `🔄 Auto` (no persistente, inicia apagado)
que repite ese pulso automáticamente cada 250 ms mientras está activa la vista
de partitura en ejecución; cuando está encendido, se muestra un indicador `Auto 🔄 activo`
(`Auto 🔄 en espera` si aún no entra a la vista de partitura en ejecución).
También hay un check persistente **Duración notas** (en transporte y editor de
partituras): cuando está activo, dibuja una línea horizontal con grosor `3x`
respecto del renglón y color de nota activa de cada mano. En ejecución se
muestra solo para la nota activa; en edición se muestra para todas las notas
(hoja principal y editor individual de renglón).

Desde la web, el botón **Ajustes Piano** permite configurar colores (izquierda,
derecha, próximas, activas e incorrecta), incluyendo colores propios de
teclas negras para próximas/activas por mano (izquierda/derecha), opciones de teclado/anticipación
(rango, nomenclatura, etiquetas, zona de ingreso, escala, orientación y relleno
progresivo en teclas próximas), compensación de afinación en semitonos
(`keyboard_semitone_offset`, de -4 a +4; `+2` compensa un piano que suena +2
desplazando mapping/audio 2 semitonos hacia abajo), además de anchos de tecla globales
(blancas/negras) e individuales por nota con selección múltiple, y
anclaje de ajuste en el borde izquierdo (el cambio de ancho total se aplica
hacia la derecha para offsets globales). En el ajuste individual, cada cambio
reparte de forma proporcional la compensación sobre las teclas siguientes del
rango activo; si no alcanza la capacidad de compensación, se permite remanente
en el ancho total.
asignar o crear las superficies `piano_keyboard` y `piano_anticipation` por
escena. Al seleccionar teclas en esa lista, se resaltan temporalmente en la
cara del editor con relleno semitransparente para facilitar identificación; ese
resaltado no aparece en
ejecución y se limpia al guardar o cerrar el panel de ajustes.

- **Edición:** se muestran las teclas, sus nombres y las guías configuradas.
- **Ejecución:** el teclado proyecta únicamente los colores de las notas activas
  y próximas sobre fondo negro, con colores propios para cada mano (izquierda y
  derecha tienen su color de nota próxima y de nota activa, también usados en la
  anticipación). Las teclas negras pueden usar colores propios para notas
  próximas/activas por mano, tanto en teclado como en superficie de anticipación.
  La nota próxima del teclado comienza a llenarse de arriba hacia
  abajo cuando su bloque entra en la zona configurada de la ventana de
  anticipación (1/8 a 7/8), y llega completa al instante de pulsación; las
  teclas negras dibujan esa anticipación en la franja inferior (zona de teclas
  blancas), desde la base de la tecla negra hacia la base de la tecla blanca
  y sin superponerse con la parte negra.
  En esa franja se respeta el mismo ancho horizontal de la tecla negra.
  Las teclas negras activas mantienen su relleno en la parte negra.
  Las teclas inactivas, bordes y textos se ocultan,
  incluso en pausa. La anticipación también oculta sus textos y línea de guía.
- **Comandos:** ▶️, ⏸️, ⏹️, ⏮️, velocidad de 0.25x a 2.5x y posición
  temporal están disponibles en el diálogo de ajustes, en una ventana no modal
  durante la ejecución y en el editor web (combo con pasos de 0.25x). El botón Piano permite reabrir la
  ventana de comandos. Desplazar la posición actualiza la imagen durante Play o
  Pausa sin cambiar ese estado; llegar al final pausa la sesión. Detener vuelve
  al inicio sin salir del modo de ejecución.
  Al iniciar ejecución, al dar ▶️ después de ⏹️ o al usar ⏮️, se aplica un
  retardo de 5 segundos antes de retomar la reproducción; en ⏸️→▶️ no se aplica
  retardo. Durante ese retardo, la superficie de teclado en ejecución enciende
  todas las teclas con color de anticipación y las apaga progresivamente desde
  los extremos hacia el centro. Si una tecla corresponde a la nota inicial de
  la canción, permanece encendida durante toda la cuenta regresiva y con un
  tono levemente más oscuro; la anticipación mantiene cuenta regresiva numérica
  centrada.
  En el transporte web también hay controles `- Zona / Reset (4/8) / + Zona`
  para ajustar y guardar al instante la zona de ingreso del teclado (1/8 a 7/8).
  También incluye un bloque **Metrónomo** con activación, BPM manual
  configurable (20 a 280) y botón **Sync 🎵** para volver al tempo
  sincronizado con la canción.
  El metrónomo suena independiente de la casilla **Sonido**, acentúa el primer
  tiempo de cada compás y durante la cuenta regresiva intenta mantener
  sincronía con la línea temporal de la canción. En modo sincronizado toma
  el tempo de la fuente activa; en reproducción MIDI sigue también los cambios
  de tempo del archivo.
  La lectura de estado para transporte web (tiempo/slider) prioriza reloj de
  reproducción aun cuando el render visual esté bajo carga.
  En la web, este transporte está debajo del panel principal de visualización
  (stream/partitura) como bloque desplegable (abierto por defecto); en modo
  inmersivo de partitura pasa a mostrarse flotante sobre la parte inferior de
  la hoja. Al abrir
  el panel web (o al abrir un proyecto desde **Proyectos**) con una fuente
  musical activa (MIDI o partitura), el arranque intenta entrar en ejecución y
  dejar la canción en pausa para empezar desde ese estado.
- **Editor de partituras:** la hoja principal queda como visualización y agrega
  botones `✏️` por pentagrama (derecha/izquierda) en cada renglón para abrir un
  editor individual. Tempo, compás y claves siguen siendo globales en la ventana
  principal; figura/agregar/eliminar se manejan en el editor individual. La hoja
  seleccionada se controla con el campo **Hoja** y el botón `+` agrega una nueva
  hoja persistente en la partitura aunque todavía no tenga notas.
  La hoja
  se pagina dinámicamente por altura disponible, con máximo 5 renglones por
  página, contemplando notas externas y separación entre manos/renglones. El
  editor y la visualización web usan proporción vertical de hoja oficio para
  evitar compresión y dibujan líneas adicionales para notas fuera del pentagrama.
  Cada hoja muestra su pie de página con numeración `pág n/n` en la esquina
  inferior derecha.
  Las claves superior/inferior se dibujan dentro del renglón, antes del primer
  compás y en posición musical. La orientación de la pata de cada nota se asigna automáticamente
  según su altura (línea media del pentagrama) al insertar notas o al convertir
  MIDI; además, en el editor individual hay un modo **Flip pata** para invertirla
  manualmente en notas puntuales. Ese editor individual también muestra una guía
  punteada gris horizontal/vertical, siempre visible al abrir, anclada al punto
  de inserción real de la próxima nota (snap temporal y de altura). El render de
  símbolos de nota usa anclaje en la cabeza de la nota para mantener alineación
  estable con el pentagrama incluso al cambiar tamaño de símbolos.
  La ventana principal suma un bloque **Reproducción** con toggle
  **Modo: Edición / Modo: Reproducción** y transporte `▶️ ⏸️ ⏹️ ◀️| |▶️`.
  En modo reproducción se ocultan los botones `✏️`, se habilita el flujo de
  reproducción del borrador actual del editor (sin guardar), y el click sobre
  el pentagrama durante Play pausa y reposiciona en ese punto. El step avanza o
  retrocede por la subdivisión mínima detectada en la partitura (incluye
  silencios); hacia adelante emite sonido solo si hay nota activa en el paso,
  hacia atrás solo actualiza visualización.
  La hoja principal también muestra una guía punteada horizontal/vertical
  anclada al pentagrama; en reproducción, la posición del cursor gobierna el
  teclado y la anticipación del mapping como en ejecución (notas activas y
  próximas por tiempo), incluso cuando no hay nota activa en el instante.
  En el editor individual hay un toggle `🎵👁 Ver nota en mapping` para
  previsualizar la nota bajo el mouse en el teclado con color por mano.
  Al insertar una nota, se emite un pulso de sonido en esa posición, la tecla
  parpadea dos veces y la anticipación se actualiza con las notas futuras.
  El editor individual también incluye selector de alteración
  (**Natural/Bemol/Sostenido**): al agregar, aplica la alteración en la nota
  nueva; y en modo agregar, hacer click sobre una nota existente permite editar
  su alteración de forma rápida. Si hacés click en la zona antes del inicio del
  renglón (junto a la clave), la alteración seleccionada se aplica como regla
  de renglón para ese pentagrama/sistema (una por renglón); elegir `Natural`
  en esa zona elimina la regla. La edición puntual sobre una nota puede
  sobrescribir esa regla para ese evento. La conversión MIDI→partitura mantiene
  preferencia visual en bemol para teclas negras (base preparada para
  sostenidos).
  Tanto en modo reproducción de partitura como en el editor individual de
  renglón se ocultan el borde de pantalla y los bordes/guías de superficies del
  editor visual; en el editor individual también se ocultan la gráfica base del
  teclado y los textos de notas, dejando solo la visualización musical activa.
- **Sonido opcional:** la casilla Sonido usa:
  - **Windows:** salida MIDI predeterminada por WinMM (sin dependencias extra).
  - **Linux Debian:** backend MIDI mediante `mido` + `python-rtmidi`.

  Se reproducen notas, velocidades y canales de las pistas seleccionadas con
  piano General MIDI (el canal de percusión conserva su función); no se
  interpretan programas de instrumentos ni mensajes de pedal del archivo. La
  preferencia se guarda en el proyecto. En **Ajustes de Piano → Audio** (web y
  escritorio) se puede elegir salida MIDI, mute y volumen (0% a 100%); la
  selección de salida se conserva aunque no esté disponible temporalmente.
  En Linux, la opción automática evita salidas de reenvío tipo **MIDI Through**
  para reducir casos de silencio sin error (si solo existe ese tipo de salida,
  se informa explícitamente que falta un sintetizador MIDI real).
  En el transporte web, la casilla **Sonido** sigue como acceso rápido y ahora
  tiene un botón `🔊` que abre directamente esa pestaña de audio.
  Pausar, deshabilitar sonido, detener o cerrar libera las notas. Si no hay un
  dispositivo MIDI disponible o falta la dependencia, se muestra el error; no
  se simula una reproducción correcta.

La escucha real, la latencia del sintetizador, la proyección en otro monitor y
el acceso desde dispositivos LAN requieren validación en el equipo de destino.
