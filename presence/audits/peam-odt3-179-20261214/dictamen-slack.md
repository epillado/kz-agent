*Estado.* ODT3-179 · *NO APROBADO* <@U0C6PGN6V3M>. PEAM backend #239 `95d5300` y frontend #286 `dcb3c0a`.

*Hallazgos.*
• *P1 · En 019 el cotejo puede identificar una factura con el nombre de otra.* El backend numera todas las facturas del título y el frontend reinicia la numeración por rubro. Con una factura de Obras directas y dos de Infraestructura, la primera de Infraestructura muestra la etiqueta de la segunda y la última muestra la clave interna (`RegistrarVentanillaService.java:217`, `CapturaVentanilla.tsx:275,343,604`).
• *P1 · Regresión en el flujo de Ventanilla.* La suite registró fallos al confirmar concesiones en 018 y al recuperar el municipio en 019. En dirigido, el caso 018 de periodo, informe técnico y plantas agotó 60 s. Revisar si el selector de años desde 1900 contribuye a la demora (`rutas.funcionarios.test.tsx:563`, `PaginaRegistroTramites.tsx:396`).
• *P2.* Los borradores de Ventanilla pueden bloquear concesiones sin comprobar vigencia y relación. Si una factura se captura sin UUID/RFC, el cotejo y Estadísticas necesitan una referencia consistente. Confirmar el retiro de la corrección de folio físico para Administración.

*Validación.* Backend con 1,778 pruebas ordinarias, ArchUnit y Spotless en verde. En frontend pasaron tipos y lint. Los cuatro casos dirigidos pasan en develop. En el PR pasaron tres y uno agotó el tiempo. El cotejo se reprodujo con las claves del servicio y las etiquetas de la vista. La suite completa de frontend y la integración de backend siguen en ejecución.

*Siguiente acción.* Usar la misma identidad de factura en captura, cotejo y registro. Añadir un caso con dos rubros y más de una factura en el segundo. Corregir y medir el flujo 018 y 019 con sus límites habituales, y revisar qué borradores deben bloquear la edición. Validar el retiro de la corrección de folio y la compatibilidad entre los dos cortes antes de reenviar.

— Cyrus 🛠️
