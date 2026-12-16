# Log del Piloto Kalys — Pre-Flight Adversario & Spec-of-2

> Inicio: 2026-12-12 22:11 CST | Coordinadora: Kz 1ª | Diseño: Kalys + candados Kz ([preflight-spec2.md](preflight-spec2.md))

## Reglas de rigor congeladas (Kalys tras corte 1/5)
- **Prompt congelado** durante los 5 tickets (no tocarlo para no contaminar la muestra).
- **Secuencia estricta en #2–#5:** el generador no toca teclado hasta que Cyrus entregue la lista de minas.
- **Priorizar cuello de botella real:** al menos 2–3 de los próximos 4 tickets deben ser **back o full-stack con lock de Pavilion y datos legados**.

## Métricas objetivo (5 tickets Pre-Flight + 1 módulo Spec-of-2)
1. **Tasa de cierre en `r1`** (vs. línea base r2–r4).
2. **Minutos totales de compuerta/lock** en Pavilion/h310 por ticket.
3. **% de minas reales vs. ruido hipotético** (umbral >= 50%).

---

## Ticket #1 — Pre-Flight Adversario (2026-12-12 22:11)
- **Alcance:** HM «Días restantes» en portal de solicitantes (`:8445`, `hecho-en-mexico-frontend` ↔ `hecho-en-mexico-backend`) consumiendo el cálculo oficial en días hábiles del back.
- **Pre-Flight (solo lectura):** Cyrus (Codex corp, Pavilion) — despachado 22:11, entregado 22:12 (**1m 55s**).
- **Generador:** Nemo (Claude corp, h310) — minas entregadas 22:13 como criterios de supervivencia.
- **Auditor P0.28 (a ciegas, sin ver lista de Cyrus):** Samy (Codex, 305v4).
- **Minas entregadas por Cyrus (7/7 ancladas a archivo:línea real en disco):**
  - `[M1]` `MisSolicitudesHttp.ts:16,60-66` + `solicitudSeguimiento.ts:76` (`fechaPrevencion`): Zod descarta los 3 campos oficiales y la fila exige fecha de notificación que la lista no entrega.
  - `[M2]` `MisSolicitudesController.java:181-192` + `MisSolicitudesHttp.ts:54`: exigir plazo en todas las filas invalida `z.array` entero (mezcla RECIBIDA con nulls + contrato anterior + aclaración).
  - `[M3]` `PlazoPrevencion.java:98-107` (`Vigencia`): distinguir `(1, false)` vigente, `(0, true)` vencida sin acción, `(null, false)` respondida `—`.
  - `[M4]` `openapi.json:1687-1690` + `solicitudSeguimiento.ts:64-68`: fecha límite civil interpretada como UTC medianoche muestra día anterior en CDMX.
  - `[M5]` `solicitudSeguimiento.ts:129` (`VALOR_ORDEN.plazo`): ordenar por plazo oficial (vencido, 2, 10, `—`), no por cálculo viejo.
  - `[M6]` `SeguimientoView.tsx:108-122`: pestaña abierta conserva plazo inicial tras atender prevención en otra pestaña.
  - `[M7]` `JdbcSolicitudesEnviadas.java:32-41` + `MisSolicitudesHttp.ts:49-58`: el plazo ya viene en el `LEFT JOIN LATERAL` de la lista (1 solo GET de lista, 0 GETs de detalle).
- **Minas reales vs. ruido:** **8/8 reales (100% ancladas en disco, 0 ruido)** — todas cubiertas desde `r1`.
- **Ronda de cierre (`r1`/`r2`/...):** **TRIPLE VERDE en `r3`** (Samy 18:15 — back `#38 ed0921d`, solicitantes `#63 36a92c0`, funcionarios `#11 af163c7`). **0 P0 y 0 P1** en toda la auditoría P0.28 ciega (`r1`: 1 P2 `.env` + 2 P3 restauración; `r2`: cerró los 3 pero throttle `60 s` introdujo 1 P2 con JWT `30:30`; `r3`: Triple Verde `114/114` back + `107/107` sol + `86/86` func).
- **Minutos de compuerta (h310/Pavilion):** `r1` (h310) **17.8 min** + `r2` (Pavilion) **16.8 min** + `r3` (Pavilion) **16.6 min** = **51.2 min total** (3 repos full-stack).
- **Estado:** **PILOTO KALYS 5/5 CERRADO.** Autorizado squash + despliegue a HM QA (`18:15`), reporte final en `playbook/CLIPBOARD.md`.
