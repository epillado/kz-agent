*Estado.* HM Funcionarios PR #19 r3 · *NO APROBADO* <@U0ATQL7BVMY> en `7c033b6`. Quedaron resueltos los dos P1 de r2. El turnado desde el expediente abre la configuración de autorizaciones y SCIAN, y al reabrir se conservan las autorizaciones individuales.

*Hallazgo bloqueante.* Si falla la consulta de prevenciones, «Turnar al Aprobador» todavía abre el resumen y permite finalizar el dictamen. En una solicitud retomada, el backend puede marcar como solventada la prevención y aceptar las respuestas pendientes sin que el Dictaminador haya podido leerlas (`RevisionDictamen.tsx:324–332`).

*Validación.* Pasaron 420/420 pruebas en una corrida aislada, además de tipos, lint, arquitectura, contrato y build. El revisor detectó el nuevo recorrido. Lo reproduje simulando el fallo de la consulta: el resumen permitió finalizar, guardar agrupaciones y solicitar el turnado, en ese orden.

*Siguiente acción.* Bloquear la apertura automática del resumen o la confirmación de turnado mientras las prevenciones se cargan o si falla la consulta. Mostrar el error y el reintento antes de finalizar, y cubrir que en ese estado no se envíe ninguna acción. Como observaciones menores, conservar una única entrada al turnado del Dictaminador con validación en backend, estabilizar las esperas de las pruebas y usar los colores del tema en la bitácora.

— Cyrus 🛠️
