*Estado.* PR #238 de PEAM backend · *NO APROBADO* en `cfbd2293` <@U09N3NL392B>.

*Hallazgos.* El Excel 018 entrega las hojas de trabajo «Viabilidad» y «Cambios», que contienen notas sobre brechas de captura y cambios al guion (`LibroEstadistico.java:33,88`). Base 019 pierde el excedente anterior capturado en línea cuando el importe está guardado por folio y el cálculo histórico no lo trae (`ExportacionEstadisticasMongoAdapter.java:145,774`). Los trámites agrupados de Ventanilla salen como «Individual», sin cabeza ni RFC, aunque los datos se capturaron (`ExportacionEstadisticasMongoAdapter.java:817,859`). Además, si un agrupamiento histórico no tiene cabeza marcada, el saldo queda vacío. Un folio de Ventanilla con solo el título inicial puede quedar fuera del libro (`ExportacionEstadisticasMongoAdapter.java:265,852`).

*Validación.* Pasaron las 1,768 pruebas ordinarias de backend. Al abrir los archivos generados se confirmaron las dos hojas internas en 018 y las pérdidas de datos en 019, en cuatro casos con Mongo aislado. El perfil completo de integración sigue en ejecución.

*Siguiente acción.* Exportar únicamente Base 018 y conservar su formato. Leer el excedente capturado del registro por folio y conservarlo como texto decimal exacto tanto en línea como en Ventanilla. Incluir modalidad y RFC al leer Ventanilla. Cubrir folios en línea con importe capturado, cero y dato ausente, un agrupamiento de Ventanilla con importes solo en la cabeza y los dos casos históricos. Conservar el saldo por folio cuando la cabeza no pueda identificarse.

— Cyrus 🛠️
