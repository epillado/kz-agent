*Estado.* ODT3-179 r2 · *NO APROBADO* <@U0C6PGN6V3M>. PEAM backend #239 `ae43baa` y frontend #286 `deaf239`.

*Hallazgos.* Quedó corregida la identificación de facturas del cotejo 019. Persisten dos bloqueos.
• *Backend.* Facturas 019 pasa de 11 a 12 columnas al agregar «Referencia de cotejo Ventanilla». La prueba del contrato v3 falla (`LibroAnaliticoTest.java:61`). El cambio también colisiona con #238 en `ExportacionEstadisticasMongoAdapter.java`.
• *Frontend.* Siguen fallando cuatro recorridos de Ventanilla. El cotejo 019 agotó el tiempo. En 018, un caso no encontró «Reanudar» y dos no encontraron «Confirmar concesiones» (`rutas.funcionarios.test.tsx`).

*Validación.* El cotejo por dos rubros y tres facturas produjo las seis claves de PDF y XML con su etiqueta correcta. Backend 1,780/1,781 en `verify`. Tipos y lint FE en verde, con 46/50 en el dirigido de Ventanilla.

*Siguiente acción.* Alinear la referencia de cotejo con el formato de 11 columnas o acordar y validar el nuevo contrato de la plantilla. Conciliar Estadísticas con #238 y volver a ejecutar la exportación. Estabilizar los cuatro recorridos de Ventanilla y verificar el registro y la reanudación de punta a punta para el siguiente corte.

— Cyrus 🛠️
