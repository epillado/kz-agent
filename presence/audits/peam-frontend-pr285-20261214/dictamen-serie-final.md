# PR #285 · Ajustar título y navegación de Estadísticas

**Estado.** NO APROBADO para fusionar a `develop` mientras la compuerta determinista completa siga fallida. Dictamen técnico de Cyrus.

- Autor: Talía García. Origen `d11b97a8a48bd39b42f844fff33ae610c9da23f3` y destino `282c77424f9dbce333b6cd755eb921c6ad9a4e58`. Cuatro archivos, 67 inserciones y 42 eliminaciones. Simulación de merge sin conflictos y árbol `e834004fc722baaea2997c3fd9e9271b0bae92bd`, idéntico al candidato.
- Metadatos del PR cotejados con Bitbucket. No había otras aprobaciones registradas al cierre de la consulta de control.

## Compuerta determinista

| Prueba | Resultado |
| --- | --- |
| npm ci con Node 22.22.1 y npm 10.9.4 | Verde |
| TypeScript | Verde |
| ESLint y fronteras entre features | Verde |
| Build de producción | Verde, con avisos existentes de tamaño de chunks |
| Pruebas dirigidas de Estadísticas y rutas | 34/34 |
| Chromium con datos sintéticos del repositorio | Verde, 1440 px Revisor DGM y 390 px Administrador |
| Suite completa de Vitest | Fallida por timeouts de Ventanilla y una espera de interfaz en 018. Se detuvieron las corridas al constar los fallos. |

Pavilion, con un trabajador por corrida manual: reanudar Ventanilla excedió 5 s y el informe 018 excedió 25 s en `src/app/rutas.funcionarios.test.tsx`. En h310 también venció el caso de reanudación en la corrida completa. La ejecución del revisor oficial repitió esos tiempos bajo concurrencia y añadió el cotejo 019 y la espera del botón «Editar» en el caso de rehidratación 412 de `Paso2Generales.test.tsx`. Su resultado fue NO APROBADO por la compuerta fallida, sin atribuir los síntomas al cambio de navegación.

En h310, con los límites originales en ambas ramas, pasaron los dos casos iniciales de Ventanilla (2/2), el cotejo del 019 (1/1) y el archivo de rehidratación/contacto 018 (15/15). Ninguno de los síntomas se reprodujo en esos reintentos. Los tiempos y aserciones de las corridas completas quedan documentados como fallos, y los resultados aislados como pruebas dirigidas. La primera corrida manual se descartó al detectar que el revisor y las pruebas compartían dependencias. Se repitió la compuerta desde una instalación limpia en un worktree diferente. Los reintentos dirigidos se reportan por separado.

## Auditoría semántica

- `src/app/rutas.tsx:106` conserva el guard de Administrador/Revisor DGM y el layout institucional, y conserva `LayoutDgm` para Monitor, advertencias y bitácora. El índice de Estadísticas queda fuera de la tarjeta general. La matriz de `docs/04_especificaciones/acceso.md` coincide con las rutas y roles del PR.
- `PaginaEstadisticasDgm.tsx:94` coloca el regreso del selector debajo de las dos tarjetas. La redirección usa el destino inicial ya definido por sesión. Chromium comprobó Revisor DGM → `/dgm/expedientes` y Administrador → `/admin/usuarios`.
- `PaginaEstadisticasDgm.tsx:522` regresa de cada detalle 018/019 al selector. La descarga Excel sigue en el encabezado y los servicios, filtros y contratos de indicadores se mantienen. Se contrastaron las especificaciones 018/019, la nota arquitectónica y los adaptadores de develop.
- A 390 px la cabecera institucional alcanza 401 px en ambos cortes, con los mismos elementos y coordenadas. El contenido modificado quedó dentro de su contenedor. Es un comportamiento preexistente y no bloquea este PR.

## Propuesta para el hilo de Talía

**Estado.** PR #285 retenido en `d11b97a` hasta que la suite completa cierre en verde.

**Hallazgos.** El cambio de Estadísticas conserva los permisos y cumple los recorridos del título y los tres regresos. La suite completa registró un timeout al reanudar un borrador de Ventanilla, fuera del recorrido de Estadísticas.

**Validación.** Tipos, lint, build, 34 pruebas dirigidas de Estadísticas y recorrido en Chromium de escritorio y móvil en verde. Los casos de Ventanilla se comprobaron por separado en el corte base y en el PR.

**Siguiente acción.** Confirmar una corrida completa limpia antes de integrar. El resultado dirigido acota el fallo y la compuerta completa sigue retenida.

## Reintento completo en h310

Ejecución con un trabajador, instalación limpia, Node 22.22.1, Vitest 3.2.7 y límites originales. SHA d11b97a8a48bd39b42f844fff33ae610c9da23f3, contra develop 282c77424f9dbce333b6cd755eb921c6ad9a4e58. Terminó a las 14:18:30 CST con salida 1. Pasaron 1,938 de 1,939 pruebas y 218 de 219 archivos. La única falla fue «guarda el avance de Ventanilla en la bandeja común y lo reanuda con el mismo folio», en `src/app/rutas.funcionarios.test.tsx`. Reportó el timeout de 5,000 ms al cabo de 5,098 ms. La prueba nueva de navegación y el informe técnico del 018 pasaron.

Al correr el archivo de Funcionarios aislado en Pavilion, develop pasó 39/39. En el PR, reanudar el borrador pasó en 3,543 ms pero el caso del informe técnico 018 excedió su límite. En h310, ambos pasaron por separado sobre los dos cortes. El reintento completo mantiene el dictamen retenido por la compuerta.
