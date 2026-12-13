import 'factura.dart';

/// Modelos del ciclo de taller: recepción, presupuesto y orden de reparación.
///
/// Los importes llegan como texto ("45.00") y se convierten a double solo
/// para mostrarlos; los cálculos se hacen en el backend.
double? numero(Object? v) => v == null ? null : double.parse(v.toString());
DateTime? fechaHora(Object? v) =>
    v == null ? null : DateTime.parse(v as String).toLocal();

class Usuario {
  const Usuario({
    required this.id,
    required this.username,
    required this.nombre,
    required this.rol,
    this.empleadoId,
    this.activo = true,
  });

  final int id;
  final String username;
  final String nombre;
  final String rol;
  final int? empleadoId;
  final bool activo;

  bool get esEmpleado => rol == 'empleado';
  bool get esAdmin => rol == 'admin';

  factory Usuario.fromJson(Map<String, dynamic> j) => Usuario(
    id: j['id'] as int,
    username: j['username'] as String,
    nombre: j['nombre'] as String,
    rol: j['rol'] as String,
    empleadoId: j['empleado_id'] as int?,
    activo: j['activo'] as bool,
  );
}

class Empleado {
  const Empleado({
    required this.id,
    required this.nombre,
    this.categoria,
    this.usuarioId,
  });

  final int id;
  final String nombre;
  final String? categoria;
  final int? usuarioId;

  factory Empleado.fromJson(Map<String, dynamic> j) => Empleado(
    id: j['id'] as int,
    nombre: j['nombre'] as String,
    categoria: j['categoria'] as String?,
    usuarioId: j['usuario_id'] as int?,
  );
}

/// Datos comunes de los documentos: copia de cliente y vehículo.
class Destinatario {
  const Destinatario(this.j);

  final Map<String, dynamic> j;

  String get nombreCliente => j['nombre_cliente'] as String;
  String? get nifCliente => j['nif_cliente'] as String?;
  String? get telefonoCliente => j['telefono_cliente'] as String?;
  String get matricula => j['matricula'] as String;
  String? get descripcionVehiculo => j['descripcion_vehiculo'] as String?;
}

class Recepcion extends Destinatario {
  const Recepcion(super.j);

  int get id => j['id'] as int;
  String get codigo => j['codigo'] as String;
  String get estado => j['estado'] as String;
  String get finalidad => j['finalidad'] as String;
  int get clienteId => j['cliente_id'] as int;
  int get vehiculoId => j['vehiculo_id'] as int;
  DateTime get fechaEntrada => fechaHora(j['fecha_entrada'])!;
  DateTime? get fechaPrevista => fechaHora(j['fecha_prevista_entrega']);
  int? get km => j['km'] as int?;
  String? get nivelCombustible => j['nivel_combustible'] as String?;
  String? get danos => j['danos_observados'] as String?;
  String? get solicitud => j['solicitud_cliente'] as String?;
  bool get renunciaPresupuesto => j['renuncia_presupuesto'] as bool? ?? false;
  bool get renunciaPiezas => j['renuncia_piezas'] as bool? ?? false;
  DateTime? get firmadoEn => fechaHora(j['firmado_en']);
  bool get abierta => estado == 'abierta';
}

class Linea {
  const Linea(this.j);

  final Map<String, dynamic> j;

  int get id => j['id'] as int;
  String get tipo => j['tipo_linea'] as String;
  String? get codigo => j['codigo'] as String?;
  String get descripcion => j['descripcion'] as String;
  double get cantidad => numero(j['cantidad'])!;
  double? get precio => numero(j['precio_unitario']);
  double? get descuento => numero(j['descuento']);
  double? get importe => numero(j['importe']);

  static const tipos = {
    'mano_obra': 'Mano de obra',
    'recambio': 'Recambio',
    'otros': 'Otros',
  };
  String get tipoTexto => tipos[tipo] ?? tipo;
}

/// Línea que se envía a la API.
class LineaNueva {
  LineaNueva({
    this.tipo = 'mano_obra',
    this.codigo,
    this.descripcion = '',
    this.cantidad = 1,
    this.precio,
    this.descuento = 0,
  });

  String tipo;
  String? codigo;
  String descripcion;
  double cantidad;
  double? precio;
  double descuento;

  Map<String, dynamic> toJson() => {
    'tipo_linea': tipo,
    if (codigo != null && codigo!.isNotEmpty) 'codigo': codigo,
    'descripcion': descripcion,
    'cantidad': cantidad.toString(),
    if (precio != null) 'precio_unitario': precio.toString(),
    'descuento': descuento.toString(),
  };
}

class Presupuesto extends Destinatario {
  const Presupuesto(super.j);

