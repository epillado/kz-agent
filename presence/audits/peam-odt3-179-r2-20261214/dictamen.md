# ODT3-179 r2 · PEAM backend #239 y frontend #286

**Dictamen.** NO APROBADO. Backend `ae43baad450bb67f5d2cb3002a597da055e27527` y frontend `deaf239d4491f0fa10b1256ccb2cdb9e9ee63a18`. Los árboles de ambos candidatos coinciden con el merge simulado sobre develop.

- El cotejo 019 quedó corregido. El frontend usa la misma numeración para generar el payload y las etiquetas. Una factura en Obras directas y dos en Infraestructura conservaron las seis claves PDF/XML y sus etiquetas. `verificar-cotejo-r2.cjs` cruza el código frontend con la salida del servicio backend, cuyo método de cotejo no cambia en r2. Pau confirmó el cierre.
- Backend 1,780/1,781. `LibroAnaliticoTest.java:61` exige las 11 columnas de Facturas 019 v3. La nueva «Referencia de cotejo Ventanilla» produce la columna 12. La falla se reprodujo en la ejecución dirigida. Mantener las filas de Ventanilla dentro de las 11 columnas oficiales o acordar un cambio de formato antes de modificar el contrato. El merge simulado con #238 confirma un conflicto en `ExportacionEstadisticasMongoAdapter.java`.
- Frontend tipos y lint verdes. El dirigido de Ventanilla quedó en 46/50. El cotejo 019 agotó 25 segundos, el cambio de RFC no encontró «Reanudar» y dos casos 018 no encontraron «Confirmar concesiones». El selector nativo sustituye al menú, pero las cuatro pruebas aún impiden pasar esta compuerta.
- El filtro de borradores valida ahora el RFC, la relación con el titular y la vigencia del título durante el ejercicio. Todavía no considera la antigüedad del borrador. El PATCH de corrección del folio físico sigue retirado, como en r1. El r2 crea una referencia de cotejo incluso para facturas sin UUID cuando constan las dos marcas, con compatibilidad con las marcas anteriores.

Kz autorizó publicar el dictamen r2 al confirmar las dos compuertas rojas. Publicación cotejada a Julio, ts 1797288501.715099. [Dictamen r2](https://redts.slack.com/archives/C0C3GG7SDGQ/p1797288501715099?thread_ts=1794006606.358779)
