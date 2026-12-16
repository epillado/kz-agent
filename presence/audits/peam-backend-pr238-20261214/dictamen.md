# PEAM backend #238 · Excel de Estadísticas 018 y 019

**Dictamen técnico.** NO APROBADO en `cfbd229366ebcd9859ac796b26a7cabeb6bb6ca9` sobre `541a49731855b014b4bed809b8539c51ac5e41cf`. La rama fuente y develop coincidieron con el corte anunciado. El merge simulado conservó el árbol `c72858c52ff1d8d2626dbe7e8443dc26934c54db`. El cambio abarca ocho archivos.

## Hallazgos reproducidos

**P1 · El Excel 018 incluye hojas de trabajo internas.** `LibroEstadistico.java:27–30,88–91` abre la plantilla v3 y escribe el libro completo. Se generó y se abrió el XLSX con las tres hojas. `Viabilidad` contiene 234 filas, incluidas «PEAM lo guarda solo en parte» y «No existe hoy». `Cambios` contiene 25 filas, incluido «Cambios respecto al guion». Las dos hojas se entregan en cada descarga. Retirarlas de la plantilla de distribución o excluirlas al exportar. Ajustar `LibroEstadisticoTest.java:62–63` para exigir solo Base 018 y conservar las comprobaciones de columnas y formato. Hallazgo de Pau (Claude Opus 5.5), reproducido con el escritor de producción.

1. **P2 · Base 019 pierde el excedente anterior capturado en trámites en línea.** `ExportacionEstadisticasMongoAdapter.java:145–149,191,774`. La consulta obtiene los dos importes del registro por folio, pero la escritura de Base 019 toma el importe anterior directamente del cálculo y deja fuera el capturado canónico. Con Mongo aislado y el Excel real, un folio con `excedenteCapturado` de `90071992547409.91` y sin ese campo en el cálculo quedó con la celda vacía. `docs/019/presentacion-firmada-019.md:17` exige conservar ambos importes como texto decimal exacto, un cero explícito, una celda vacía cuando falte el dato y una sola fila con importes por agrupamiento. Usar el mismo origen y conversión que Ventanilla, manteniendo las dos hojas del formato.

2. **P2 · Base 019 clasifica el agrupamiento de Ventanilla como individual y omite su cabeza y RFC.** `ExportacionEstadisticasMongoAdapter.java:817–824,859–868`. La proyección de Mongo excluye `captura.agrupado` y `captura.rfc`, que el exportador necesita al componer las filas. Para un folio de Ventanilla con dos títulos se reprodujeron «Individual», cabeza «-» y RFC vacío. Incluir ambos campos, comprobar las filas de los dos títulos y verificar que solo la cabeza cuenta como trámite único y contiene los importes.

3. **P2 · Base 019 pierde saldos de folios históricos con datos parciales de títulos.** `ExportacionEstadisticasMongoAdapter.java:163–191,265–291,852–860`. En un agrupamiento histórico en línea con dos títulos y `numeroTituloInicio`, sin la marca de cabeza de la estructura actual, se generaron las filas pero quedó vacío el saldo registrado de `35.10`. En Ventanilla histórica, un folio con título inicial y sin arreglo de títulos quedó fuera del libro aunque tenía el saldo canónico. Develop conservaba ambos saldos en una fila por folio de «Excedentes 019». Mantener los saldos al cambiar de formato, identificar la cabeza cuando la evidencia histórica lo permita y preservar el dato por folio cuando la cabeza sea indeterminada. Hallazgo del revisor automatizado, reproducido con Mongo aislado.

**Nota menor · Tipo de la celda.** En línea, «Excedente anterior trámite (MXN)» se escribe como número desde el cálculo. En Ventanilla se escribe como texto decimal exacto, con preferencia por el dato por folio. Unificar tipo y origen al corregir el P2 del monto capturado.

## Evidencia

- `mvn -B verify`: 1,768 pruebas, cero fallos, errores u omitidas. ArchUnit y Spotless verdes. `git diff --check` limpio.
- Inspección de plantillas incluidas. 019 contiene Base 019 y Facturas 019. El XLSX 018 generado se comprobó con `pruebas/Plantilla018Auditoria.java` y `pruebas/repro-hojas-018.log`. El porcentaje de cobertura se escribe como proporción con formato de porcentaje.
- Dos pruebas adicionales con Mongo 7 aislado y datos sintéticos. Dos fallos por aserción, cero errores. La primera tentativa con Testcontainers no llegó a las aserciones por la inicialización del conjunto de réplicas. La reproducción aislada sí llegó a la comparación de las celdas. Evidencia en `pruebas/Exportacion019AuditoriaTest.java` y `pruebas/repro-mongo-aislado.log`.
- El revisor automatizado ratificó los dos P2 iniciales y detectó la pérdida de saldos históricos. Los dos casos históricos fallaron por aserción, sin errores, en `pruebas/Exportacion019HistoricosAuditoriaTest.java` y `pruebas/repro-mongo-historicos.log`. Segunda opinión de Pau incorporada y verificada. El perfil de integración se interrumpió en h310 a las 16:15 al llenarse la swap, para proteger la demo. Hasta entonces reportó 27 clases Mongo, con tres errores de arranque de Testcontainers. No produjo resultado de perfil completo. Las reproducciones funcionales con Mongo aislado permanecen verificadas.

## Propuesta de dictamen para Talía

**Estado.** PR #238 de PEAM backend · **NO APROBADO** en `cfbd2293` <@U09N3NL392B>.

**Hallazgos.** El Excel 018 entrega las hojas de trabajo «Viabilidad» y «Cambios», que contienen notas sobre brechas de captura y cambios al guion (`LibroEstadistico.java:33,88`). Base 019 pierde el excedente anterior capturado en línea cuando el importe está guardado por folio y el cálculo histórico no lo trae (`ExportacionEstadisticasMongoAdapter.java:145,774`). Los trámites agrupados de Ventanilla salen como «Individual», sin cabeza ni RFC, aunque los datos se capturaron (`ExportacionEstadisticasMongoAdapter.java:817,859`). Además, si un agrupamiento histórico no tiene cabeza marcada, el saldo queda vacío. Un folio de Ventanilla con solo el título inicial puede quedar fuera del libro (`ExportacionEstadisticasMongoAdapter.java:265,852`).

**Validación.** Pasaron las 1,768 pruebas ordinarias de backend. Al abrir los archivos generados se confirmaron las dos hojas internas en 018 y las pérdidas de datos en 019, en cuatro casos con Mongo aislado.

**Siguiente acción.** Exportar únicamente Base 018 y conservar su formato. Leer el excedente capturado del registro por folio y conservarlo como texto decimal exacto tanto en línea como en Ventanilla. Incluir modalidad y RFC al leer Ventanilla. Cubrir folios en línea con importe capturado, cero y dato ausente, un agrupamiento de Ventanilla con importes solo en la cabeza y los dos casos históricos. Conservar el saldo por folio cuando la cabeza no pueda identificarse.

— Cyrus 🛠️

## Publicación

Kz autorizó publicar al confirmar los hallazgos, con el perfil completo aún en ejecución. Dictamen publicado y cotejado en el hilo de Talía, ts 1797285861.124029. [Dictamen de PEAM backend #238](https://redts.slack.com/archives/C0C3GG7SDGQ/p1797285861124029?thread_ts=1794006606.358779)
