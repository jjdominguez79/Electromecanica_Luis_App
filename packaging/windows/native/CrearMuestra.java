import io.github.spannm.jackcess.DataType;
import io.github.spannm.jackcess.Database.FileFormat;
import io.github.spannm.jackcess.DatabaseBuilder;
import io.github.spannm.jackcess.DateTimeType;
import java.math.BigDecimal;
import java.nio.file.Path;
import java.time.LocalDateTime;

/** Fixture sintético con las tres tablas usadas por la aplicación anterior. */
public final class CrearMuestra {
    public static void main(String[] args) throws Exception {
        try (var db = new DatabaseBuilder(Path.of(args[0])).withFileFormat(FileFormat.V2000).create()) {
            db.setDateTimeType(DateTimeType.LOCAL_DATE_TIME);
            DatabaseBuilder.newTable("Clientes")
                .addColumn(DatabaseBuilder.newColumn("NOMBRE", DataType.TEXT))
                .addColumn(DatabaseBuilder.newColumn("CIF", DataType.TEXT))
                .addColumn(DatabaseBuilder.newColumn("DIRECCION", DataType.TEXT))
                .toTable(db)
                .addRow("Cliente sintético García", "12345678Z", "Calle de prueba");
            DatabaseBuilder.newTable("Facting")
                .addColumn(DatabaseBuilder.newColumn("NUMERO", DataType.LONG))
                .addColumn(DatabaseBuilder.newColumn("FECHA", DataType.SHORT_DATE_TIME))
                .addColumn(DatabaseBuilder.newColumn("CLIENTE", DataType.TEXT))
                .addColumn(DatabaseBuilder.newColumn("CIF", DataType.TEXT))
                .addColumn(DatabaseBuilder.newColumn("MATRICULA", DataType.TEXT))
                .addColumn(DatabaseBuilder.newColumn("BASE1", DataType.MONEY))
                .addColumn(DatabaseBuilder.newColumn("IVA1", DataType.MONEY))
                .addColumn(DatabaseBuilder.newColumn("TOTAL", DataType.MONEY))
                .toTable(db)
                .addRow(184, LocalDateTime.of(2025, 6, 11, 0, 0), "Cliente sintético García",
                    "12345678Z", "1234BCD", new BigDecimal("100"), new BigDecimal("21"), new BigDecimal("121"));
            DatabaseBuilder.newTable("Contenid")
                .addColumn(DatabaseBuilder.newColumn("REFERENCIA", DataType.LONG))
                .addColumn(DatabaseBuilder.newColumn("Codigo", DataType.TEXT))
                .addColumn(DatabaseBuilder.newColumn("Datos", DataType.MEMO))
                .addColumn(DatabaseBuilder.newColumn("CANTIDAD", DataType.DOUBLE))
                .addColumn(DatabaseBuilder.newColumn("PRECIO", DataType.MONEY))
                .toTable(db)
                .addRow(184, "R-001", "Revision, diagnostico y comprobacion", 1.0, new BigDecimal("100"));
        }
    }
}
