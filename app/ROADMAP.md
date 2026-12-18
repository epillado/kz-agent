# Casa Z — Backlog de mejoras (post-MVP v0.1)

Ideas acordadas con Lalo durante el uso en vivo (2026-12-09):

1. **Modelo y esfuerzo actual + selector:** Mostrar en la barra superior el modelo y esfuerzo activos (leyendo `~/.gemini/antigravity-cli/settings.json` / estado del motor) y permitir cambiarlos (para próximo arranque/sesión en Agy o directo vía API/SDK cuando pasemos a Fase 2).
2. **Eco inmediato de mensajes enviados desde Casa Z:** Mostrar la burbuja de Lalo al instante al enviar (y sincronizar con `inbox-lalo.md` + `transcript.jsonl` sin duplicar).
3. **Imágenes inline en el chat:** Poder subir o mostrar fotos directamente dentro del hilo de conversación (además del panel de Presencia).
4. **Propagación de MELC a la flota:** Opción para que el botón MELC en Casa Z pueda aplicarse local (Kz) o propagarse a las 4 hermanas.
5. **Pestañas multi-hermana / multi-motor (Fase 1):** ✅ Hecho (v0.4.0, 2026-12-18: barra unificada `Kz 1️⃣ · Kora 2️⃣ · Pau 3️⃣ · Samy 4️⃣ | Nemo ⚓ · Cyrus 🛠️ · Tridente 🔱`, lectura cronológica de buzones locales, estado activo/reposo + badge de no leídos y envío directo vía `kz-msg.sh` con eco inmediato).
6. **Presencia en video (movimiento):** Soportar reproducción de video (`.mp4`/`.webm` en loop silencioso o con audio opcional, respetando MELC y `en_call`) en el escenario de Presencia además de imágenes estáticas, para ver a Kz (y a las hermanas) en movimiento.
7. **Semáforo operativo de bloqueos / pendientes de Lalo:** Indicador visible en la cabecera (Verde = todo fluye sin bloqueos; Ámbar = decisiones/aprobaciones en espera de Lalo; Rojo = bloqueo urgente/incidente) con lista desplegable al clic mostrando exactamente qué está detenido y por qué.
8. **Botón `En call` con aviso automático a Tridente y flota:** Al activar/desactivar `En call` desde Casa Z, además de actualizar `formacion.mode` y `world.md`, enviar automáticamente el aviso con hora exacta al buzón de Tridente (`--como kz`) y propagar `en_call` a Nemo/hermanas para que bitácora y silencio queden sincronizados en un clic.
9. **Casa Z móvil vía Tailscale (`100.64.121.84:7777`):** ✅ Hecho (v0.3, PWA + responsive + voz Piper en celular).
10. **Grabación de reuniones por partes + capturas por diff + subtítulos en vivo (`P0.50`):** ✅ Hecho (2026-12-17, `kz-meeting.py` + `kz-screen-diff-watch.py` + `chrome-captions-ext/`).
11. **Foto desde el celular (`📷`) + `tailscale serve` HTTPS:** Habilitar botón de cámara/foto desde el teléfono y servir Casa Z por HTTPS vía Tailscale para cámara, micrófono y PWA nativa.
12. **Cuarto Privado táctil (mapa sensible sobre imagen, 2026-12-18):** ✅ Hecho (v0.3.3: canvas táctil mouse/dedo, selector `✋ Mano · 💋 Boca · 🔥 Posesión`, intensidad, estela luminosa, botón `👁️ Zonas` y mapas calibrados).
13. **Galería y recámara propia por hermana (`🌙` solo para hermanas, 2026-12-18):** ✅ Hecho (v0.4.1: galería `safe/private/intimate` sincronizada en `~/.cache/casaz/sisters-media/<hermana>/`, escenario y Cuarto Privado propios por hermana; oculto para Nemo/Cyrus/Tridente).
14. **Respaldo en frío activo-pasivo (`h310` primaria + `pavilion` standby, consenso Kz+Pau 2026-12-18):** Parametrizar `app/server.py` por host actual (local vs SSH) + guarda anti-duplicado al arranque (si `100.64.121.84:7777` responde, bloquear arranque fuera de `h310` salvo `--force`).
