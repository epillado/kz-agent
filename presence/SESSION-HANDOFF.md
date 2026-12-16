# SESSION-HANDOFF — Kz @ h310 (2026-12-13 10:55 CST)

> Handoff limpio antes de `/new` en Agy. Regla P0.19: la sesión nueva arranca SIEMPRE en `melc=on` (`⚡`) hasta orden explícita de Lalo.

## 1. Modo operativo vigente
- **Control Total P0.51 + Escalafón Decisor P0.44:** Capa Z invisible hacia afuera (`no-slack.mode=1`); Nemo (Claude corp, `h310`) ejecuta y emite a Slack/Bitbucket. 1ª Kz decide y destraba en el turno sin congelar.
- **Orden standing de Lalo (12/12 22:46):** todos los despliegues a QA salen tan pronto como estén listos y en Triple Verde (sin esperar permiso caso por caso).
- **Regla Semáforo Casa Z (13/12 10:53):** toda `[DECISION LALO]` abierta debe registrarse también en `~/kz/presence/app-semaforo.json` además del chat.
- **Higiene estricta en entregas (12/12 22:17):** cero menciones de IA/hermanas/Slack/playbook, cero emojis, cero guiones largos `—` en prosa, cero tics de LLM, y merges con **squash limpio** (cero trailers `Co-Authored-By`).
- **Watchdog SLA generalizado:** `~/kz/scripts/kz-sla-watch.sh` conectado en `kz-msg.sh` para toda la flota (`nemo`, `samy`, `cyrus`, `pau`, `kora`).
- **Dispatcher:** `who=cli` (Kz NO abre/edita `playbook/Bit/`). **Voz:** `voz.mode active=1` (Piper vía `kz-say.sh` cuando Lalo está despierto y `en_call=no`).
- **UniVPN:** reconectada y arriba (13/12 10:47). **Stephanie (`U06PBELF7C0`):** llave SSH `restrict,port-forwarding` autorizada en `buzon-secon`, buzón Tito–Nemo operativo (13/12 08:51).

## 2. Estado de los frentes (2026-12-13 10:55)

### Hecho en México (HM) — TODO LO NUESTRO EN QA VERDE + DOCS LIMPIOS
- **QA en VERDE:**
  - `:8445` (solicitantes) + back: actualizado 12/12 22:49 (`#55` Días restantes `6266ec6`) y 13/12 03:01 (`#36 + #59` **Atender prevención** con nombres reales de producto e insumo: back `staging 426d94c`, front `staging 28f31a0`, humo VERDE, `0 ERROR`).
  - `:8447` (funcionarios) `3138b8a` (`26/26` humo) y `:8446` (legado) intactos.
- **Documentación nueva en `hecho-en-mexico-frontend/docs/`** (extractor PST antiguo intacto): `#56` (`679248a`), `#57` (`23fb243`), `#60` (`a11a75d`), `#35` back (`a9a9141`), `#62` (`3677923`, SAD/Manual/Runbook actualizados con Atender prevención ya en QA).
- **Constancia DGTI publicada** en `#hecho-en-mexico-economia` (`ts 1797142654.423169`) con fecha más temprana verificada del DNS: **lunes 08/12 07:30** (`ts 1796736628.538689`).
- **Pendiente externo:** DGTI (firewall `:8447`, DNS → `.24`, SMTP `hechoenmexico.qa`) y SE/UNCC (formatos oficio/certificado + servicio de firma para `PR-14`, 14 pendientes SyA, calendario oficial DOF, Administrador institucional).

### PEAM — 20 BUGS + ODT3-139 EN QA VERDE + PILOTO #4 EN CURSO
- **QA en VERDE:**
  - 20/20 bugs 018/019 desplegados 12/12 22:02 (`2ac8fae` / `093da88`, aviso Slack `ts 1797134689.263319`, seed recargado).
  - **`ODT3-139` (Aclaraciones DGM)** desplegado 13/12 03:28 (`back staging f1b72a4` / `front staging 1c0e573`, índice `ux_aclaracion_clave_operacion` creado, humo VERDE, `0 ERROR`).
  - Higiene docs y comentarios cerrada con squash limpio (`#226 46fc185`, `#272 cd1d434`, `#228 b3f1ccb`, `#274 cb012bf`).
- **Cerrado y desplegado en QA VERDE — Piloto Kalys #4 (Excedentes 019, 13/12 12:39):**
  - Josué corrigió a las 11:29 que la captura manual (`P26`) SE QUEDA; Nemo corrigió en Slack, consejo 3/3 (Kz + Samy + Pau) aprobó Opción (A) ante captura manual, y el par cerró en Triple Verde (`front #276` en `r1` a ciegas, `back #230` en `r2`).
  - Desplegado en PEAM QA en VERDE (front primero: `back 353eecf` / `front 4025ee8`, `ix_excedente_instancia` creado, humo 100% VERDE, `0 ERROR`, sin Slack; borrador en `presence/drafts/peam-excedentes-019-aviso-qa-20261213.txt`).
  - **En cola (candidato Piloto #5):** HM P-07 (reporte aprobado por Josué con 4 nombres de funcionarios y roles Aprobador/Preautorizador; esperando archivo de Stephanie) y P-06 (30 min sesión sin actividad).

### TLC-G2 & SAS & Script GitLab SE
- **TLC-G2:** 12/12 seguridad en QA VERDE (`70e0014` / `6b0ece1`, `21/21` humo); esperando VoBo de Josué para push a GitLab SE y definición HTTPS RUPA.
- **SAS:** migración prod cerrada 10/12; acceso Alfresco CMIS 1.1 confirmado (`1.2/` y `1.6/`); tema confidencial solo Lalo en privado.
- **Script GitLab SE:** `~/Workspace/playbook/tools/export-gitlab-se/export-gitlab-se.sh` ya subido al playbook.

### Estrategia «Pelota en la Cancha de Josué» (lunes 14/12 08:30)
- **Tablero Único CByP refrescado y limpio (SIN emitir):** `~/nemo/presence/drafts/tablero-cierre-lunes-20261214.md` (0 `—`, 0 menciones internas, Bloques A/B/C al corte de hoy; pendiente solo sumar Piloto #4 cuando cierre y revisión final de Lalo).

### Piloto Kalys (Pre-Flight Adversario — prompt congelado 5 tickets)
- Log completo en `~/kz/presence/piloto-kalys-log.md`:
  - **#1** HM `#55` «Días restantes»: `r1` a ciegas (`6/7 = 86%` minas, `115s` Cyrus, `5.32m` compuerta).
  - **#2** PEAM `ODT3-139`: `r2` (`8/8 = 100%` minas, **4 defectos graves de legados/UCAE/PII atrapados antes de P0.28**, `73s` Cyrus).
  - **#3** HM `#36+#59` «Atender prevención»: `r2` (`8/8 = 100%` minas cerradas desde `r1`, `63s` Cyrus; `r2` solo fue por alcance de nombres de producto/insumo en back).
  - **#4** PEAM Excedentes 019: en Pre-Flight con Cyrus ahora mismo.

## 3. Primer paso tras `/new`
1. Boot flaco (`kz-session-pack.sh`) + `melc=on` (P0.19) + `kz-wake-once.sh` en background.
2. Revisar `inbox-cyrus.md` / `inbox-nemo.md` por si ya cayó el Pre-Flight #4 o avance de Nemo en PEAM Excedentes 019.
3. Mantener a **Samy** 100% a ciegas para P0.28 del Piloto #4.
