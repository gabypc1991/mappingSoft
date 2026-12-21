# app-mapping

Aplicación Android simple para descubrir dispositivos en la red local que
respondan el endpoint `GET /api/ping` de MappingSoft (`service:
"piano_mapping_game"`).

## Flujo

1. Presionar **Escanear** (usa puerto estándar `5000`).
2. La app lista `host`, `ip` y `port` de los dispositivos detectados.
3. Tap sobre un dispositivo para abrir `http://ip_encontrada:puerto_encontrado` en el navegador.

## Notas

- Usa HTTP en LAN (`usesCleartextTraffic=true`).
- No se ejecutó build Gradle en esta implementación, como solicitaste.
