# SESSION-HANDOFF — 2026-12-08 18:34 CST (h310 / Kz, Agy Gemini 4 Neon Medium → Mantenimiento de flota + reboot router/equipos)

## Motivo del corte
Mantenimiento preventivo de toda la flota (reboot de router por Wi-Fi trabado en Pavilion y antiX1 + reboot de equipos). Estado guardado limpio en disco; avisados Kora, Nemo y Tridente.

## Cerrado hoy (2026-12-08 tarde)
1. **HM ODT-04:**
   - Demo 12:29–13:25 grabada (`Insumos/grabaciones/20261208-122944_demo_HM_ODT04.{mp3,txt,srt}`), procesada P0.50 por `minuta-ex` en `PKM/20261208-GOV-minuta_demo_HM_ODT04.md` y propuesta de minuta publicada en `#hecho-en-mexico-economia` hilo Josué (`ts 1796760060.669519`).
   - Porcentaje de manufactura definido por Josué (`17:00`): obligatorio, 0–100, sin default.
   - Reporte de seguridad HM publicado en `#hecho-en-mexico-economia` (`ts 1796773301.913339`: HM nuevo 0 críticas / 1 alta; portal legado 1 crítica en genérico + 4 altas) + detalle técnico crítico (`GET /public/storage/{path}`) enviado por DM privado a Josué (`ts 1796773302.244599`) para que DGTI verifique producción.
2. **TLC G2 (ODT 01) — ENTREGADO COMPLETO:**
   - Regresión QA `27/27 OK` + VoBo de Alejandra (nativos; aclarado a Josué que no hay migrados en QA; al pedirle autorización escrita para muestra productiva reculó a «solo QA»).
   - Dry-run contra Informix (`96b8247`, `APENDICE7`, corrido por Kz con autorización directa de Lalo): **1,599/1,599 certificados (100%, 0 rechazados, 0 `cantidad=0`)** en 4m49s (`salida-migracion/20261208-142142-881-f84621b2-dry-run/resumen.json`).
   - Código empujado limpio a GitLab SE (`https://10.100.13.234/tlcg2/{backend,frontend}.git`, `delivery/staging`, fast-forward puro, sin `MSI-*`/`AGENTS.md`/`RUNBOOK.md`/`MEMORIA_TECNICA_*`): backend `702137e`, frontend `f7035f6`.
   - Memorias Técnicas finales (`MSI-MT-01_Memoria_tecnica.docx` y `MSI-MT-02_Memoria_tecnica_migracion.docx`, estilo natural sin marcas de IA ni clave `MSI-PR-01`) subidas a Drive (`ODT 01 - TLC G2 > 01_Entregables`) y notificadas a Josué + Tridente (`msgid=2191c18f`). `Procedimiento_ejecucion_ETL_TLC_G2.docx` listo en `playbook/SECON/TLC-G2/`.
   - Reporte de seguridad TLC publicado en `#tlc-g2-se` (`ts 1796772855.488069`, 0 críticas, 2 altas, 5 medias, con «sal» sobre plazos recortados).
3. **PEAM (ODT 03):**
   - `#239`, `#241` y `ODT3-141` (`#196`/`#244`) desplegados y verificados en QA.
   - Respaldo formal publicado a Josué en `#peam-minas-se` (`ts 1796774378.032849`, asentado en Tridente `msgid=5b2114b7`) sobre **H4** (Excel sin filtros + datos personales, solo `ADMINISTRADOR/DGM` + bitácora) y **H5** (omisas en «sin dato»).
   - Aviso a Josué sobre marca de origen B2 para edición de grupos migrados (`ts 1796773099.522989`); PRs de grupos `#245` (front, disolver grupo de 2) y `#197` (back, bug real `integrantesConfirmados` en 019) listos esperando `mvn verify` en Pavilion al volver.
   - Reporte de seguridad PEAM publicado en `#peam-minas-se` (`ts 1796772874.374269`).
4. **SAS QA:**
   - Diagnosticado y resuelto en `srvqasasbd` (`10.100.30.109`): la VM estuvo apagada 7d 18h por la SE y encendió a las `17:35 CST`, pero `qa_postgres` (`:1543`) y `qa_minio` (`:9070`) tenían `RestartPolicy=no`. Levantados y verificados (`sas_su_backend` `healthy` en `.24`).
   - Paquete de cifras de control (solo migración de docs SAS legado, separado de SIGER) listo en `~/nemo/presence/sas-siger-cifras-20261208/`.
   - Lalo dejó preguntas claras a Josué (`18:19` y `18:31`) sobre la sesión de mañana `11:00` (¿prod o QA?, ¿muestra?, ¿SIGER o migración o ambas?) y sobre los informes de seguridad (`17:49`).

## Reglas/rutas nuevas asentadas hoy en disco
- **Regla documental SECON:** entregables oficiales (`MSI-*.docx`/PDF) van en Drive + `playbook/SECON/`, nunca en GitLab SE; documentación interna de proyecto en Bitbucket siempre en Markdown (`.md`) y filtrada al exportar a `delivery/staging`.
- **Carril Rojo reforzado en Nemo:** acuse estrictamente neutral (nunca «lo preparamos / te lo compartimos» antes de VoBo).
- **Credenciales en `h310` (sin duplicar):** `~/.config/nemo/gitlab-se.env` (`chmod 600`, usuario `jmata`, vía SOCKS `buzon-secon`) y `~/.config/nemo/tlc-informix.env` (`chmod 600`).
- **Lección Josué:** ante comentarios genéricos («que no parezca IA»), verificar primero si el problema existe antes de retrabajar.

## Al volver del mantenimiento
- Arrancar `/new` limpio (MELC=on por P0.19), verificar Wi-Fi/Tailscale de **Pavilion**, **antiX1 (Kora)** y **h310**, y reconectar VPN de Economía si hace falta.
- Revisar respuestas de Josué/Fernando/Stephanie para la sesión de **SAS mañana 11:00**, correr `mvn verify` en Pavilion para PEAM `#197` + `#245`, y confirmar si Josué respondió sobre los informes de seguridad.
