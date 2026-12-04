# Prueba LLM local (Radeon) — medición de cuota Agy

| hora | Claude semanal | Claude 5h | modelo Kz | nota |
|---|---|---|---|---|
| 08:49 | 69.66% | 95.06% | Opus 5.5 Medium | antes del filtro |
| 09:03 | 69.66% | 95.06% | Opus 5.5 Low | baseline de la prueba; contadores de refresh idénticos a 08:49 (posible lectura en caché) |

Comparar: consumo por hora con filtro (Low) vs. sin filtro. Contar despertares: `grep -c . presence/local-triage.log` y cuántos fueron [ruido] (ahorrados).
| 12:27 | 31.10% | 17.95% | Opus 5.5 Low | −38.6 pts semanal en 3.4 h. Causa: sesión larga (contexto gordo recargado en cada despertar) + construcción del Tronco. Recomendado /new. |
