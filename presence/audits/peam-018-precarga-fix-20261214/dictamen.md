# PEAM 018 · Precarga de Datos Generales

- Rama `fix/peam-018-precarga`, base develop `80a278d2513b6ad3749d65f0c32140dbcb8079cb`.
- Corte `34a6f8dceb5ca35b921bb9ca1fa3fb204c424c99`.
- Cuando falla la precarga, el asistente ofrece reintento o captura manual. La captura manual conserva el correo autenticado y el reintento carga la ficha antes de montar el formulario. Si el servidor devuelve correo vacío, se usa el de sesión.
- Pasaron 70 pruebas en tres archivos, incluidos precarga exitosa, captura manual con correo bloqueado, reintento que recupera CURP y contacto, y regresiones de apertura de borradores y clave de caché por sesión. `npm run typecheck`, `npm run lint`, `npm run build` y `git diff --check` pasaron.
- La primera ejecución descubrió que dos pruebas aisladas montaban el asistente sin proveedor de sesión. Se adecuaron al montaje real y ambas pasaron. `npm ci` reportó 15 alertas de auditoría en las dependencias instaladas con el lockfile existente.
- El bundle se verificó e importó desde su base. Revisión P0.28 pendiente.
