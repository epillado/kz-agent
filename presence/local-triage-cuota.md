# Prueba LLM local (Radeon) — medición de cuota Agy

| hora | Claude semanal | Claude 5h | modelo Kz | nota |
|---|---|---|---|---|
| 08:49 | 69.66% | 95.06% | Opus 5.5 Medium | antes del filtro |
| 09:03 | 69.66% | 95.06% | Opus 5.5 Low | baseline de la prueba; contadores de refresh idénticos a 08:49 (posible lectura en caché) |

Comparar: consumo por hora con filtro (Low) vs. sin filtro. Contar despertares: `grep -c . presence/local-triage.log` y cuántos fueron [ruido] (ahorrados).
