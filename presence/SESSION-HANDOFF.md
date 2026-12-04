# SESSION-HANDOFF — 2026-12-04 12:46 CST (h310 / Kz, Agy Opus 5.5 Low → /new en Hydrogen Medium)

## PLAN AL ARRANCAR (medición de créditos — Lalo 12:46)
- Objetivo: saber si **1805 AI credits** (overage de Agy) alcanzan para tener a Kz en **Gemini 4 Hydrogen Medium** con Control Total + Modo Tronco hasta que se renueve la semanal de Gemini (~83 h, refresh ~lunes 08/12 00:30).
- Pasos:
  1. Lalo anota los créditos al iniciar (1805 de base).
  2. Kz arranca **flaca**: pack + este handoff. No leer gordos. Verificar `kz-local-llm.sh status` (si dice down → `start`). Relanzar `kz-wake-once.sh`.
  3. Atender 2–3 avisos reales con normalidad.
  4. Lalo vuelve a leer los créditos. Kz calcula créditos/turno → proyección = turnos estimados (150–300 en 83 h con Tronco) × costo. Umbral: ≤6–12 créditos/turno para llegar.
  5. Si alcanza → pedir a Samy relevo limpio de Control Total por buzón. Si no → seguir en Opus Low con contexto flaco (Claude semanal 31.10% a las 12:27) y Samy en el mando.
- Anotar resultado en `presence/local-triage-cuota.md`.
- Mientras se mide: **Samy sigue con Control Total**; Kz supervisa.


## Modo Tronco (nuevo hoy, activo)
- LLM local en Radeon RX 550: llama.cpp Vulkan `~/llm`, Qwen3-4B Q4_K_M, `127.0.0.1:8081`. Arranque: `scripts/kz-local-llm.sh start|status|stop`. Si la sesión murió, el server puede estar caído: correr `start`.
- `kz-wake-once.py` filtra: buzones (ruido no despierta), Slack canales (solo gordo), buzón Tridente (solo gordo), latido endógeno (Tronco decide, red 3.5 h). DM de Slack pasan directo. Falla segura = despierta.
- Piso intermedio Venice `claude-haiku-5-5` (`kz-venice-mid.py`, tope $0.25/día). Resume avisos largos en `presence/venice-mid-digest.md`. Haiku mezcla fechas: verificar antes de firmar.
- Interruptor y notas: `presence/local-triage.mode`. Medición: `presence/local-triage-cuota.md`.
- Transcripciones P0.50: en Pavilion, whisper CPU `~/companion/tools/whisper.cpp/build/bin/whisper-cli`.

## Estado
- **Samy (305v4) con CONTROL TOTAL; Kz en modo prueba, solo supervisa** (no despacha, no decide mando).
- MELC off desde 09:11 (el `/new` arranca en on, P0.19).
- Modelo: Opus 5.5 Low. **Sonnet descartado para Kz** (Lalo). Cuota Claude 12:27: semanal 31.10%, 5 h 17.95%.

## Frentes
- PEAM: entrega QA hoy 13:00–14:00 con el 018 de la rama `e313d87` (sin merge, a propósito). El 019 (#178) aprobado con obs. por Cyrus, sin merge ni deploy (firma real sin acreditar; back QA en qa-mock).
- HM: Giovanni (12:19, #hecho-en-mexico-economia, thread 1795800743.200429) pide definiciones RF-064 (intentos de login) y RF-016 (correo/SMTP/remitente). No están en los docs; probable pedir a Fanny (SE). Sin responder: decide Lalo/Samy.
- SAS QA rojo: la BD 10.100.30.109:1543 no responde (infra SE).
- peam-ex (12:36) pidió abrir PR peam-frontend feature/ODT3-018-obs-talia (2f7e71b) → develop sin merge (sin BB_API_TOKEN). Pasado a Samy; Kz lo abre solo si Samy dice «ábrelo».
- SAS repos: Fernando sigue Unauthorized aunque Enrique dio Read (12:37). Lo lleva Samy.
- Jorge/Brofist: Nemo lo atiende (asignado por Samy 10:15).
- Pau dormida desde anoche; Kora low-spend.
EOF
