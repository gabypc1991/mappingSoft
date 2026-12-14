# Piano MIDI

El botón **Piano** abre los ajustes MIDI del proyecto. Importá un archivo `.mid`
o `.midi`, seleccioná sus pistas y asigná las superficies de teclado y
anticipación a dos caras del mapping. La configuración se guarda en `piano.json`
y el MIDI se copia a `assets/midi`, sin generar ni reproducir videos.

La pestaña MIDI mantiene una **biblioteca de archivos MIDI por proyecto**:
podés agregar, seleccionar y eliminar archivos guardados en `assets/midi`.

También podés trabajar con **partituras del proyecto** desde el botón
**Partituras…** (escritorio y web): crear, editar, usar o eliminar. Al usar una
partitura, pasa a ser la fuente activa de reproducción en lugar del archivo MIDI.

- **Edición:** se muestran las teclas, sus nombres y las guías configuradas.
- **Ejecución:** el teclado proyecta únicamente los colores de las notas activas
  y próximas sobre fondo negro, con colores propios para cada mano (izquierda y
  derecha tienen su color de nota próxima y de nota activa, también usados en la
  anticipación). La nota próxima del teclado se enciende cuando su bloque entra
  en la zona configurada de la ventana de anticipación (1/8 a 7/8); las teclas inactivas, bordes y textos se ocultan,
  incluso en pausa. La anticipación también oculta sus textos y línea de guía.
- **Comandos:** Play, Pausa, Detener, Reiniciar, velocidad de 0.25x a 2x y posición
  temporal están disponibles en el diálogo de ajustes, en una ventana no modal
  durante la ejecución y en el editor web. El botón Piano permite reabrir la
  ventana de comandos. Desplazar la posición actualiza la imagen durante Play o
  Pausa sin cambiar ese estado; llegar al final pausa la sesión. Detener vuelve
  al inicio sin salir del modo de ejecución.
- **Editor de partituras:** hoja blanca con 6 sistemas por página (gran pentagrama
  de mano derecha/izquierda), tempo, compás y figuras/silencios (redonda, blanca,
  negra, corchea, semicorchea, fusa y semifusa). Los eventos se anclan al pulso
  más cercano.
- **Sonido opcional:** la casilla Sonido utiliza la salida MIDI predeterminada
  de Windows mediante WinMM, sin dependencias adicionales. Se reproducen notas,
  velocidades y canales de las pistas seleccionadas con piano General MIDI
  (el canal de percusión conserva su función); no se interpretan programas de
  instrumentos ni mensajes de pedal del archivo. La preferencia se guarda en el
  proyecto. Pausar, deshabilitar sonido, detener o cerrar libera las notas.
  Si no hay un dispositivo MIDI disponible, se muestra el error; no se simula
  una reproducción correcta. El sonido nativo no está disponible en otros
  sistemas operativos.

La escucha real, la latencia del sintetizador, la proyección en otro monitor y
el acceso desde dispositivos LAN requieren validación en el equipo de destino.
