# HM Funcionarios PR #19 · r3

**Dictamen.** NO APROBADO en `7c033b6ebef09e9d94275b84c40e54f9190df283` sobre `140924aa6595a89daad83dc5d52b1b5a941c441c`. El merge simulado coincide con el árbol del candidato. Bitbucket confirmó que el PR continúa abierto en el corte revisado.

## P1 de r2 cerrados

- El botón de turnar se sustituyó por el enlace al resumen de Dictaminar para el Dictaminador en estado En dictaminación. El resumen exige las autorizaciones y SCIAN antes de turnar.
- Las agrupaciones guardadas sin grupos se distinguen de una primera configuración por `actualizadaEn`. Al reabrir, se conservan las autorizaciones individuales y sus sectores asignados.

## P1 nuevo · Turnado con prevenciones inaccesibles

`RevisionDictamen.tsx:324–332` abre el resumen cuando llega `?turnar=1`, sin considerar el estado de carga de prevenciones. En la ruta real se simuló un error de la consulta. El diálogo no muestra el reintento, habilita el turnado tras completar SCIAN y elegir Aprobador y ejecuta, en secuencia, finalizar, guardar agrupaciones y turnar.

`PrevencionesService.java:184–198` y `JdbcPrevenciones.java:348–366` acreditan el efecto de finalizar sin borrador cuando existe una prevención respondida. Se solventa la prevención y se aceptan las respuestas pendientes. La interfaz debe impedir confirmar el turnado hasta cargar las prevenciones y mostrar el error y reintento antes de finalizar.

La prueba auxiliar `TurnadoPrevencionesNoCargadas.repro.tsx` comprueba el comportamiento defectuoso con puertos de prueba. Su resultado está en `repro-turnado-prevenciones.log`. La prueba no escribió datos de QA.

## Validación

La corrida aislada dio 420/420 en 38 archivos, con arquitectura, contrato y build verdes. Tipos y lint pasaron. El revisor canónico aislado repitió 420/420 y detectó el P1 de revisión. Las ejecuciones previas concurrentes dieron fallos de espera que también aparecieron en r2. La repetición aislada los superó sin modificar el corte ni los límites de las pruebas.

Las observaciones menores de Pau se incorporaron al dictamen. El revisor señaló además el vínculo de documentos de reemplazo por ID, el reporte de pasos confirmados después de un error, el refresco del destinatario, los nombres automáticos con sufijo y el conteo de campos opcionales. Se registraron en el log de auditoría.

## Publicación

Dictamen autorizado tras reproducir el P1 y cotejado en el hilo original de Giovanni, ts 1797289428.528909. [Dictamen HM #19 r3](https://redts.slack.com/archives/C09V48VNNCC/p1797289428528909?thread_ts=1795816615.906239)

Backend cotejado en develop: `02da1345d78533aea52342943a035e488f847501`.
