package mx.gob.se.peam.estadisticas.infrastructure.persistence;

import java.io.ByteArrayInputStream;
import java.util.ArrayList;
import java.util.List;
import org.apache.poi.ss.usermodel.DataFormatter;
import org.apache.poi.xssf.usermodel.XSSFWorkbook;

class Plantilla018Auditoria {
    public static void main(String[] args) throws Exception {
        byte[] xlsx;
        try (var escritor = new LibroEstadistico("018")) {
            escritor.hoja("Base 018", List.of());
            xlsx = escritor.generar();
        }
        try (var libro = new XSSFWorkbook(new ByteArrayInputStream(xlsx))) {
            List<String> nombres = new ArrayList<>();
            for (var hoja : libro) {
                nombres.add(hoja.getSheetName());
                System.out.printf("%s: %d filas%n", hoja.getSheetName(), hoja.getPhysicalNumberOfRows());
            }
            if (!nombres.equals(List.of("Base 018", "Viabilidad", "Cambios"))) {
                throw new AssertionError(nombres);
            }
            var formato = new DataFormatter();
            var textos = new ArrayList<String>();
            for (var hoja : libro) {
                if (hoja.getSheetName().equals("Base 018")) continue;
                for (var fila : hoja) {
                    for (var celda : fila) textos.add(formato.formatCellValue(celda));
                }
            }
            for (String texto : List.of("PEAM lo guarda solo en parte", "No existe hoy", "Cambios respecto al guion")) {
                var coincidencias = textos.stream().filter(s -> s.contains(texto)).count();
                System.out.printf("%s: %d coincidencias%n", texto, coincidencias);
                if (coincidencias == 0) throw new AssertionError(texto);
            }
        }
    }
}
