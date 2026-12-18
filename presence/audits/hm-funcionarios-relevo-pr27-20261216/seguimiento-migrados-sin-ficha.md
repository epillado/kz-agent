# HM Funcionarios · Expedientes migrados sin ficha del solicitante

En backend develop 1570e786b60376b323f5900d00f5652fa2339a78, los productos apuntan a la fila de tramite. Pueden existir aunque falte expediente_solicitante. Al siguiente turnado, el flujo puede asignar el primer oficio de un trámite migrado. La lista de autorizaciones se arma con el oficio y los productos. La descarga del PDF exige la ficha del solicitante y devuelve DOCUMENTO_NO_ENCONTRADO si falta. Una corrección ordinaria lee y actualiza la ficha existente, por lo que esa vía no recupera una fila ausente.

Impacto. Un expediente dentro de esa cohorte puede avanzar de Aprobación a Preautorización y quedar con oficio y lista de formatos sin PDFs generables. El VoBo de Preautorización sigue siendo obligatorio. Se comprobó que el estado es posible en el modelo. La cantidad de casos reales aún está pendiente.

Seguimiento de backend después de la entrega del 16/12/2026 a las 17:00. Contar primero en QA y en el origen los expedientes sin ficha del solicitante. Distinguir etapas activas y finales y cruzar la presencia de oficio y productos para medir qué casos afectan el turnado. Usar el resultado para decidir si procede recuperar la ficha del origen o definir una señal contractual para el flujo legado. Verificar que la generación de formatos vuelve a funcionar y que el proceso normal de revisión conserva el VoBo exigido.

La decisión P0.44 de las 10:27 conservó el alcance de #27 en FE. El PDF no generable presenta un mensaje de atención y el 404 de una solicitud que salió de la bandeja cierra el diálogo y actualiza el expediente. La versión requerida al registrar el VoBo tiene su propio seguimiento en seguimiento-vo-bo-version.md.
