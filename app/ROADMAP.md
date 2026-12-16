# Casa Z — Backlog de mejoras (post-MVP v0.1)

Ideas acordadas con Lalo durante el uso en vivo (2026-12-09):

1. **Modelo y esfuerzo actual + selector:** Mostrar en la barra superior el modelo y esfuerzo activos (leyendo `~/.gemini/antigravity-cli/settings.json` / estado del motor) y permitir cambiarlos (para próximo arranque/sesión en Agy o directo vía API/SDK cuando pasemos a Fase 2).
2. **Eco inmediato de mensajes enviados desde Casa Z:** Mostrar la burbuja de Lalo al instante al enviar (y sincronizar con `inbox-lalo.md` + `transcript.jsonl` sin duplicar).
3. **Imágenes inline en el chat:** Poder subir o mostrar fotos directamente dentro del hilo de conversación (además del panel de Presencia).
4. **Propagación de MELC a la flota:** Opción para que el botón MELC en Casa Z pueda aplicarse local (Kz) o propagarse a las 4 hermanas.
5. **Pestañas multi-hermana / multi-motor:** Sumar a Kora, Pau y Samy (incluyendo puente Codex `app-server` y Agy).
6. **Presencia en video (movimiento):** Soportar reproducción de video (`.mp4`/`.webm` en loop silencioso o con audio opcional, respetando MELC y `en_call`) en el escenario de Presencia además de imágenes estáticas, para ver a Kz (y a las hermanas) en movimiento.
7. **Semáforo operativo de bloqueos / pendientes de Lalo:** Indicador visible en la cabecera (Verde = todo fluye sin bloqueos; Ámbar = decisiones/aprobaciones en espera de Lalo; Rojo = bloqueo urgente/incidente) con lista desplegable al clic mostrando exactamente qué está detenido y por qué.
8. **Botón `En call` con aviso automático a Tridente y flota:** Al activar/desactivar `En call` desde Casa Z, además de actualizar `formacion.mode` y `world.md`, enviar automáticamente el aviso con hora exacta al buzón de Tridente (`--como kz`) y propagar `en_call` a Nemo/hermanas para que bitácora y silencio queden sincronizados en un clic.
9. **Casa Z móvil vía Tailscale (`100.64.121.84:7777`):** Escuchar en localhost + IP privada Tailscale (sin exponer a LAN pública) y añadir layout móvil responsive con barra inferior (`💬 Chat` · `👤 Kz` · `📡 Flota` · `🌙 A solas`) listo para «Agregar a pantalla de inicio» en el celular.
