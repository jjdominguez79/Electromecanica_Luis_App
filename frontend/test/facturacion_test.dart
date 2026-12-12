import 'dart:convert';

import 'package:flutter_test/flutter_test.dart';
import 'package:http/http.dart' as http;
import 'package:http/testing.dart';
import 'package:intl/date_symbol_data_local.dart';
import 'package:material_ui/material_ui.dart';
import 'package:taller_app/api/api_client.dart';
import 'package:taller_app/models/factura.dart';
import 'package:taller_app/screens/factura_screen.dart';

Map<String, dynamic> _factura({String pendiente = '96.80'}) => {
  'id': 5,
  'serie': 'F2026',
  'numero': 1,
  'codigo': 'F2026/00001',
  'fecha': '2026-12-12',
  'tipo': 'ordinaria',
  'estado': 'emitida',
  'cliente_id': 1,
  'nombre_cliente': 'Ana García',
  'nif_cliente': '00000000T',
  'matricula': '1234ABC',
  'base_imponible': '80.00',
  'cuota_iva': '16.80',
  'total': '96.80',
  'origen': 'app',
  'importe_cobrado': pendiente == '0.00' ? '96.80' : '0.00',
  'pendiente': pendiente,
  'estado_cobro': pendiente == '0.00' ? 'cobrada' : 'pendiente',
  'fecha_vencimiento': '2026-12-12',
  'estado_verifactu': 'correcto',
  'direccion_cliente': null,
  'vehiculo_id': 1,
  'orden_reparacion_id': 3,
  'factura_rectificada_id': null,
  'causa_rectificacion': null,
  'motivo_rectificacion': null,
  'descripcion_operacion': 'Reparación',
  'fecha_operacion': null,
  'forma_pago': 'tarjeta',
  'emitida_en': '2026-12-12T10:00:00Z',
  'lineas': [
    {
      'id': 1,
      'orden': 1,
      'tipo_linea': 'mano_obra',
      'codigo': null,
      'descripcion': 'Cambio de aceite',
      'cantidad': '1.000',
      'precio_unitario': '80.0000',
      'descuento': '0.00',
      'tipo_iva': '21.00',
      'importe': '80.00',
    },
  ],
  'cobros': [
    if (pendiente == '0.00')
      {
        'id': 9,
        'factura_id': 5,
        'fecha': '2026-12-12',
        'importe': '96.80',
        'medio': 'tarjeta',
        'referencia': 'TPV 1',
        'notas': null,
        'anulado': false,
        'sesion_caja_id': null,
        'creado_en': '2026-12-12T10:05:00Z',
      },
  ],
  'rectificativas': [],
  'registros_verifactu': [
    {
      'id': 1,
      'factura_id': 5,
      'tipo': 'alta',
      'num_serie': 'F2026/00001',
      'fecha_expedicion': '2026-12-12',
      'tipo_factura': 'F1',
      'importe_total': '96.80',
      'huella': 'A' * 64,
      'huella_anterior': null,
      'fecha_hora_huso': '2026-12-12T11:00:00+01:00',
      'entorno': 'pruebas',
      'estado': 'correcto',
      'subsanacion': false,
      'codigo_error': null,
      'descripcion_error': null,
      'creado_en': '2026-12-12T10:00:00Z',
    },
  ],
  'url_qr': 'https://prewww2.aeat.es/wlpl/TIKE-CONT/ValidarQR?nif=12345678Z',
};

void main() {
  setUpAll(() => initializeDateFormatting('es_ES'));

  test('Factura interpreta cobros, registros Verifactu y estado de cobro', () {
    final f = Factura.fromJson(_factura(pendiente: '0.00'));
    expect(f.resumen.codigo, 'F2026/00001');
    expect(f.resumen.estadoCobro, 'cobrada');
    expect(f.cobros.single.importe, 96.8);
    expect(f.registros.single.estado, 'correcto');
    expect(f.registros.single.subsanable, isFalse);
    expect(f.resumen.rectificable, isTrue);
    expect(f.urlQr, contains('ValidarQR'));
  });

  testWidgets('registrar un cobro desde la ficha de la factura', (
    tester,
  ) async {
    var cobrado = false;
    Map<String, dynamic>? enviado;
    final api = ApiClient(
      baseUrl: 'http://api',
      httpClient: MockClient((r) async {
        if (r.method == 'POST' && r.url.path.endsWith('/cobros')) {
          enviado = jsonDecode(r.body) as Map<String, dynamic>;
          cobrado = true;
        }
        return http.Response(
          jsonEncode(_factura(pendiente: cobrado ? '0.00' : '96.80')),
          r.method == 'POST' ? 201 : 200,
          headers: {'content-type': 'application/json; charset=utf-8'},
        );
      }),
    )..token = 'tok';

    await tester.binding.setSurfaceSize(const Size(1200, 1600));
    await tester.pumpWidget(MaterialApp(home: FacturaScreen(api: api, id: 5)));
    await tester.pumpAndSettle();
    expect(find.text('Pendiente de cobro'), findsOneWidget);
    expect(find.text('Verifactu: registrada en la AEAT'), findsWidgets);

    await tester.tap(find.text('Cobrar'));
    await tester.pumpAndSettle();
    await tester.tap(find.text('Registrar'));
    await tester.pumpAndSettle();

    expect(enviado, {'importe': '96.80', 'medio': 'tarjeta'});
    expect(find.text('Cobrada'), findsOneWidget);
    expect(find.text('Cobrar'), findsNothing);
  });
}
