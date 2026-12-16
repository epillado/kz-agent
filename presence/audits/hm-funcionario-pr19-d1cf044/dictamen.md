# HM Funcionarios PR #19 · Revisión r2

**Estado.** NO APROBADO en `d1cf0447c29872d32794ebb2daaf41a6b902f59a`, base `140924aa6595a89daad83dc5d52b1b5a941c441c`. La revisión canónica encontró dos caminos bloqueantes al comprobar el flujo completo. La autorización de promoción condicionada a un resultado sin bloqueantes queda pendiente.

## Evidencia

- La revisión canónica y la ejecución propia dieron 412/412 pruebas en 37 archivos, tipos, lint, arquitectura, contrato y build verdes. La consulta de Bitbucket no mostró un estado publicado de CI para ese SHA. Rama fuente y destino se cotejaron con la API.
- El delta de r2 de 8 archivos cierra los dos síntomas reportados en r1, dentro de su recorrido directo. El motivo aparece cuando se obtiene la bitácora y se recupera el enlace al expediente. El controlador del resumen valida la misma edición que persiste antes de finalizar. La integridad excluye una prevención heredada sobre documento sustituido.
- Al comparar el PR completo contra develop se verificaron 22 archivos, +1172/−501. El merge simulado es limpio, árbol `6eead7fb19ee3e8c0a7bc14b35a546539c26d7f5`. El contrato se cotejó contra el backend Java `02da1345d78533aea52342943a035e488f847501` y la nota RF-028 del Playbook.

## Bloqueantes

1. **P1 · Turnado por el expediente sin configuración de autorizaciones.** `DictamenView.tsx:127` recupera un enlace correcto para consultar el motivo. Desde la vista de expediente, `PanelAcciones.tsx:33` y `PanelAcciones.tsx:72` todavía ofrecen el turnado directo, y `ExpedienteView.tsx:182` confirma que esa acción se envía sin pasar por el resumen. En el backend, `TransicionesExpedienteService.java:49` y `SeguimientoExpediente.java:96` controlan las prevenciones pendientes, pero la presencia de clasificación SCIAN no forma parte de la transición. El mismo trámite puede llegar a aprobación sin la configuración obligatoria que exige la pantalla nueva. Encauzar el turnado del Dictaminador al resumen desde cualquier entrada y cubrirlo con una prueba de navegación. Alinear el contrato del backend si la obligatoriedad debe cumplirse desde todos los clientes.
2. **P1 · Se reagrupan autorizaciones individuales previamente guardadas.** `autorizaciones.ts:39` trata toda respuesta con `agrupaciones: []` como configuración nueva, aunque tenga `actualizadaEn` y cada producto llegue con `agrupacionId: null`. Repro ejecutada con los módulos del corte: dos productos con autorización individual persistida se convierten, al reabrir, en un grupo «Mesa, Silla». Si el usuario vuelve a turnar, guarda un agrupamiento diferente del que eligió. El API expone `actualizadaEn` incluso cuando no hay grupo, como se verifica en `ProductosOficioService.java:109` y `JdbcProductosOficio.java:88`. Distinguir la primera configuración de un guardado previo sin grupos y mantener una autorización por producto en el segundo caso.

## Otros hallazgos de la revisión canónica

- **P2 · Destinatario inactivo.** `ResumenDictamen.tsx:115` muestra el rechazo de un Aprobador que dejó de estar activo, pero no recupera el catálogo actualizado. El expediente ya tiene un patrón de refresco en `ExpedienteView.tsx:209`. Actualizar el selector y limpiar la selección obsoleta conservando lo capturado.
- **P2 · Motivo todavía en carga o en error.** `DictamenView.tsx:96` exige que la bitácora esté lista y que el trámite siga con observaciones para mostrar el motivo. El enlace conserva el acceso al dato, pero la vista no informa la carga ni ofrece reintento junto al botón Retomar. Si el usuario retoma antes de que llegue la bitácora, el cambio de estado oculta el motivo del dictamen. Mostrar el estado de lectura y conservar el último motivo al retomar.
- **P2 · El total de integridad puede incluir campos que la vista oculta.** `RevisionDictamen.tsx:87` toma el conjunto de destinos de la especificación, mientras `RevisionDictamen.tsx:421` omite campos opcionales sin contenido ni prevención. Cotejar el total con el mismo filtro de presentación. El cambio de r2 sí corrige la suma de prevenciones sobre documentos sustituidos.
- **Menor · Espacio al truncar un nombre automático.** Reproducción ejecutada en `repro-truncado.log`. En `autorizaciones.ts:119` y `:149` la reserva usa la clave sin recortar. Un nombre de 200 caracteres que termina en espacio puede verse válido y coincidir tras el recorte con otro de 199 caracteres. `validarEdicion` detiene el clic antes de mutar. Unificar recorte y reserva del sufijo.

## Propuesta de cuatro bloques para Giovanni

**Estado.** NO APROBADO en `d1cf044`. Pasaron las compuertas locales y quedaron dos bloqueantes del recorrido completo.

**Hallazgos.** Desde el expediente se puede turnar al Aprobador sin pasar por la configuración SCIAN. Al reabrir una solicitud que ya guardó autorizaciones individuales, el resumen las junta en una agrupación. Quedan además el refresco del selector de Aprobador, el estado de carga del motivo y la consistencia del contador. El caso del espacio al truncar un nombre queda frenado por la validación antes de finalizar.

**Validación.** 412/412 en Vitest, tipos, lint, arquitectura, contrato y build. Se contrastó la transición y la persistencia con el backend. Se reprodujo la reapertura de dos autorizaciones individuales convertidas en una agrupación.

**Siguiente acción.** Llevar todo turnado del Dictaminador al resumen, mantener las autorizaciones individuales ya guardadas y cubrir ambos casos. Revisar los tres casos de interfaz antes de un nuevo dictamen.
