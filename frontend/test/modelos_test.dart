import 'package:flutter_test/flutter_test.dart';
import 'package:taller_app/models/factura.dart';
import 'package:taller_app/models/pagina.dart';

void main() {
  test('FacturaResumen interpreta importes en texto y fechas ISO', () {
    final pagina = Pagina.fromJson({
      'items': [
        {
          'id': 1,
          'serie': 'A',
          'numero': 1001,
          'fecha': '2024-03-15',
          'cliente_id': null,
          'nombre_cliente': 'Ana García',
          'nif_cliente': '12345678Z',
          'matricula': '1234ABC',
          'base_imponible': '100.00',
          'cuota_iva': '21.00',
          'total': '121.00',
          'origen': 'legacy',
        },
      ],
      'total': 1,
      'limit': 50,
      'offset': 0,
    }, FacturaResumen.fromJson);

    final f = pagina.items.single;
    expect(f.codigo, 'A-1001');
    expect(f.total, 121.0);
    expect(f.fecha, DateTime(2024, 3, 15));
  });
}
