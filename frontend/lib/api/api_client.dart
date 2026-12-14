import 'dart:convert';
import 'dart:typed_data';

import 'package:http/http.dart' as http;

import '../config.dart';
import '../models/cliente.dart';
import '../models/factura.dart';
import '../models/importacion.dart';
import '../models/pagina.dart';
import '../models/taller.dart';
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

  /// Token de sesión (JWT). Se fija al iniciar sesión.
  String? token;

  /// Se llama cuando la API responde 401 (sesión caducada).
  void Function()? alCaducarSesion;

  Map<String, String> get _cabeceras => {
    'Content-Type': 'application/json',
    if (token != null) 'Authorization': 'Bearer $token',
  };

  Uri _uri(String path, [Map<String, Object?> query = const {}]) {
    final params = <String, String>{
      for (final e in query.entries)
        if (e.value != null && e.value.toString().isNotEmpty)
          e.key: e.value.toString(),
    };
    return Uri.parse('$_baseUrl/api/v1$path')
        .replace(queryParameters: params.isEmpty ? null : params);
  }

  dynamic _decodeAny(http.Response r) {
    final body = r.body.isEmpty ? null : jsonDecode(utf8.decode(r.bodyBytes));
    if (r.statusCode >= 400) {
      if (r.statusCode == 401 && token != null) alCaducarSesion?.call();
      final detail = body is Map ? body['detail'] : null;
      throw ApiException(r.statusCode, switch (detail) {
        final String texto => texto,
        // Errores de validación de FastAPI: lista de {loc, msg}
        final List errores when errores.isNotEmpty =>
          'Datos no válidos: ${errores.map((e) => e is Map ? '${(e['loc'] as List?)?.last ?? ''} ${e['msg'] ?? ''}'.trim() : '$e').join('; ')}',
        _ => 'Error ${r.statusCode} en la API',
      });
    }
    return body;
  }

  Map<String, dynamic> _decode(http.Response r) =>
      (_decodeAny(r) as Map<String, dynamic>?) ?? <String, dynamic>{};

  Future<Map<String, dynamic>> _get(
    String path, [
    Map<String, Object?> q = const {},
  ]) async => _decode(await _http.get(_uri(path, q), headers: _cabeceras));

  Future<List<dynamic>> _getList(String path) async =>
      _decodeAny(await _http.get(_uri(path), headers: _cabeceras)) as List;

  Future<List<dynamic>> _getListQ(String path, Map<String, Object?> q) async =>
      _decodeAny(await _http.get(_uri(path, q), headers: _cabeceras)) as List;

  Future<Map<String, dynamic>> _post(String path, [Object? body]) async =>
      _decode(
        await _http.post(
          _uri(path),
          headers: _cabeceras,
          body: body == null ? null : jsonEncode(body),
        ),
      );

  Future<Map<String, dynamic>> _patch(String path, Object body) async =>
      _decode(
        await _http.patch(
          _uri(path),
          headers: _cabeceras,
          body: jsonEncode(body),
        ),
      );

  // ---- Sesión ----
  Future<bool> requiereConfiguracionInicial() async {
    final estado = await _get('/auth/setup');
    return estado['requerida'] as bool;
  }

  Future<Usuario> crearPrimerAdministrador({
    required String usuario,
    required String nombre,
    required String password,
  }) async {
    final respuesta = await _post('/auth/setup', {
      'username': usuario,
      'nombre': nombre,
      'password': password,
    });
    token = respuesta['access_token'] as String;
    return yo();
  }

  Future<Usuario> login(String usuario, String password) async {
    final r = await _http.post(
      _uri('/auth/login'),
      body: {'username': usuario, 'password': password},
    );
    token = _decode(r)['access_token'] as String;
    return yo();
  }

  Future<Usuario> yo() async => Usuario.fromJson(await _get('/auth/me'));

  void cerrarSesion() => token = null;

  Future<List<Usuario>> usuarios() async => [
    for (final u in await _getList('/usuarios'))
      Usuario.fromJson(u as Map<String, dynamic>),
  ];

  Future<Usuario> guardarUsuario(Map<String, dynamic> datos, {int? id}) async =>
      Usuario.fromJson(
        await (id == null
            ? _post('/usuarios', datos)
            : _patch('/usuarios/$id', datos)),
      );

  Future<List<Empleado>> empleados() async => [
    for (final e in await _getList('/empleados'))
      Empleado.fromJson(e as Map<String, dynamic>),
  ];

  /// Descarga un documento PDF (resguardo, presupuesto, orden).
  Future<Uint8List> pdf(String path) async {
    final r = await _http.get(_uri(path), headers: _cabeceras);
    if (r.statusCode >= 400) _decodeAny(r);
    return r.bodyBytes;
  }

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
    return Cliente.fromJson(await _post('/clientes', datos.toJson()));
  }

  Future<Cliente> cliente(int id) async =>
      Cliente.fromJson(await _get('/clientes/$id'));

  Future<FichaCliente> fichaCliente(int id) async =>
      FichaCliente.fromJson(await _get('/clientes/$id/ficha'));

  Future<Cliente> actualizarCliente(int id, ClienteNuevo datos) async =>
      Cliente.fromJson(await _patch('/clientes/$id', datos.toJson()));

  Future<bool> darBajaCliente(int id) async {
    final r = await _http.delete(_uri('/clientes/$id'), headers: _cabeceras);
    if (r.statusCode >= 400) _decodeAny(r);
    return true;
  }

  Future<Cliente> reactivarCliente(int id) async =>
      Cliente.fromJson(await _post('/clientes/$id/reactivar'));

  Future<bool> eliminarCliente(int id) async {
    final r = await _http.delete(
      _uri('/clientes/$id/eliminar'),
      headers: _cabeceras,
    );
    if (r.statusCode >= 400) _decodeAny(r);
    return true;
  }

  Future<ComunicacionCliente> registrarComunicacion(
    int clienteId, {
    required String canal,
    required String destinatario,
    String? asunto,
    String? mensaje,
  }) async => ComunicacionCliente(
    await _post('/clientes/$clienteId/comunicaciones', {
      'canal': canal,
      'destinatario': destinatario,
      'asunto': asunto,
      'mensaje': mensaje,
    }),
  );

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

  Future<Vehiculo> crearVehiculo(Map<String, dynamic> datos) async =>
      Vehiculo.fromJson(await _post('/vehiculos', datos));

  // ---- Recepciones ----
  Future<Pagina<Recepcion>> recepciones({
    String? estado,
    String? matricula,
  }) async => Pagina.fromJson(
    await _get('/recepciones', {'estado': estado, 'matricula': matricula}),
    Recepcion.new,
  );

  Future<Recepcion> recepcion(int id) async =>
      Recepcion(await _get('/recepciones/$id'));

  Future<Recepcion> crearRecepcion(Map<String, dynamic> datos) async =>
      Recepcion(await _post('/recepciones', datos));

  Future<Recepcion> accionRecepcion(int id, String accion) async =>
      Recepcion(await _post('/recepciones/$id/$accion'));

  // ---- Presupuestos ----
  Future<Pagina<Presupuesto>> presupuestos({
    String? estado,
    String? matricula,
    int? clienteId,
    int? recepcionId,
  }) async => Pagina.fromJson(
    await _get('/presupuestos', {
      'estado': estado,
      'matricula': matricula,
      'cliente_id': clienteId,
      'recepcion_id': recepcionId,
    }),
    Presupuesto.new,
  );

  Future<Presupuesto> presupuesto(int id) async =>
      Presupuesto(await _get('/presupuestos/$id'));

  Future<Presupuesto> crearPresupuesto({
    int? recepcionId,
    int? clienteId,
    int? vehiculoId,
    required List<LineaNueva> lineas,
    String? observaciones,
  }) async => Presupuesto(
    await _post('/presupuestos', {
      'recepcion_id': ?recepcionId,
      'cliente_id': ?clienteId,
      'vehiculo_id': ?vehiculoId,
      'observaciones': observaciones,
      'lineas': [for (final l in lineas) l.toJson()],
    }),
  );

  Future<Presupuesto> actualizarPresupuesto(
    int id, {
    List<LineaNueva>? lineas,
    String? observaciones,
  }) async => Presupuesto(
    await _patch('/presupuestos/$id', {
      'observaciones': ?observaciones,
      if (lineas != null) 'lineas': [for (final l in lineas) l.toJson()],
    }),
  );

  Future<Presupuesto> enviarPresupuesto(int id, String canal) async =>
      Presupuesto(await _post('/presupuestos/$id/enviar', {'canal': canal}));

  Future<Presupuesto> accionPresupuesto(int id, String accion) async =>
      Presupuesto(await _post('/presupuestos/$id/$accion'));

  // ---- Órdenes de reparación ----
  Future<Pagina<Orden>> ordenes({
    List<String> estados = const [],
    String? matricula,
    int? empleadoId,
    int? recepcionId,
  }) async {
    final uri = _uri('/ordenes', {
      'matricula': matricula,
      'empleado_id': empleadoId,
      'recepcion_id': recepcionId,
    });
    final q = [
      if (uri.query.isNotEmpty) uri.query,
      for (final e in estados) 'estado=$e',
    ].join('&');
    final r = await _http.get(uri.replace(query: q), headers: _cabeceras);
    return Pagina.fromJson(_decode(r), Orden.new);
  }

  Future<Orden> orden(int id) async => Orden(await _get('/ordenes/$id'));

  Future<Orden> crearOrden({
    required int recepcionId,
    int? presupuestoId,
  }) async => Orden(
    await _post('/ordenes', {
      'recepcion_id': recepcionId,
      'presupuesto_id': ?presupuestoId,
    }),
  );

  Future<Orden> actualizarOrden(int id, Map<String, dynamic> datos) async =>
      Orden(await _patch('/ordenes/$id', datos));

  Future<Orden> cambiarEstadoOrden(int id, String estado) async =>
      Orden(await _post('/ordenes/$id/estado', {'estado': estado}));

  Future<Orden> avisoRecogida(int id) async =>
      Orden(await _post('/ordenes/$id/aviso-recogida'));

  Future<Orden> entregarOrden(
    int id, {
    int? kmSalida,
    required bool piezas,
  }) async => Orden(
    await _post('/ordenes/$id/entregar', {
      'km_salida': kmSalida,
      'piezas_entregadas': piezas,
    }),
  );

  Future<Orden> anadirLineas(int id, List<LineaNueva> lineas) async => Orden(
    _decode(
      await _http.post(
        _uri('/ordenes/$id/lineas'),
        headers: _cabeceras,
        body: jsonEncode([for (final l in lineas) l.toJson()]),
      ),
    ),
  );

  Future<Presupuesto> crearAmpliacion(
    int ordenId, {
    required String averia,
    required List<LineaNueva> lineas,
  }) async => Presupuesto(
    await _post('/ordenes/$ordenId/ampliaciones', {
      'observaciones': averia,
      'lineas': [for (final l in lineas) l.toJson()],
    }),
  );

  Future<void> actualizarTarea(
    int ordenId,
    int tareaId,
    Map<String, dynamic> datos,
  ) => _patch('/ordenes/$ordenId/tareas/$tareaId', datos);

  Future<void> crearTarea(int ordenId, Map<String, dynamic> datos) =>
      _post('/ordenes/$ordenId/tareas', datos);

  Future<void> ficharInicio(int ordenId, int tareaId) => _post(
    '/ordenes/$ordenId/tareas/$tareaId/partes',
    {'inicio': DateTime.now().toUtc().toIso8601String()},
  );

  Future<void> ficharFin(int ordenId, int tareaId, int parteId) =>
      _post('/ordenes/$ordenId/tareas/$tareaId/partes/$parteId/cerrar');

  Future<Map<String, dynamic>> _delete(String path) async =>
      _decode(await _http.delete(_uri(path), headers: _cabeceras));

  // ---- Facturas ----
  Future<Pagina<FacturaResumen>> facturas({
    String? cliente,
    int? clienteId,
    String? matricula,
    int? numero,
    String? cobro,
    int limit = 50,
    int offset = 0,
  }) async {
    final json = await _get('/facturas', {
      'cliente': cliente,
      'cliente_id': clienteId,
      'matricula': matricula,
      'numero': numero,
      'cobro': cobro,
      'limit': limit,
      'offset': offset,
    });
    return Pagina.fromJson(json, FacturaResumen.fromJson);
  }

  Future<Factura> factura(int id) async =>
      Factura.fromJson(await _get('/facturas/$id'));

  /// Emite la factura de una orden terminada o entregada.
  Future<Factura> facturarOrden(
    int ordenId, {
    String tipo = 'ordinaria',
    String? formaPago,
    String? fecha,
    String? serieCodigo,
  }) async => Factura.fromJson(
    await _post('/ordenes/$ordenId/facturar', {
      'tipo': tipo,
      'forma_pago': ?formaPago,
      'fecha': ?fecha,
      'serie_codigo': ?serieCodigo,
    }),
  );

  /// Rectificativa por diferencias. Sin líneas, anula la factura por el total.
  Future<Factura> rectificar(
    int facturaId, {
    required String motivo,
    required String causa,
    List<Map<String, dynamic>>? lineas,
  }) async => Factura.fromJson(
    await _post('/facturas/$facturaId/rectificativa', {
      'motivo': motivo,
      'causa': causa,
      'lineas': ?lineas,
    }),
  );

  Future<Factura> cobrar(
    int facturaId, {
    required String importe,
    required String medio,
    String? referencia,
  }) async => Factura.fromJson(
    await _post('/facturas/$facturaId/cobros', {
      'importe': importe,
      'medio': medio,
      'referencia': ?referencia,
    }),
  );

  Future<void> anularCobro(int cobroId) => _delete('/cobros/$cobroId');

  // ---- Caja ----
  Future<SesionCaja?> cajaActual() async {
    final r = _decodeAny(
      await _http.get(_uri('/caja/actual'), headers: _cabeceras),
    );
    return r == null ? null : SesionCaja(r as Map<String, dynamic>);
  }

  Future<SesionCaja> abrirCaja({String? saldoInicial}) async =>
      SesionCaja(await _post('/caja/abrir', {'saldo_inicial': ?saldoInicial}));

  Future<SesionCaja> movimientoCaja(
    String tipo,
    String concepto,
    String importe,
  ) async => SesionCaja(
    await _post('/caja/movimientos', {
      'tipo': tipo,
      'concepto': concepto,
      'importe': importe,
    }),
  );

  Future<SesionCaja> cerrarCaja(String contado, String? observaciones) async =>
      SesionCaja(
        await _post('/caja/cerrar', {
          'saldo_contado': contado,
          'observaciones': ?observaciones,
        }),
      );

  Future<List<SesionCaja>> sesionesCaja() async => [
    for (final s in await _getList('/caja/sesiones'))
      SesionCaja(s as Map<String, dynamic>),
  ];

  // ---- Verifactu ----
  Future<Map<String, dynamic>> estadoVerifactu() => _get('/verifactu/estado');

  Future<Map<String, dynamic>> declaracionResponsable() =>
      _get('/verifactu/declaracion');

  Future<Map<String, dynamic>> enviarVerifactu() => _post('/verifactu/enviar');

  Future<void> subsanarRegistro(int registroId) =>
      _post('/verifactu/registros/$registroId/subsanar');

  Future<Map<String, dynamic>> subirCertificado(
    String nombre,
    Uint8List bytes,
    String clave,
  ) async {
    final peticion =
        http.MultipartRequest('POST', _uri('/verifactu/certificado'))
          ..headers.addAll({
            if (token != null) 'Authorization': 'Bearer $token',
          })
          ..fields['clave'] = clave
          ..files.add(
            http.MultipartFile.fromBytes('fichero', bytes, filename: nombre),
          );
    final r = await http.Response.fromStream(await _http.send(peticion));
    return _decode(r);
  }

  Future<Map<String, dynamic>> quitarCertificado() =>
      _delete('/verifactu/certificado');

  // ---- Festivos ----
  Future<List<Map<String, dynamic>>> festivos(int anio) async => [
    for (final f in await _getListQ('/festivos', {'anio': anio}))
      f as Map<String, dynamic>,
  ];

  Future<List<Map<String, dynamic>>> calendariosPredefinidos() async => [
    for (final f in await _getList('/festivos/predefinidos'))
      f as Map<String, dynamic>,
  ];

  Future<void> cargarFestivos(String comunidad, int anio) async => _decodeAny(
    await _http.post(
      _uri('/festivos/cargar'),
      headers: _cabeceras,
      body: jsonEncode({'comunidad': comunidad, 'anio': anio}),
    ),
  );

  Future<void> crearFestivo(String fecha, String descripcion, String ambito) =>
      _post('/festivos', {
        'fecha': fecha,
        'descripcion': descripcion,
        'ambito': ambito,
      });

  Future<void> borrarFestivo(int id) async {
    final r = await _http.delete(_uri('/festivos/$id'), headers: _cabeceras);
    if (r.statusCode >= 400) _decodeAny(r);
  }

  // ---- Ejercicios y series ----
  Future<List<Map<String, dynamic>>> ejercicios() async => [
    for (final e in await _getList('/ejercicios')) e as Map<String, dynamic>,
  ];

  Future<Map<String, dynamic>> abrirEjercicio(int anio) =>
      _post('/ejercicios', {'anio': anio});

  Future<Map<String, dynamic>> cambiarEstadoEjercicio(int anio, bool abrir) =>
      _post('/ejercicios/$anio/${abrir ? 'abrir' : 'cerrar'}');

  Future<Map<String, dynamic>> crearSerie(
    int anio, {
    required String tipo,
    required String codigo,
    String? descripcion,
  }) => _post('/ejercicios/$anio/series', {
    'tipo_documento': tipo,
    'codigo': codigo,
    'descripcion': descripcion,
  });

  Future<Map<String, dynamic>> actualizarSerie(
    int anio,
    int id,
    Map<String, dynamic> datos,
  ) => _patch('/ejercicios/$anio/series/$id', datos);

  // ---- Importación de datos ----
  Future<List<EntidadDestino>> entidadesImportacion() async => [
    for (final e in await _getList('/importacion/entidades'))
      EntidadDestino.fromJson(e as Map<String, dynamic>),
  ];

  /// Sube un fichero de base de datos (.mdb, .accdb, .sqlite, .db, .csv o .zip).
  Future<OrigenImportacion> abrirOrigenFichero(
    String nombre,
    Uint8List bytes,
  ) async {
    final peticion =
        http.MultipartRequest('POST', _uri('/importacion/origenes/fichero'))
          ..headers.addAll({
            if (token != null) 'Authorization': 'Bearer $token',
          })
          ..files.add(
            http.MultipartFile.fromBytes('archivo', bytes, filename: nombre),
          );
    final r = await http.Response.fromStream(await _http.send(peticion));
    return OrigenImportacion.fromJson(_decode(r));
  }

  /// Conecta con otra base de datos por su dirección (solo lectura).
  Future<OrigenImportacion> abrirOrigenUrl(String url) async =>
      OrigenImportacion.fromJson(
        await _post('/importacion/origenes/url', {'url': url}),
      );

  Future<Map<String, dynamic>> muestraTabla(String origenId, String tabla) =>
      _get(
        '/importacion/origenes/$origenId/tablas/${Uri.encodeComponent(tabla)}',
        {'limite': 20},
      );

  Future<ResultadoImportacion> importar(
    String origenId, {
    required Map<String, dynamic> mapeo,
    required String serie,
    required bool simular,
  }) async => ResultadoImportacion.fromJson(
    await _post('/importacion/origenes/$origenId/importar', {
      'mapeo': mapeo,
      'serie': serie,
      'simular': simular,
    }),
  );

  Future<void> cerrarOrigen(String origenId) async {
    final r = await _http.delete(
      _uri('/importacion/origenes/$origenId'),
      headers: _cabeceras,
    );
    if (r.statusCode >= 400 && r.statusCode != 404) _decodeAny(r);
  }

  // ---- Empresa (configuración del taller) ----
  Future<Map<String, dynamic>> configuracion() => _get('/configuracion');

  Future<Map<String, dynamic>> actualizarConfiguracion(
    Map<String, dynamic> datos,
  ) => _patch('/configuracion', datos);
}
