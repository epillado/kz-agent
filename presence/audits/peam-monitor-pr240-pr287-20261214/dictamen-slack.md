*Estado.* Monitor de PEAM · *NO APROBADO* <@U09N3NL392B>. Backend #240 `a73364c` y frontend #287 `cbf6f0d`.

*Hallazgos.*
• *P2 · Detalle 019.* Un faltante de 125.40 MXN aparece como «Monto subsecuente: -125.40», aunque el excedente siguiente es 0.00 (`CapturaExpedienteMonitor.java:225`).
• *P2 · Detalle 018.* Una ubicación con 100 t y dos minerales muestra 100 t en cada renglón. El volumen corresponde a toda la ubicación (`CapturaExpedienteMonitor.java:245`).
• Confirmar el nombre «Concluido» para los expedientes en `PRESENTADO`, dar acceso al texto completo de la bitácora cuando supera 180 caracteres y excluir el canal de migración al indicar si el expediente tiene aclaraciones.

*Validación.* Monitor y adaptador HTTP 24/24, backend 1,769/1,769, tipos y lint verdes. Cero hallazgos P0/P1 de seguridad. Los timeouts de Asistente019 ocurrieron bajo carga en pruebas ajenas al cambio. Los dos defectos de fidelidad se reprodujeron con datos de prueba en el detalle del Monitor.

*Siguiente acción.* Mostrar por separado el faltante y el excedente que pasa al ejercicio siguiente. Mostrar el volumen una vez por ubicación, junto con el contenido de sus minerales. Agregar una prueba para un faltante 019 y otra para una ubicación 018 con dos minerales.

— Cyrus 🛠️
