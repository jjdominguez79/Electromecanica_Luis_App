import 'dart:convert';

import 'package:flutter_test/flutter_test.dart';
import 'package:http/http.dart' as http;
import 'package:http/testing.dart';
import 'package:material_ui/material_ui.dart';
import 'package:taller_app/api/api_client.dart';
import 'package:taller_app/screens/importacion_screen.dart';

http.Response _json(Object body, [int status = 200]) => http.Response(
  jsonEncode(body),
  status,
  headers: {'content-type': 'application/json; charset=utf-8'},
);

void main() {
  testWidgets('sube la base anterior, simula e importa', (tester) async {
    tester.view.physicalSize = const Size(1400, 1800);
    tester.view.devicePixelRatio = 1;
    addTearDown(tester.view.reset);
    final peticiones = <String>[];
    final api = ApiClient(
      baseUrl: 'http://api',
      httpClient: MockClient((r) async {
        peticiones.add('${r.method} ${r.url.path}');
        return switch (r.url.path) {
          '/api/v1/importacion/entidades' => _json([
            {
              'entidad': 'clientes',
              'etiqueta': 'Clientes',
              'campos': [
                {'nombre': 'nombre', 'etiqueta': 'Nombre', 'obligatorio': true},
                {
                  'nombre': 'nif',
                  'etiqueta': 'NIF / CIF',
                  'obligatorio': false,
                },
              ],
            },
          ]),
          '/api/v1/importacion/origenes/fichero' => _json({
            'id': 'abc',
            'tipo': 'sqlite',
            'descripcion': 'anterior.sqlite',
            'tablas': [
              {
                'nombre': 'Clientes',
                'columnas': ['NOMBRE', 'CIF', 'DIRECCION'],
                'filas': 100,
              },
            ],
            'mapeo_sugerido': {
              'plantilla': 'aplicacion_anterior',
              'clientes': {
                'tabla': 'Clientes',
                'campos': {'nombre': 'NOMBRE', 'nif': 'CIF'},
              },
            },
          }, 201),
          '/api/v1/importacion/origenes/abc/importar' => () {
            final simular = (jsonDecode(r.body) as Map)['simular'] as bool;
            expect(
              (jsonDecode(r.body) as Map)['mapeo']['clientes']['tabla'],
              'Clientes',
            );
            return _json({
              'simulacion': simular,
              'contadores': {
                'clientes leídos': 100,
                'clientes creados': 99,
                'incidencia: NIF no válido': 1,
              },
              'cuadre': [
                {
                  'ejercicio': 2025,
                  'facturas': 10,
                  'base': '100.00',
                  'iva': '21.00',
                  'total': '121.00',
                },
              ],
              'total_incidencias': 1,
              'incidencias': [
                {
                  'tipo': 'NIF no válido',
                  'referencia': 'cliente X',
                  'detalle': 'X: 1A',
                },
              ],
            });
          }(),
          _ => _json({}, 204),
        };
      }),
    );
    await tester.pumpWidget(
      MaterialApp(
        home: Scaffold(
          body: ImportacionScreen(
            api: api,
            elegirFichero: () async => ('anterior.sqlite', [1, 2, 3]),
          ),
        ),
      ),
    );
    await tester.pumpAndSettle();
    await tester.tap(find.text('Subir fichero'));
    await tester.pumpAndSettle();
    expect(
      find.text('Reconocida la estructura de la aplicación anterior'),
      findsOneWidget,
    );
    expect(find.text('Clientes (100)'), findsOneWidget);

    // Importar exige simular antes
    final importar = find.widgetWithText(FilledButton, '4. Importar');
    expect(tester.widget<FilledButton>(importar).onPressed, isNull);

    await tester.tap(find.text('3. Simular y revisar'));
    await tester.pumpAndSettle();
    expect(
      find.text('Resultado de la simulación (no se ha grabado nada)'),
      findsOneWidget,
    );
    expect(find.text('NIF no válido: 1'), findsOneWidget);
    expect(tester.widget<FilledButton>(importar).onPressed, isNotNull);

    await tester.tap(importar);
    await tester.pumpAndSettle();
    await tester.tap(find.widgetWithText(FilledButton, 'Importar'));
    await tester.pumpAndSettle();
    expect(find.text('Importación realizada'), findsOneWidget);
    expect(peticiones.where((p) => p.endsWith('/importar')).length, 2);
  });
}
