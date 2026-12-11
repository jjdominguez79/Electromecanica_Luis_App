import 'dart:convert';

import 'package:flutter_test/flutter_test.dart';
import 'package:http/http.dart' as http;
import 'package:http/testing.dart';
import 'package:taller_app/api/api_client.dart';
import 'package:taller_app/main.dart';

void main() {
  testWidgets('muestra los clientes que devuelve la API', (tester) async {
    final mock = MockClient((request) async {
      expect(request.url.path, '/api/v1/clientes');
      return http.Response(
        jsonEncode({
          'items': [
            {
              'id': 1,
              'nombre': 'Talleres Pérez SL',
              'nif': 'B12345678',
              'activo': true,
            },
          ],
          'total': 1,
          'limit': 50,
          'offset': 0,
        }),
        200,
        headers: {'content-type': 'application/json; charset=utf-8'},
      );
    });

    await tester.pumpWidget(
      TallerApp(
        api: ApiClient(httpClient: mock, baseUrl: 'http://api'),
      ),
    );
    await tester.pumpAndSettle();

    expect(find.text('Talleres Pérez SL'), findsOneWidget);
    expect(find.text('1 resultado(s)'), findsOneWidget);
  });
}
