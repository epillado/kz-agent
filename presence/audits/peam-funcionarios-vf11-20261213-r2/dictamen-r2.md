# PEAM Funcionarios VF 1.1 r2

## Cortes

| Repositorio | Base develop verificada | Corte r2 |
| --- | --- | --- |
| Backend | `5c399af36424c3874ffd878db07df3a8bb091020` | `c54208b7f7574fe99ee7f412a771206b2ac5ecf0` |
| Frontend | `80a278d2513b6ad3749d65f0c32140dbcb8079cb` | `f96dfc600a29b76e16aa83f5acffe2f3f2cd97ea` |

Ambos bundles son acumulados desde su base develop. Se verificó cada bundle y se importó su HEAD a un repositorio que contenía la base requerida. El ensayo de integración con las puntas remotas devolvió el mismo árbol de cada corte. `git diff --check` pasó desde ambas bases.

## Cambios

- Ventanilla descarta la respuesta pendiente al cambiar RFC o salir de la bandeja. La prueba reprodujo el bloqueo del campo RFC en `dcc4597` y pasó en r2.
- La prueba Mongo del Monitor valida el orden por concesión y comprueba que las páginas de la lista reproducen el orden del Excel.
- La reversión de Mongo 7 permite crear el índice anterior cuando existen dos cuentas sin RFC. El procedimiento conserva cada documento BSON en custodia, lo reintegra por transacción y retiene el original ante colisiones. Véase `docs/acceso/reversion-cuentas-sin-rfc.md` en backend.
- El Administrador puede consultar historial, respuestas y adjuntos. El formulario y el POST de solicitud son exclusivos de DGM. La prueba HTTP confirma 403 para Administrador.

## Compuertas

- Backend `mvn -B verify -Pintegracion`. 2056 pruebas, incluidas 254 de Mongo de 38 clases. Cero fallos, errores o descartes. Spotless y empaquetado correctos. Surefire cerró el proceso por demora al finalizar después de registrar los resultados. Maven devolvió código 0.
- Frontend `npm run typecheck`, `npm run lint`, `npm run build` y 1999 pruebas en 224 archivos. Se ejecutaron 1960 pruebas fuera del archivo de rutas y 39 en el archivo de rutas aislado, con los plazos originales. La primera ejecución de rutas con Maven en paralelo registró tres fallos de tiempo y espera. La repetición aislada pasó íntegra.
- La utilidad de consola completó el inventario, la preparación y el reintegro en un replica set efímero de MongoDB 7.

Revisión independiente P0.28 de r2 pendiente con Samy. Promoción sujeta al dictamen y autorización de Kz.
