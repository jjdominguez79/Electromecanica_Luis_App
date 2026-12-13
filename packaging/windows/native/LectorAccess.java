import io.github.spannm.jackcess.DatabaseBuilder;
import io.github.spannm.jackcess.DateTimeType;
import io.github.spannm.jackcess.Table;
import io.github.spannm.jackcess.TableMetaData;
import java.io.BufferedWriter;
import java.io.IOException;
import java.io.OutputStreamWriter;
import java.math.BigDecimal;
import java.nio.charset.StandardCharsets;
import java.nio.file.Path;

/** Lee únicamente tablas físicas del fichero Access indicado. */
public final class LectorAccess {
    private static void campo(BufferedWriter salida, Object valor) throws IOException {
        String texto = switch (valor) {
            case null -> "";
            case byte[] ignored -> "";
            case BigDecimal decimal -> decimal.toPlainString();
            default -> valor.toString();
        };
        salida.write('"');
        salida.write(texto.replace("\"", "\"\""));
        salida.write('"');
    }

    public static void main(String[] args) throws IOException {
        if (args.length < 2) throw new IllegalArgumentException("Falta el fichero o la orden");
        try (var db = new DatabaseBuilder(Path.of(args[0])).withReadOnly(true).open();
             var salida = new BufferedWriter(new OutputStreamWriter(System.out, StandardCharsets.UTF_8))) {
            db.setLinkResolver((origen, destino) -> {
                throw new IOException("Las tablas vinculadas requieren exportar antes sus datos a Access local");
            });
            db.setDateTimeType(DateTimeType.LOCAL_DATE_TIME);
            if (args[1].equals("tablas") && args.length == 2) {
                for (TableMetaData meta : db.newTableMetaDataIterable()) {
                    if (meta.isSystem() || meta.isLinked()) continue;
                    Table tabla = meta.open(db);
                    campo(salida, tabla.getName());
                    salida.write(',');
                    campo(salida, tabla.getRowCount());
                    for (var columna : tabla.getColumns()) {
                        salida.write(',');
                        campo(salida, columna.getName());
                    }
                    salida.newLine();
                }
            } else if (args[1].equals("leer") && args.length == 4) {
                var meta = db.getTableMetaData(args[2]);
                if (meta == null || meta.isSystem() || meta.isLinked()) {
                    throw new IOException("La tabla no esta almacenada en el fichero");
                }
                Table tabla = meta.open(db);
                var columnas = tabla.getColumns();
                for (int i = 0; i < columnas.size(); i++) {
                    if (i > 0) salida.write(',');
                    campo(salida, columnas.get(i).getName());
                }
                salida.newLine();
                int limite = Integer.parseInt(args[3]);
                int leidas = 0;
                for (var fila : tabla) {
                    for (int i = 0; i < columnas.size(); i++) {
                        if (i > 0) salida.write(',');
                        campo(salida, fila.get(columnas.get(i).getName()));
                    }
                    salida.newLine();
                    if (limite > 0 && ++leidas == limite) break;
                }
            } else {
                throw new IllegalArgumentException("Orden desconocida");
            }
        }
    }
}
