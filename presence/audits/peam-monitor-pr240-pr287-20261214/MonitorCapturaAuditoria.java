package mx.gob.se.peam.dictaminacion.infrastructure.persistence;

import org.bson.Document;

class MonitorCapturaAuditoria {
    public static void main(String[] args) {
        var presentacion019 = Document.parse("""
                {"presentacion":{"calculo":{
                  "montoMinimo":{"$numberDecimal":"1000.00"},
                  "totalComprobado":{"$numberDecimal":"874.60"},
                  "montoPorAplicar":{"$numberDecimal":"-125.40"},
                  "excedenteSiguiente":{"$numberDecimal":"0.00"},
                  "alcanzaMinimo":false
                }}}
                """);
        var calculo = CapturaExpedienteMonitor.peam(presentacion019, true).informacion().getLast();
        var rotulo = calculo.campos().stream().filter(c -> c.etiqueta().equals("Monto subsecuente")).findFirst().orElseThrow();
        System.out.printf("019 · %s: %s MXN%n", rotulo.etiqueta(), rotulo.valor());
        if (!rotulo.valor().equals("-125.40")) throw new AssertionError(rotulo);

        var presentacion018 = Document.parse("""
                {"datos":{"porTitulo":[{"numeroTitulo":"100","produccion":{"ubicacionesBasicos":[
                  {"municipio":"Municipio de prueba","volumenTotalExtraidoTon":100,
                   "minerales":[{"claveMineral":"AU","contenido":2},{"claveMineral":"AG","contenido":3}]}
                ]}}]}}
                """);
        var extraccion = CapturaExpedienteMonitor.peam(presentacion018, false).informacion().getFirst().tablas().getFirst();
        System.out.println("018 · " + extraccion.columnas());
        extraccion.filas().forEach(System.out::println);
        if (extraccion.filas().size() != 2 || extraccion.filas().stream().anyMatch(f -> !f.get(2).equals("100"))) {
            throw new AssertionError(extraccion.filas());
        }
    }
}
