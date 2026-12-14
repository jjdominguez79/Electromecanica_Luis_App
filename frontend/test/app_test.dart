import 'dart:convert';

import 'package:flutter_test/flutter_test.dart';
import 'package:http/http.dart' as http;
import 'package:http/testing.dart';
import 'package:material_ui/material_ui.dart';
import 'package:taller_app/api/api_client.dart';
import 'package:taller_app/main.dart';

http.Response _json(Object body, [int status = 200]) => http.Response(
  jsonEncode(body),
  status,
  headers: {'content-type': 'application/json; charset=utf-8'},
);

Map<String, dynamic> _pagina(List<Map<String, dynamic>> items) => {
  'items': items,
  'total': items.length,
  'limit': 50,
  'offset': 0,
};

MockClient _api(String rol) => MockClient((request) async {
  final path = request.url.path;
  if (path == '/api/v1/auth/setup') {
    return _json({'requerida': false});
  }
  if (path == '/api/v1/auth/login') {
    return request.body.contains('password=buena')
        ? _json({'access_token': 'tok', 'token_type': 'bearer'})
        : _json({'detail': 'Usuario o contraseña incorrectos'}, 401);
  }
  expect(request.headers['Authorization'], 'Bearer tok');
  return switch (path) {
    '/api/v1/auth/me' => _json({
      'id': 1,
      'username': 'u',
      'nombre': 'Usuario Prueba',
      'rol': rol,
      'activo': true,
      'empleado_id': rol == 'empleado' ? 7 : null,
    }),
    '/api/v1/recepciones' => _json(
      _pagina([
        {
          'id': 3,
          'codigo': 'RD2026/00003',
          'fecha_entrada': '2026-12-11T09:30:00Z',
          'estado': 'abierta',
          'finalidad': 'presupuesto',
          'cliente_id': 1,
          'vehiculo_id': 1,
          'fecha_prevista_entrega': null,
          'nombre_cliente': 'Ana García',
          'nif_cliente': null,
          'direccion_cliente': null,
          'telefono_cliente': null,
          'matricula': '1234BCD',
          'descripcion_vehiculo': 'Seat León',
        },
      ]),
    ),
    '/api/v1/ordenes' => _json(_pagina([])),
    _ => _json(_pagina([])),
  };
});

Future<void> _entrar(WidgetTester tester, String password) async {
  await tester.pumpAndSettle();
  await tester.enterText(find.byType(TextField).at(0), 'u');
  await tester.enterText(find.byType(TextField).at(1), password);
  await tester.tap(find.text('Entrar'));
  await tester.pumpAndSettle();
}

void main() {
  testWidgets('el primer arranque crea el administrador', (tester) async {
    tester.view.physicalSize = const Size(1400, 900);
    tester.view.devicePixelRatio = 1;
    addTearDown(tester.view.reset);
    var creado = false;
    final api = MockClient((request) async {
      final path = request.url.path;
      if (path == '/api/v1/auth/setup' && request.method == 'GET') {
        return _json({'requerida': true});
      }
      if (path == '/api/v1/auth/setup' && request.method == 'POST') {
        final body = jsonDecode(request.body) as Map<String, dynamic>;
        expect(body['username'], 'Gestinem');
        expect(body['nombre'], 'Gestinem');
        expect(body['password'], 'segura-123');
        creado = true;
        return _json({'access_token': 'tok', 'token_type': 'bearer'}, 201);
      }
      expect(request.headers['Authorization'], 'Bearer tok');
      if (path == '/api/v1/auth/me') {
        return _json({
          'id': 1,
          'username': 'gestinem',
          'nombre': 'Gestinem',
          'rol': 'admin',
          'activo': true,
          'empleado_id': null,
        });
      }
      return _json(_pagina([]));
    });

    await tester.pumpWidget(
      TallerApp(
        api: ApiClient(httpClient: api, baseUrl: 'http://api'),
      ),
    );
    await tester.pumpAndSettle();
    expect(find.text('Configuración inicial'), findsOneWidget);

    await tester.enterText(find.byType(TextFormField).at(2), 'segura-123');
    await tester.enterText(find.byType(TextFormField).at(3), 'segura-123');
    final crear = find.text('Crear administrador y entrar');
    await tester.ensureVisible(crear);
    await tester.tap(crear);
    await tester.pumpAndSettle();

    expect(creado, isTrue);
    expect(find.text('Usuarios'), findsOneWidget);
  });

  testWidgets('login fallido muestra el error', (tester) async {
    await tester.pumpWidget(
      TallerApp(
        api: ApiClient(httpClient: _api('admin'), baseUrl: 'http://api'),
      ),
    );
    await _entrar(tester, 'mala');
    expect(find.text('Usuario o contraseña incorrectos'), findsOneWidget);
  });

  testWidgets('el administrador ve recepción y gestión de usuarios', (
    tester,
  ) async {
    tester.view.physicalSize = const Size(1400, 900);
    tester.view.devicePixelRatio = 1;
    addTearDown(tester.view.reset);
    await tester.pumpWidget(
      TallerApp(
        api: ApiClient(httpClient: _api('admin'), baseUrl: 'http://api'),
      ),
    );
    await _entrar(tester, 'buena');
    expect(find.text('1234BCD · Seat León'), findsOneWidget);
    expect(find.text('Facturas'), findsOneWidget);
    expect(find.text('Usuarios'), findsOneWidget);
  });

  testWidgets('el empleado solo ve sus trabajos', (tester) async {
    tester.view.physicalSize = const Size(1400, 900);
    tester.view.devicePixelRatio = 1;
    addTearDown(tester.view.reset);
    await tester.pumpWidget(
      TallerApp(
        api: ApiClient(httpClient: _api('empleado'), baseUrl: 'http://api'),
      ),
    );
    await _entrar(tester, 'buena');
    expect(find.text('Mis trabajos'), findsOneWidget);
    expect(find.text('Recepción'), findsNothing);
    expect(find.text('Facturas'), findsNothing);
    expect(find.text('Usuarios'), findsNothing);
  });
}
