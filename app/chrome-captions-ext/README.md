# Casa Z — Extensión de subtítulos en vivo (Teams / Meet)

Captura los subtítulos en vivo de **Microsoft Teams** (`teams.microsoft.com`, `teams.live.com`) y **Google Meet** (`meet.google.com`) con el nombre exacto de quien habla y los envía al servidor local de Casa Z (`http://127.0.0.1:7777/api/captions`).

## Instalación en Chrome (1 vez, 20 segundos)
1. Abrir `chrome://extensions`
2. Activar **Modo de desarrollador** (esquina superior derecha)
3. Clic en **Cargar descomprimida** (*Load unpacked*) y seleccionar:
   `/home/lalo/kz/app/chrome-captions-ext`

## Uso en reunión
1. Pulsar **📞 En llamada** en Casa Z (abre la sesión de reunión).
2. Activar **Subtítulos** en Teams o Google Meet.
3. Pulsar **⏺️ Grabar** cuando quieras grabar una parte (puedes detener y volver a grabar cuantas partes necesites).
4. Al terminar la junta, desactivar **📞 En llamada** (genera `paquete_factual.md` automáticamente).
