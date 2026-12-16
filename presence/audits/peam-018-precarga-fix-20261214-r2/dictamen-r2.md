# PEAM 018 · Precarga de Datos Generales r2

- Rama `fix/peam-018-precarga`. Base develop `80a278d2513b6ad3749d65f0c32140dbcb8079cb`, corte `a6a7fab3c68b4bed63db396f8e654728e229e2e3`.
- El adaptador HTTP conserva el correo autenticado para Concesionario. El portal lo usa si se continúa con captura manual tras una falla o si la precarga exitosa devuelve correo vacío. El asistente también funciona en montajes sin sesión.
- Las dos regresiones se ejecutan con el adaptador HTTP y `SesionProvider` reales, simulando la respuesta HTTP de sesión. Se comprobó el correo bloqueado, la ficha recuperada y el reintento previo al montaje del formulario.
- Suite completa de 1,996 pruebas en 224 archivos. Pasaron 37 de rutas y 1,959 de los otros 223 archivos. Incluye 26 de `Asistente018.test.tsx` y 15 de `Paso2Generales.test.tsx`. `typecheck`, `lint`, `build` y `git diff --check` pasaron.
- Integración limpia con el árbol de develop y con VF 1.1 frontend `f96dfc600a29b76e16aa83f5acffe2f3f2cd97ea`. Verificación e importación del bundle desde la base exacta completadas.
