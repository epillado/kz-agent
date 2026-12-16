# PEAM 019 · Excedente por folio de trámite

## Qué cambia

- La presentación en línea y el registro en Ventanilla guardan un excedente por folio dentro de su transacción. Se conservan el importe capturado y el calculado, incluido cero. Una presentación posterior deja intacto el registro previo.
- Si el solicitante deja vacío el excedente anterior, el cálculo usa cero. El cálculo del artículo 62 conserva sus fórmulas y la presentación conserva la reserva de periodos.
- Monitor enlaza la información por folio. En detalle y en los Excel muestra capturado, calculado y ausencia de dato. Estadísticas conserva el reporte por trámite y retira la tarjeta de totales separados por origen. En un agrupamiento, la base analítica muestra el importe una vez en la fila de la cabeza.

## Por qué

La reunión de PEAM del 14 de diciembre acordó que el excedente pertenece al trámite concluido y que la DGM verifica manualmente el importe declarado. El índice anterior por título, ejercicio y origen podía impedir dos comprobaciones distintas del mismo título y ejercicio. El migrador usa el mismo folio en el expediente y su excedente.

## Qué revisar

- Backend `4934e5c91cc5ce849c345b533ac10774cda66f2e` sobre `e9b78a7064bef7fce4e2f8389f07f17d28f9ba74`.
- Frontend `175f7c81bbe41ef0ed1e9efb91e7b6c9ccccfdac` sobre `23f327a098333a4429a232ce3c37dc72694bcc63`.
- Confirmar que dos periodos disjuntos del mismo título generan folios distintos, los traslapes siguen protegidos y repetir un folio preserva los importes de la presentación previa. Validar cero, centavos exactos y reversión de la transacción ante un fallo posterior.
- Revisar agrupamiento, Ventanilla, datos históricos vinculados, ausencia de evidencia e importes de prueba, además de tipos, lint, compilación, formato, arquitectura e integración Mongo.

## Operación

- En el arranque con inicialización Mongo, el backend valida duplicados, completa `folio_tramite` con el `folio` asignado anteriormente, crea `ux_excedente_folio_tramite` y luego retira el índice anterior. Los folios históricos duplicados requieren conciliación antes de crear el índice. El índice protege los registros con folio y permite conservar los documentos históricos de control y los pendientes de asociar.
- Jorge confirmó la homologación P1/P2 y la selección de la firma acreditada más reciente ante folios DGM repetidos, con registro de descartes. El importe declarado entra como `excedenteCapturado` en Decimal128, incluido cero cuando exista, o como `excedenteAnterior` con `origenExcedente=CAPTURADO` en el cálculo. Los comandos confirmados están en MSI-MT.
- Propuesta para P0.28 de los dos cambios contra `develop`. [Coordinación del contrato](https://redts.slack.com/archives/C0C3GG7SDGQ/p1797274248543959?thread_ts=1796620512.100799).
