# PEAM Monitor · Backend #240 y frontend #287

**Dictamen técnico.** NO APROBADO por la compuerta de frontend. Backend `a73364cdf3e155489ae41268b6afd567d1e0c4f7` sobre `541a49731855b014b4bed809b8539c51ac5e41cf`. Frontend `cbf6f0de98296c785c563736c8b7508c9df52ec6` sobre `512e3c254218553179a95708c9887c17951a1a8c`. El árbol de cada candidato coincide con su merge simulado. No se identificó un P0 o P1 funcional del Monitor.

## Validación

- Backend `mvn -B verify`: 1,769/1,769, ArchUnit y Spotless verdes. Revisor canónico ejecutado. Perfil Mongo pendiente por la protección de h310 para la demo.
- Frontend: instalación congelada, tipos y lint verdes. Suite completa 1,924/1,938 en 219 archivos, con 14 fallos en pruebas fuera de los módulos cambiados. Pasaron 17/17 del Monitor y 7/7 del adaptador en esa corrida. El timeout de filtros del dirigido pasó al repetirlo por separado, tanto en el candidato como en develop. El revisor canónico también registró timeouts de Asistente019. El build de frontend quedó después de la compuerta fallida.
- Segunda opinión de Pau incorporada. La representación de los importes de excedente por folio en Monitor se conserva. Los siguientes dos defectos corresponden a la captura que el detalle agrega.

## Observaciones verificadas

- **P2 · Etiqueta incorrecta del faltante del 019.** `CapturaExpedienteMonitor.java:225–226` presenta `montoPorAplicar` como «Monto subsecuente». El detalle muestra −125.40 MXN para un cálculo cuyo excedente siguiente es 0.00. Identificar el faltante por separado y usar el excedente siguiente cuando se exprese el saldo.
- **P2 · Volumen de extracción repetido en el detalle 018.** `CapturaExpedienteMonitor.java:245–251` imprime el total de la ubicación en cada mineral. Se reprodujo una ubicación de 100 t con dos minerales y dos filas de 100 t. Mostrar el volumen a nivel de ubicación y conservar el contenido por mineral.
- **P2 · Coherencia con el acuse y con cambios posteriores.** El revisor identificó la fecha de presentación convertida a UTC, resultado SAT congelado aunque cambie el documento, producción, destinos y plantas que pueden sobrevivir en datos inactivos, correo principal omitido y CFDI por destino no proyectado para Ventanilla. Cotejar contra los datos que usa el acuse, la fuente actual del SAT y los contratos de Ventanilla.
- **P2 · Estado, historial y compatibilidad.** El frontend llama «Concluido» a PRESENTADO, el resumen de aclaración recorta a 180 caracteres, y la agregación dejó de excluir el origen de migración al indicar aclaraciones. El cliente retiró la descarga Excel del Monitor mientras el endpoint y la especificación del 019 todavía la describen. Alinear el contrato y conservar los estados distinguibles.

## Propuesta de cuatro bloques

**Estado.** Backend #240 y frontend #287 · **NO APROBADO** al corte revisado, por la suite completa de frontend.

**Hallazgos.** El detalle 019 etiqueta un faltante como monto subsecuente, y el detalle 018 repite el volumen de una ubicación por cada mineral. Quedan ajustes en estados, historial y fidelidad de la captura proyectada.

**Validación.** Backend 1,769/1,769. Tipos y lint de frontend verdes, Monitor y adaptador 24/24 en la corrida completa. La suite general dio 1,924/1,938: 14 fallos fuera de los archivos del cambio. El revisor reprodujo timeouts en Asistente019. Los dos problemas del detalle se reprodujeron con el código de la rama.

**Siguiente acción.** Corregir las etiquetas y el nivel de agregación en 018/019, verificar los datos contra el acuse y repetir la compuerta de frontend en condiciones controladas. Confirmar el alcance de la descarga Excel del Monitor.

## Publicación

Kz autorizó comunicar el resultado, con los datos de Monitor y backend verificados y los timeouts fuera del cambio. Se publicó y cotejó el dictamen a Talía en el hilo original, ts 1797288949.901969. [Dictamen Monitor #240/#287](https://redts.slack.com/archives/C0C3GG7SDGQ/p1797288949901969?thread_ts=1794006606.358779)
