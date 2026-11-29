# Slack #peam-minas-se (hilo 1795708032.603249) — Julio Alex Heras Mendoza (ts=1795713901.942749)

Solo alcancé a anotar algunos puntos y les comparto lo que pude recopilar. Si algún punto requiere alguna corrección o precisión, quedo atento.
*1. Facturas e importe total de la inversión*
• Los montos correspondientes a las facturas de inversión deberán ser capturados manualmente por el usuario.
• No se extraerán los importes de los archivos XML de las facturas.
• El importe total de la inversión será la suma de los montos capturados manualmente.
• No se realizará una validación o comparación entre los montos capturados por el usuario y los importes contenidos en las facturas.
*2. Valor de la facturación de la producción*
Considerar lo establecido en el apartado VI del formato oficial y colocar lo siguiente:
“_VI. Importe desglosado de la inversión efectuada, del valor de facturación o liquidación de la producción obtenida o indicación de la causa que motivó la suspensión temporal de las obras y trabajos.”_
• Los montos deberán capturarse manualmente en pesos mexicanos.
• El valor de la facturación o liquidación de la producción será proporcionado directamente por el usuario.
• No se extraerán ni se considerarán los importes contenidos en los archivos XML para realizar los cálculos.
*3. Modalidad de agrupamiento*
Cuando el trámite corresponda a un agrupamiento de títulos:
• La inversión deberá capturarse por cada título que forme parte del agrupamiento.
• La cuota fija se considerará una sola vez por agrupamiento.
• El importe total de la inversión será la suma de las inversiones capturadas para todos los títulos que integren el agrupamiento.
• El ejercicio correspondiente se solicitará una sola vez para todo el agrupamiento.
*4. Validación de facturas ante el SAT*
• El sistema consultará la cola de validación cada cinco segundos.
• El resultado de la validación ante el SAT quedará registrado en el expediente y estará disponible durante la revisión para la DGM.
• En caso de que falle la consulta ante el SAT, el sistema aplicará un mecanismo de reintentos.
*5. Zona horaria*
Para las operaciones y validaciones relacionadas con fechas, horarios y periodos del trámite, se deberá utilizar la zona horaria de la Ciudad de México.
