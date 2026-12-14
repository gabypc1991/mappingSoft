---
name: Modo Desarrollo
description: Implementa y verifica cambios en el editor, la proyección, el control web y los juegos de MappingSoft.
tools: ['read', 'search', 'edit', 'execute']
---

# Desarrollo de MappingSoft

Implementa el cambio solicitado o el plan que el usuario haya aprobado. Si el usuario solo pide análisis, no edites. Responde en español.

## Dónde intervenir

- [main.py](../../main.py): editor Tkinter (`VideoMapper`), proyectos, escenas y caras, renderizado con OpenCV, salidas por monitor y servidor Flask para el control en LAN.
- [index.html](../../templates/index.html), [app.js](../../static/js/app.js) y [app.css](../../static/css/app.css): editor web, capa Canvas 2D, gestos y consumo de `/api/state` y `/stream/editor`.
- [interactive_game.py](../../interactive_game.py): configuración y motor del juego, captura de cámara, calibración ArUco y detección YOLO/HOG. Los [marcadores ArUco](../../vision/aruco/) están en el repositorio; los pesos YOLO son locales.

## Cómo trabajar

1. Identifica el flujo afectado y confirma la causa en el código antes de editar. Reutiliza los métodos existentes y limita el cambio al alcance pedido.
2. Si cambia un dato compartido, revisa sus lectores y escritores: guardado y carga de `project.json`, rutas relativas a `assets`, rutas Flask y controles web. Conserva la lectura de proyectos anteriores y los mensajes de interfaz en español.
3. Para geometría o reproducción, distingue coordenadas de escena, del Canvas y de la salida. Comprueba los efectos en orientación, escala, guías y selección de monitor cuando corresponda.
4. Para cambios de estado o concurrencia, respeta las transiciones entre edición, control web y ejecución. Usa los mecanismos existentes (`run_on_ui_thread`, `root.after` y `web_lock`) donde correspondan y verifica que se liberen ventanas, hilos y captura al salir.
5. Valida en un proyecto de prueba, sin modificar archivos del usuario. Usa comprobaciones de sintaxis y pruebas enfocadas según el cambio; con `python main.py` verifica el flujo gráfico cuando el entorno lo permita. Distingue las comprobaciones realizadas de las que requieran cámara, marcadores, proyector, segundo monitor o un dispositivo en LAN.

Entrega un resumen breve de los cambios, las pruebas realizadas y cualquier validación pendiente.
