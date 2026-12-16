package mx.gob.se.peam.ventanilla.application.usecase;

import static org.mockito.Mockito.mock;
import static org.mockito.Mockito.when;

import java.math.BigDecimal;
import java.time.LocalDate;
import java.util.List;
import mx.gob.se.peam.concesion.application.port.in.ConsultarPadronVentanillaUseCase;
import mx.gob.se.peam.concesion.application.port.in.ConsultarPadronVentanillaUseCase.Concesion;
import mx.gob.se.peam.tramite018.application.port.in.ValidarCapturaVentanilla018;
import mx.gob.se.peam.tramite019.domain.ModalidadComprobacion;
import mx.gob.se.peam.tramite019.domain.RubroInversion;
import mx.gob.se.peam.ventanilla.application.port.in.PrepararRecepcionUseCase.Tramite;
import mx.gob.se.peam.ventanilla.application.port.in.RegistrarVentanillaUseCase.Factura;
import mx.gob.se.peam.ventanilla.application.port.in.RegistrarVentanillaUseCase.Solicitud;
import mx.gob.se.peam.ventanilla.application.port.in.RegistrarVentanillaUseCase.Titulo;

class Cotejo019Auditoria {
    public static void main(String[] args) {
        String rfc = "XAXX010101000";
        var padron = mock(ConsultarPadronVentanillaUseCase.class);
        var generales = mock(ValidarCapturaVentanilla018.class);
        when(padron.consultarPorRfc(rfc))
                .thenReturn(List.of(new Concesion("100", "Lote", null, null, null, null, null, List.of(), false)));
        when(generales.validarDatosTitular(rfc, null)).thenReturn(List.of());
        var servicio = new RegistrarVentanillaService(null, null, padron, null, generales, null, null, null, null);
        var fecha = LocalDate.of(2025, 1, 1);
        var tres = List.of(
                factura(RubroInversion.OBRAS_DIRECTAS, "A01", "10.00"),
                factura(RubroInversion.INFRAESTRUCTURA, "B01", "20.00"),
                factura(RubroInversion.INFRAESTRUCTURA, "B02", "30.00"));
        var titulo = new Titulo("100", fecha, fecha.plusMonths(11), ModalidadComprobacion.INVERSION,
                null, null, tres, null, null, List.of());
        var solicitud = new Solicitud(Tramite.COMPROBACION_019, rfc, 2025, "PRUEBA",
                fecha.plusYears(1), "100", false, null, null, List.of(titulo), List.of(), null, null, null);
        servicio.documentosRequeridos(solicitud).stream()
                .filter(d -> d.clave().contains(":factura:"))
                .forEach(d -> System.out.println(d.clave() + "\t" + d.nombre()));
    }

    private static Factura factura(RubroInversion rubro, String identificador, String monto) {
        return new Factura(rubro, identificador, null, null, new BigDecimal(monto));
    }
}
