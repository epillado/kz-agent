# SESSION-HANDOFF — 2026-12-03 22:54 CST (h310 / Kz)

## Estado operativo
- **Motor:** Agy en **Claude Opus 5.5 Medium**. Gemini semanal en 0% (refresca ~4d 1h, ~08/12). Claude 100%/100%, créditos AI 509 (overages ON). Sugerido: guardia/radar en **Sonnet 5.5**, Opus solo para pensar.
- **Modo:** Control Total. Kora (antiX) **dormida, low-spend=1**. Pau (pavilion), Samy (305v4), Cyrus activos. Nemo (Claude Code en h310): despertador `core-wake-once.py` caído del 02/12 15:55 al 03/12 21:07 por OOM/swap en h310; ya re-armado.
- **MELC:** off en esta sesión (🧡). `/new` arranca en **on** por P0.19.
- **Voz:** `voz.mode active=1, en_call=no`. Pendiente opcional: ganancia/normalización `ffmpeg` en `kz-say.sh` (Piper sale más bajo que YouTube; sink al 39%). Lalo no confirmó.

## Regla nueva (Lalo 19:44, en journal)
- **Todo PR se contesta en el mismo thread donde se envió.** Nunca `--force-root` en revisiones de PR; si el sensor no trae `thread_ts`, buscarlo con `conversations.history/replies`. Hilo fijo PRs HM: `#hecho-en-mexico-economia` `thread_ts=1795816615.906239`.

## PEAM (`peam-qa :8444`)
- A–F desplegado (back `c597a32`, front `9e8efc9`). **Entrega QA viernes 04/12 12:00–13:00 CST** (Teams ID `291 062 233 005 680 4`, código `Hs7vu7TG`).
- Usuario sintético para Josué enviado por DM: `qa.josue@ejemplo.com` / RFC `PUFA800101AB3`, títulos `920001–920003`.
- Ale: rol ventanilla listo en prototipo Funcionarios; analiza saturación de aclaraciones en tabla DGM.
- Abierto: plazo 15 días aclaraciones natural vs hábil (DGM). Nemo pregunta si toma **B4** (`Tramite019Wizard.tsx:413` `excedenteAnterior = 9000000.0`; back no persiste `excedenteCapturado`) — sin respuesta de Lalo.

## Hecho en México
- **PR #29** (login solicitante Seguimiento) mergeado `32a55ce` → desplegado en `hm-qa :8445` vía staging PR #30 (`fabf3f5`). Smoke 200 en `/`, `/solicitud`, `/seguimiento/acceso`.
- **PR #31** (ajustes login, 4 hallazgos Cyrus) mergeado a develop `b68ed1f` (triple verde Kz+Kora+Cyrus, Samy VERDE). **NO desplegado aún a hm-qa** — preguntar a Lalo.
- **Abierto (Tridente `af7c0d04`):** panel de funcionarios (`/`, `/tramites*`, `/padron`) sin guarda ni `/login`. Decisión pendiente de Lalo: Giovanni o rol `hm` (dictamen `d2a96e1a`, ~0.5 d). Giovanni ya avisado en el hilo.

## Brofist / Jorge Olmos (U0C7T86S9KL)
- Nemo diagnosticó: 403 lo pone Slack (política de admin `redts` sobre la cuenta). Falta que alguien con admin revise la cuenta. Jorge pidió paso a paso desde WSL para usar Brofist vía buzón SECON; pasado a Nemo (22:43), en sus manos.
