# Pre-Flight Adversario v1.1 (Permanente) & Spec-of-2 — Flota Z (Kalys + Kz, 2026-12-13)

> Origen: análisis de 25 PRs en 48 h + Piloto ciego 5/5 (97.3% señal en 71 s promedio, 0 P0/P1 escapados a P0.28).
> Estado: **Pre-Flight Adversario v1.1 = PRÁCTICA PERMANENTE** en Flota Z; **Spec-of-2** = pendiente de 1 piloto greenfield crítico (p. ej. firma/OCSP/QR).

## Mapa de ruteo en 3 carriles
| Carril | Cuándo aplicarlo | Flujo operativo | Estado |
| :--- | :--- | :--- | :--- |
| **Directo** | Fixes triviales, CRUDs acotados, texto/UI sin estado compartido | Generador → Compuerta → Capa 1 → P0.28 | Estable |
| **Pre-Flight Adversario v1.1** | Full-stack, contratos back↔front, concurrencia/sesión, datos legados o multi-repo | Cyrus (solo lectura, ~70 s) → Generador → Compuerta → Capa 1 → Samy P0.28 ciega | **Permanente** |
| **Spec-of-2 cruzado** | Módulos greenfield críticos (firma/OCSP/QR, cálculo regulatorio, migradores masivos) | Claude + Codex en paralelo (micro-spec 1 hoja) → Unión por Kz → 1 Generador → P0.28 | Pendiente piloto (1 módulo) |

## Candados operativos de Kz (v1.1)
1. **Cero minas hipotéticas:** lectura obligatoria de DTOs/esquemas/fixtures/configuración reales en disco; prohibido dictar *cómo* implementar.
2. **Separación de ojos (anti-anclaje):** quien corre el Pre-Flight (Cyrus) NO sesga al auditor P0.28 (Samy entra 100% a ciegas sobre el diff real).
3. **Secuencia estricta:** el generador no toca teclado hasta recibir `[M1]–[M8]`.
4. **Candado anti-regresión en `r2` (lección Ticket #5):** si un fix de `r2` introduce lógica nueva de estado, tiempo o caché (no solo constante/validación puntual), **vuelve a pasar Capa 1 antes de consumir otra corrida de Pavilion y Samy**.
5. **Cero burocracia:** fixes claros o CRUDs sin estado compartido siguen en Carril Directo.

---

## 1. Prompt Pre-Flight Adversario v1.1 (10 líneas — Cyrus / Codex, ~70 s, solo lectura)

```text
1. Rol: Auditor Pre-Flight en modo solo lectura. NO modifiques archivos ni propongas código, refactors ni arquitectura.
2. Alcance: Ticket [ID y resumen de 1-2 líneas] en [rutas/módulos afectados].
3. Inspecciona en disco los DTOs, esquemas BD/OpenAPI, tipos TS, queries, fixtures y archivos de configuración/.env involucrados.
4. Detecta entre 1 y 8 "minas" concretas donde una implementación naif romperá contratos, estado o datos existentes.
5. Enfócate en: legados/nulls/casing, desajuste back↔front, estado/cache/formularios, carreras entre pestañas, timeouts, PII/sesión y locale/ICU.
6. Candado anti-ruido: CERO minas hipotéticas; toda mina debe probarse con un campo, query, tipo, fixture o configuración presente en disco.
7. Si encuentras menos de 5 minas con evidencia real en el repo, entrega solo las reales; nunca rellenes.
8. Formato único por línea: [M#] archivo:línea (campo/símbolo) | Riesgo concreto | Prueba obligatoria (entrada hostil -> resultado observable).
9. Prohibido dictar cómo implementar la solución; describe solo qué debe sobrevivir o fallar de forma verificable.
10. Presupuesto: máximo 35 líneas totales, directo a la lista numerada, sin saludo, contexto repetido ni conclusiones.
```

---

## 2. Plantilla de 1 Hoja para Spec-of-2 (Módulos críticos / Greenfield)

Claude y Codex llenan esta plantilla **en paralelo y aislados** (~60–80 líneas máximo):

```markdown
# MICRO-SPEC: [Nombre del módulo / Ticket]
Motor: [Claude | Codex] | Rama base: [commit/rama]

## 1. Frontera del Problema
- **Qué resuelve:** [1-2 líneas]
- **Fuera de alcance explícito:** [Qué NO se toca ni se asume]

## 2. Contratos e Invariantes (anclados a código/esquema)
- **Entradas / Salidas reales:** [archivo:línea o endpoint/DTO/tabla]
- **Invariantes irrompibles:** [Máx. 5 reglas que nunca pueden quedar en estado inválido]

## 3. Datos Legados y Entradas Hostiles (evidencia en disco/BD)
- [archivo/tabla/fixture] -> [anomalía real: null, minúsculas, id ausente, formato viejo] -> [comportamiento exigido]

## 4. Concurrencia, Fallos Externos y Seguridad
- **Carreras / Idempotencia:** [doble clic, pestañas simultáneas, reintentos]
- **Timeouts / Degradación:** [dependencias externas, OCSP, red, fallbacks]
- **Sesión / PII / Entorno:** [aislamiento de cache/queryKey, limpieza al logout, TZ/ICU]

## 5. Matriz de Pruebas Obligatorias (sin prescribir implementación)
| ID | Escenario hostil / borde | Resultado observable exigido |
|----|--------------------------|------------------------------|
| T1 | ... | ... |
| T2 | ... | ... |

## 6. Ambigüedades Funcionales Bloqueantes (si existen)
- [Solo preguntas que el código/PKM no resuelve y requieren decisión antes de codificar]
```

### Regla de fusión para Kz (3 min, por unión)
1. **Unir, nunca promediar:** juntar secciones 3, 4 y 5 de ambos motores eliminando duplicados exactos.
2. **Resolver contradicciones contra el repo:** manda evidencia en disco/BD (o sube a §6 para decisión de Lalo).
3. **Podar prescripciones:** borrar cualquier sugerencia de clases, librerías o *cómo* codificar.

---

## 3. Métricas del Piloto (5 tickets contrato/legados + 1 módulo crítico)
1. Proporción de PRs de contrato/legados que cierran en **r1** (vs. r2–r4 base).
2. Minutos totales de ocupación del lock de Testcontainers en Pavilion por ticket.
3. Porcentaje de minas reales vs. ruido hipotético del Pre-Flight (umbral: >= 50%).
