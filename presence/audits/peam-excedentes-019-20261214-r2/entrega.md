# Excedentes 019 · Entrega para revisión independiente

## Cambios

El backend guarda el excedente por `folio_tramite`, con captura libre y sin arrastre automático. La presentación congela el registro por folio. Monitor y Estadísticas muestran el importe en el trámite asociado. La revisión r2 incorpora las proyecciones faltantes para que listado, detalle y Excel recuperen el importe capturado de Ventanilla aunque el registro histórico de excedentes carezca del campo `excedenteCapturado`.

## Cortes

- Backend `7004d3e852e5586339a7d926fcbb1e7e494f45ff`, sobre `e9b78a7064bef7fce4e2f8389f07f17d28f9ba74`. [Bundle del backend](back.bundle).
- Frontend `175f7c81bbe41ef0ed1e9efb91e7b6c9ccccfdac`, sobre `23f327a098333a4429a232ce3c37dc72694bcc63`. [Propuesta y bundle del portal](../peam-excedentes-019-20261214/propuesta-pr.md).

## Verificación

- Backend, `mvn -B verify` con 1,798 pruebas, ArchUnit y Spotless. En Mongo 7 pasaron las 19 pruebas dirigidas de Monitor, Excel y registro de excedentes. El caso de paridad valida cero capturado en las tres lecturas del mismo folio. El perfil completo con Mongo se ejecuta en h310.
- Frontend, 1,998 pruebas en 224 archivos con un trabajador en h310, más tipos, lint y build. En Pavilion hubo tiempos de espera en la primera ejecución, incluida una prueba de Ventanilla reproducida en la base. La corrida completa de h310 pasó las 39 pruebas de rutas de Funcionarios.
- La primera ejecución integral Mongo de r1 se interrumpió por timeout de arranque de Testcontainers en h310. La prueba dirigida Mongo de r2 y la verificación general del backend se completaron.

## Operación en QA

Programar la pausa de escritores antes de validar los folios y retrocargar el índice. Cotejar el nuevo índice único con Jorge y retomar escrituras una vez verificado el humo. Si se revierte el backend en esa ventana, recuperar el índice anterior antes de reactivar la aplicación. La Memoria Técnica MSI-MT recoge los comandos de simulación y carga confirmados por Jorge. [Contrato en el hilo Migrador PEAM](https://redts.slack.com/archives/C0C3GG7SDGQ/p1797274248543959?thread_ts=1796620512.100799).
