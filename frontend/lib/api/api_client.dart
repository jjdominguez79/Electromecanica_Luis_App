import 'dart:convert';

import 'package:http/http.dart' as http;

import '../config.dart';
import '../models/cliente.dart';
import '../models/factura.dart';
import '../models/pagina.dart';
import '../models/vehiculo.dart';

class ApiException implements Exception {
  ApiException(this.statusCode, this.message);

  final int statusCode;
  final String message;

  @override
  String toString() => message;
}

/// Cliente HTTP de la API del taller (FastAPI, /api/v1).
class ApiClient {
  ApiClient({http.Client? httpClient, String? baseUrl})
    : _http = httpClient ?? http.Client(),
      _baseUrl = baseUrl ?? apiBaseUrl;

  final http.Client _http;
  final String _baseUrl;

  Uri _uri(String path, [Map<String, Object?> query = const {}]) {
    final params = <String, String>{
      for (final e in query.entries)
        if (e.value != null && e.value.toString().isNotEmpty)
          e.key: e.value.toString(),
    };
    return Uri.parse('$_baseUrl/api/v1$path')
        .replace(queryParameters: params.isEmpty ? null : params);
  }

  Map<String, dynamic> _decode(http.Response r) {
    final body = r.body.isEmpty
        ? <String, dynamic>{}
        : jsonDecode(utf8.decode(r.bodyBytes)) as Map<String, dynamic>;
    if (r.statusCode >= 400) {
      final detail = body['detail'];
      throw ApiException(
        r.statusCode,
        detail is String ? detail : 'Error ${r.statusCode} en la API',
      );
    }
    return body;
  }

  Future<Map<String, dynamic>> _get(
    String path, [
    Map<String, Object?> q = const {},
  ]) async => _decode(await _http.get(_uri(path, q)));

  // ---- Clientes ----
  Future<Pagina<Cliente>> clientes({
    String? q,
    int limit = 50,
    int offset = 0,
  }) async {
    final json = await _get('/clientes', {
      'q': q,
      'limit': limit,
      'offset': offset,
    });
    return Pagina.fromJson(json, Cliente.fromJson);
  }

  Future<Cliente> crearCliente(ClienteNuevo datos) async {
    final r = await _http.post(
      _uri('/clientes'),
      headers: {'Content-Type': 'application/json'},
      body: jsonEncode(datos.toJson()),
    );
    return Cliente.fromJson(_decode(r));
  }

  // ---- Vehículos ----
  Future<Pagina<Vehiculo>> vehiculos({
    String? matricula,
    int? clienteId,
  }) async {
    final json = await _get('/vehiculos', {
      'matricula': matricula,
      'cliente_id': clienteId,
    });
    return Pagina.fromJson(json, Vehiculo.fromJson);
  }

  // ---- Facturas ----
  Future<Pagina<FacturaResumen>> facturas({
    String? cliente,
    String? matricula,
    int? numero,
    int limit = 50,
    int offset = 0,
  }) async {
    final json = await _get('/facturas', {
      'cliente': cliente,
      'matricula': matricula,
      'numero': numero,
      'limit': limit,
      'offset': offset,
    });
    return Pagina.fromJson(json, FacturaResumen.fromJson);
  }

  Future<Factura> factura(int id) async =>
      Factura.fromJson(await _get('/facturas/$id'));
}
