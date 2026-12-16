# TLC-G2 · Preflight de entrega a la SE · 14/12/2026

Josué dio el visto bueno en #tlc-g2-se, ts 1797277230.906329. Pidió la versión que atiende el informe y confirmó que la SE no facilitó una URL HTTPS para RUPA. Estado de publicación: pendiente de autorización de Lalo.

| Repositorio | Staging verificado en QA | Develop consultado | Árbol común |
| --- | --- | --- | --- |
| Backend | 70e00147c5a0c7d72fc45d7534dc5aea1e798277 | 22fa306449d59b9c9bf72b2159d52f3574a67bc8 | 1726de65440999d229f731c4d78c1f84bb1cf579 |
| Frontend | 6b0ece1cbcb42f6efec13382499c6cbfdd391816 | e6d4ad452feca2df10e4068417a3b9730af4c22e | ba5054f81de3460c1904b9a97ab12e1d0d111fa4 |

El registro del 12/12 confirma humo de QA 21/21, 17 PDF históricos intactos, 419 pruebas de integración backend y 374/374 del portal. El cambio de contraseña de cuentas migradas requiere los dos componentes en el mismo corte de despliegue.

## Destino e historial

- GitLab SE, proyectos `tlcg2/backend.git` y `tlcg2/frontend.git`, rama `delivery/staging`.
- Últimas puntas históricas confirmadas, del 08/12: backend `702137ee67a79c963dbecb96d471e3e84aee0c9e`, frontend `f7035f61826fc96f615b4774b72ddea77d8af6f3`. El informe de la SE citó esos cortes.
- Los dos `ls-remote` al endpoint de GitLab SE desde la ruta de QA llegaron al servidor pero fallaron la validación del certificado. El servidor presenta un certificado autofirmado con el IP como SAN. Falta validar su CA o huella por la vía autorizada y leer las puntas con el acceso de Kz antes de identificar cambios nuevos de la SE.
- Con puntas actuales verificadas y el árbol filtro cotejado, preparar un solo commit incremental limpio por repositorio sobre la punta vigente. Examinar el diff respecto de cada punta y conservar los cambios de la SE. Push fast-forward ordinario en la rama de entrega.

## Configuración de RUPA

- `application.yml` y `RupaProperties` exigen HTTPS por defecto. El corte de Bitbucket conserva como valor de endpoint la URL HTTP publicada en el WSDL.
- El `docker-compose.yml` enviado a QA ya fija `TLCG2_RUPA_EXIGIR_HTTPS: "false"`, al igual que el perfil local. El compose de QA lo verificó con la llamada RUPA de prueba que llegó al servicio y recibió respuesta vacía. En un despliegue de la SE que use su propio compose, debe revisarse su configuración efectiva para que coincida con la decisión documentada de la SE. Con HTTP y la bandera por defecto, el backend detiene el arranque.
- Mantener el código y la configuración de QA como referencia. La SE/DGTI debe aplicar y comprobar en su entorno los roles `tlcg2_app` y `tlcg2_migra`, y las cabeceras y límites de Nginx.

## Higiene del árbol

El staging crudo incluye instrucciones de agentes, scripts de revisión interna, referencias en ambos README, documentación MSI y dos documentos internos del migrador. Deben filtrarse en el árbol de entrega, con remoción de referencias a archivos retirados y un commit sin trailers de coautoría. Se conserva el código fuente del migrador, sin JAR. No se encontraron menciones a los agentes de Formación en el código de aplicación. Las referencias institucionales al interlocutor de la SE en la línea histórica de Liquibase se conservan para respetar el identificador y la ruta de migración instalada.

Preparé y comprobé el filtro como proyección local de los árboles de QA, sin commit de entrega. Árbol provisional backend `aeb34306ccd9c1c89fb7d63f4687445e8050d396` y frontend `64f25f8461e3fb7e8920bb8fc5ddcd4b595dfb92`. El filtro solo cambia documentación y herramientas de revisión interna. Las fuentes, el migrador, las dependencias y el despliegue conservan los blobs de QA. La proyección no sustituye el cotejo con las puntas actuales de GitLab SE.
