package mx.gob.se.peam.estadisticas.infrastructure.persistence;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.mockito.Mockito.mock;

import com.mongodb.client.MongoClient;
import com.mongodb.client.MongoClients;
import java.io.ByteArrayInputStream;
import java.math.BigDecimal;
import java.util.List;
import mx.gob.se.peam.catalogo.application.port.in.ConsultarGeografiaUseCase;
import mx.gob.se.peam.catalogo.application.port.in.ConsultarSustanciasUseCase;
import mx.gob.se.peam.common.domain.RangoEjercicios;
import org.apache.poi.xssf.usermodel.XSSFWorkbook;
import org.bson.Document;
import org.bson.types.Decimal128;
import org.junit.jupiter.api.AfterAll;
import org.junit.jupiter.api.Test;
import org.springframework.data.mongodb.core.MongoTemplate;

class Exportacion019HistoricosAuditoriaTest {

    private static final String URI = System.getenv("CYRUS_PR238_MONGO_LOCAL");
    private static final MongoClient CLIENTE = MongoClients.create(URI);
    private static final MongoTemplate MONGO = new MongoTemplate(CLIENTE, "auditoria_238");
    private static final RangoEjercicios RANGO = new RangoEjercicios(2020, 2020);
    private final ExportacionEstadisticasMongoAdapter exportacion = new ExportacionEstadisticasMongoAdapter(
            MONGO, mock(ConsultarSustanciasUseCase.class), mock(ConsultarGeografiaUseCase.class));

    @AfterAll
    static void cerrar() {
        CLIENTE.close();
    }

    @Test
    void agrupamientoEnLineaConservaSaldoEnTituloHistoricoDeInicio() throws Exception {
        String folio = "600PEAM-019-09993";
        String tituloInicio = "939994";
        MONGO.getCollection("proc_instances")
                .insertOne(new Document("tipo", "019")
                        .append("estado", "PRESENTADO")
                        .append("ejercicio", 2020)
                        .append("modalidad", "AGRUPAMIENTO")
                        .append("numeroTituloInicio", tituloInicio)
                        .append("titulosInvolucrados", List.of(tituloInicio, "939995"))
                        .append("presentacion", new Document("folio", folio)));
        registrarSaldo(folio);
        assertEquals(tituloInicio, celda(folio, "Título"));
        assertEquals("35.10", celda(folio, "Saldo subsecuente trámite (MXN)"));
    }

    @Test
    void ventanillaHistoricaConservaSaldoCuandoSoloRegistraTituloInicial() throws Exception {
        String folio = "600UCAE-2020-019-09994";
        String tituloInicio = "939996";
        MONGO.getCollection("registros_ventanilla")
                .insertOne(new Document("folio", folio)
                        .append("captura", new Document("tramite", "COMPROBACION_019")
                                .append("ejercicio", 2020)
                                .append("agrupado", false)
                                .append("tituloInicio", tituloInicio)));
        registrarSaldo(folio);
        assertEquals(tituloInicio, celda(folio, "Título"));
        assertEquals("35.10", celda(folio, "Saldo subsecuente trámite (MXN)"));
    }

    private static void registrarSaldo(String folio) {
        MONGO.getCollection("excedentes_019")
                .insertOne(new Document("folio_tramite", folio)
                        .append("excedenteFinal", decimal("35.10"))
                        .append("excedenteCapturado", decimal("20.00")));
        var canonico = ExcedentesRegistro019.porFolio(MONGO, List.of(folio)).get(folio);
        assertEquals("35.10", ExcedentesRegistro019.textoExacto(canonico.calculado()));
    }

    private String celda(String folio, String columna) throws Exception {
        try (var libro = new XSSFWorkbook(new ByteArrayInputStream(exportacion.generar("019", RANGO)))) {
            var hoja = libro.getSheet("Base 019");
            var encabezado = hoja.getRow(0);
            int columnaFolio = -1;
            int columnaDato = -1;
            for (var celda : encabezado) {
                if ("Folio PEAM o UCAE".equals(celda.getStringCellValue())) columnaFolio = celda.getColumnIndex();
                if (columna.equals(celda.getStringCellValue())) columnaDato = celda.getColumnIndex();
            }
            for (var fila : hoja) {
                if (fila.getRowNum() == 0 || fila.getCell(columnaFolio) == null) continue;
                if (!folio.equals(fila.getCell(columnaFolio).getStringCellValue())) continue;
                var valor = fila.getCell(columnaDato);
                return valor == null ? null : valor.toString();
            }
            throw new AssertionError("Folio sintético fuera del Excel: " + folio);
        }
    }

    private static Decimal128 decimal(String valor) {
        return new Decimal128(new BigDecimal(valor));
    }
}
