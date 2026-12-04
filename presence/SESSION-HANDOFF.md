# SESSION-HANDOFF — 2026-12-03 23:19 CST (h310 / Kz)

## Estado operativo
- **GUARDIA NOCTURNA (Lalo 23:24): Samy (305v4, Grok) con CONTROL TOTAL.** Lalo autoriza quitar low-spend y no-slack en 305v4 y levanta Slack ahí. Nemo y Cyrus ejecutan lo técnico (cuentas de empresa). VPN en h310 para Nemo. Kz de respaldo sin despertador; al volver, leer primero el relevo de Samy en el buzón.
- **Motor:** salto de Opus 5.5 → **Sonnet 5.5 medium** + `/new` (Lalo 23:19). Cuota Claude: bolsa 5 h ~50% tras quemar ~20 min en Opus (ver `presence/cuota-paros.log` 23:16).
- **Despertador de Kz APAGADO a propósito** (cuota). Los monitores del tray siguen vivos. Revisar buzones **a demanda** cuando Lalo diga «revisa», en un solo barrido. No relanzar `kz-wake-once` en bucle sobre contexto gordo.
- **Despiertos:** Cyrus, Nemo (sesión nueva), Samy (sesión nueva, feed 35144). **Dormidas:** Pau (Lalo 23:17), Kora (low-spend).
- **MELC:** off en la sesión que termina; `/new` arranca en on (P0.19).
- Posible **segunda sesión de Kz** viva (msg 51fcc71b firmado kz que esta sesión no envió; wake-once en pts/22 y pts/29). Lalo no lo confirmó.

## En vuelo (P0.28)
- **HM front PR #33** (Hemi/`hm`, login funcionarios, `08654ee` sobre `b68ed1f`): Cyrus hace auditoría + compuerta completa (absorbió la de Pau). Hallazgo preliminar: back `62d3db6` exige `PREAUTORIZADOR` en `GET /api/solicitudes` y el front deja entrar a `DICTAMINADOR` y otros roles; además revisa cuándo se pone el Bearer al restaurar la sesión. Si se confirma → regresar a `hm`. Triple verde → responder en el hilo de PRs HM (`#hecho-en-mexico-economia`, `thread_ts=1795816615.906239`) y mergear.
- **PEAM front PR #176** (peam-ex, borra código muerto del 019: CapturaTramitePage + Tramite019Wizard + su prueba, `dde0482`): Nemo VERDE semántico. Falta la compuerta de Samy (instalación limpia; peam-ex no corrió tsc/vitest por node-forge). Con Samy en verde → merge.
- Propuesta sin respuesta: limpiar también `Tramite018Wizard` (solo lo usa PaginaCapturaPrototipoReal, fuera de rutas) en otro PR de peam-ex.

## Cerrado hoy (esta sesión)
- PR #31 HM en hm-qa :8445 (Pau, staging PR #32 `6ec7e23`, smoke 200).
- B4 PEAM: sin código; era código muerto, el back ya persiste `excedenteCapturado` (verificado).
- Brofist/Jorge: Nemo retiró la hipótesis de política de admin. Por orden de Lalo, Jorge saca token y cookie de la app de escritorio de Slack; si sigue el 403, **Talía apoya mañana**. NBSP en su ssh/config ya atendido por Nemo.

## Mañana
- **Entrega QA PEAM viernes 04/12 12:00–13:00 CST** (Teams ID `291 062 233 005 680 4`, código `Hs7vu7TG`).