  int get id => j['id'] as int;
  String get codigo => j['codigo'] as String;
  String get tipo => j['tipo'] as String;
  String get estado => j['estado'] as String;
  DateTime get fecha => DateTime.parse(j['fecha'] as String);
  DateTime get validoHasta => DateTime.parse(j['valido_hasta'] as String);
  int? get recepcionId => j['recepcion_id'] as int?;
  int? get ordenId => j['orden_id'] as int?;
  double get base => numero(j['base_imponible'])!;
  double get iva => numero(j['cuota_iva'])!;
  double get total => numero(j['total'])!;
  String? get observaciones => j['observaciones'] as String?;
  bool get fueraDePlazo => j['comunicado_fuera_de_plazo'] as bool? ?? false;
  List<Linea> get lineas => [
    for (final l in (j['lineas'] as List? ?? []))
      Linea(l as Map<String, dynamic>),
  ];
  bool get pendiente => estado == 'borrador' || estado == 'enviado';
}

class Parte {
  const Parte(this.j);

  final Map<String, dynamic> j;

  int get id => j['id'] as int;
  int get empleadoId => j['empleado_id'] as int;
  DateTime get inicio => fechaHora(j['inicio'])!;
  DateTime? get fin => fechaHora(j['fin']);
  double? get horas => numero(j['horas']);
}

class Tarea {
  const Tarea(this.j);

  final Map<String, dynamic> j;

  int get id => j['id'] as int;
  String get descripcion => j['descripcion'] as String;
  double? get horasPrevistas => numero(j['horas_previstas']);
  double get horasReales => numero(j['horas_reales']) ?? 0;
  int? get empleadoId => j['empleado_id'] as int?;
  String get estado => j['estado'] as String;
  List<Parte> get partes => [
    for (final p in (j['partes'] as List? ?? []))
      Parte(p as Map<String, dynamic>),
  ];
  Parte? get parteAbierta {
    for (final p in partes) {
      if (p.fin == null) return p;
    }
    return null;
  }
}

class Orden extends Destinatario {
  const Orden(super.j);

  int get id => j['id'] as int;
  String get codigo => j['codigo'] as String;
  String get estado => j['estado'] as String;
  int? get recepcionId => j['recepcion_id'] as int?;
  DateTime get fechaApertura => fechaHora(j['fecha_apertura'])!;
  DateTime? get fechaPrevista => fechaHora(j['fecha_prevista']);
  double? get total => numero(j['total']);
  double? get base => numero(j['base_imponible']);
  double? get iva => numero(j['cuota_iva']);
  int? get kmEntrada => j['km_entrada'] as int?;
  int? get jefeTallerId => j['jefe_taller_id'] as int?;
  String? get trabajoSolicitado => j['trabajo_solicitado'] as String?;
  String? get diagnostico => j['diagnostico'] as String?;
  DateTime? get avisoRecogida => fechaHora(j['fecha_aviso_recogida']);
  DateTime? get entrega => fechaHora(j['fecha_entrega']);
  bool get renunciaPiezas => j['renuncia_piezas'] as bool? ?? false;
  int get diasEstancia => j['dias_estancia_cobrables'] as int? ?? 0;
  List<Linea> get lineas => [
    for (final l in (j['lineas'] as List? ?? []))
      Linea(l as Map<String, dynamic>),
  ];
  List<Tarea> get tareas => [
    for (final t in (j['tareas'] as List? ?? []))
      Tarea(t as Map<String, dynamic>),
  ];
  List<Presupuesto> get ampliaciones => [
    for (final a in (j['ampliaciones'] as List? ?? []))
      Presupuesto(a as Map<String, dynamic>),
  ];
  bool get editable =>
      estado == 'abierta' || estado == 'espera_piezas' || estado == 'en_curso';

  /// Facturas emitidas desde la orden (incluidas rectificativas).
  List<FacturaResumen> get facturas => [
    for (final f in (j['facturas'] as List? ?? []))
      FacturaResumen.fromJson(f as Map<String, dynamic>),
  ];

  /// Se puede facturar si está terminada o entregada y no tiene factura vigente.
  bool get facturable =>
      (estado == 'terminada' ||
          estado == 'entregada' ||
          estado == 'facturada') &&
      !facturas.any((f) => f.tipo != 'rectificativa' && f.estado != 'anulada');

  static const estados = {
    'abierta': 'Abierta',
    'espera_piezas': 'Esperando piezas',
    'en_curso': 'En curso',
    'terminada': 'Terminada',
    'entregada': 'Entregada',
    'facturada': 'Facturada',
    'anulada': 'Anulada',
  };
  String get estadoTexto => estados[estado] ?? estado;
}
