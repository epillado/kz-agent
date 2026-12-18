# HM Funcionarios · Precondición de versión para el VoBo

El cliente relee el expediente antes de enviar el VoBo. Si ve otra etapa u otra fecha de actualización, descarta la revisión de formatos y exige revisar el expediente vigente. El flujo le permite al Aprobador turnar sin VoBo y exige el VoBo del Preautorizador antes de su turnado.

El POST de VoBo recibe el identificador del trámite. La escritura distingue cambios de etapa y otros rechazos, pero no recibe la versión que revisó el funcionario. Una devolución, corrección y vuelta a la misma etapa entre el GET y el POST puede dejar que se registre el VoBo sobre una versión posterior.

Seguimiento para contrato y backend. Exponer una versión que cubra los datos usados para generar los formatos y comprobarla con la misma escritura de VoBo. Ante un desacuerdo, responder SOLICITUD_MODIFICADA y conservar el expediente sin cambios. La prueba de concurrencia debe recircular un expediente a la misma etapa y conservar los IDs de los formatos, además de cubrir el camino que registra el VoBo de la versión revisada.

Coordinación del 16/12/2026 a las 10:06 conservó el alcance de #27 en el frontend y pidió llevar la precondición como seguimiento separado.
