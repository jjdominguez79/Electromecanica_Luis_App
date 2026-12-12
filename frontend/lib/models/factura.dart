/// Los importes llegan de la API como texto ("121.00") para no perder
/// precisión. Aquí se convierten a double solo para mostrarlos; los cálculos
/// fiscales se hacen siempre en el backend.
double _importe(Object? v) => v == null ? 0 : double.parse(v.toString());
DateTime? _fecha(Object? v) =>
    v == null ? null : DateTime.parse(v as String).toLocal();

const tiposFactura = {
  'ordinaria': 'Factura',
  'simplificada': 'Factura simplificada',
  'rectificativa': 'Rectificativa',
};

const estadosCobro = {
  'pendiente': 'Pendiente de cobro',
  'parcial': 'Cobrada en parte',
  'cobrada': 'Cobrada',
  'no_aplica': 'Histórica',
};

const estadosVerifactu = {
  'pendiente': 'Verifactu: pendiente de envío',
  'correcto': 'Verifactu: registrada en la AEAT',
  'aceptado_con_errores': 'Verifactu: aceptada con errores',
  'incorrecto': 'Verifactu: rechazada',
  'subsanado': 'Verifactu: subsanada',
};

const mediosPago = {
  'efectivo': 'Efectivo',
  'tarjeta': 'Tarjeta',
  'transferencia': 'Transferencia',
  'bizum': 'Bizum',
  'domiciliacion': 'Domiciliación',
  'compensacion': 'Compensación',
};

const causasRectificacion = {
  'R1':
      'R1 · Error fundado en derecho o art. 80 Uno, Dos y Seis LIVA '
      '(devoluciones, descuentos, operación sin efecto)',
  'R2': 'R2 · Concurso del destinatario (art. 80 Tres)',
  'R3': 'R3 · Crédito incobrable (art. 80 Cuatro)',
  'R4': 'R4 · Resto de causas',
};

class FacturaResumen {
  const FacturaResumen({
    required this.id,
    required this.serie,
    required this.numero,
    required this.codigo,
    required this.fecha,
    required this.tipo,
    required this.estado,
    required this.nombreCliente,
    this.nifCliente,
    this.matricula,
    required this.baseImponible,
    required this.cuotaIva,
    required this.total,
    required this.origen,
    required this.importeCobrado,
    required this.pendiente,
    required this.estadoCobro,
    this.estadoVerifactu,
  });

  final int id;
  final String serie;
  final int numero;
  final String codigo;
  final DateTime fecha;
  final String tipo;
  final String estado;
  final String nombreCliente;
  final String? nifCliente;
  final String? matricula;
  final double baseImponible;
  final double cuotaIva;
  final double total;
  final String origen;
  final double importeCobrado;
  final double pendiente;
  final String estadoCobro;
  final String? estadoVerifactu;

  bool get historica => origen == 'legacy';
  bool get rectificable => tipo != 'rectificativa' && estado != 'anulada';

  factory FacturaResumen.fromJson(Map<String, dynamic> json) => FacturaResumen(
    id: json['id'] as int,
    serie: json['serie'] as String,
    numero: json['numero'] as int,
    codigo: json['codigo'] as String? ?? '${json['serie']}-${json['numero']}',
    fecha: DateTime.parse(json['fecha'] as String),
    tipo: json['tipo'] as String? ?? 'ordinaria',
    estado: json['estado'] as String? ?? 'emitida',
    nombreCliente: json['nombre_cliente'] as String,
    nifCliente: json['nif_cliente'] as String?,
    matricula: json['matricula'] as String?,
    baseImponible: _importe(json['base_imponible']),
    cuotaIva: _importe(json['cuota_iva']),
    total: _importe(json['total']),
    origen: json['origen'] as String,
    importeCobrado: _importe(json['importe_cobrado']),
    pendiente: _importe(json['pendiente']),
    estadoCobro: json['estado_cobro'] as String? ?? 'no_aplica',
    estadoVerifactu: json['estado_verifactu'] as String?,
  );
}

class LineaFactura {
  const LineaFactura({
    required this.descripcion,
    this.codigo,
    required this.cantidad,
    required this.precioUnitario,
    required this.tipoIva,
    required this.importe,
  });

  final String descripcion;
  final String? codigo;
  final double cantidad;
  final double precioUnitario;
  final double tipoIva;
  final double importe;

  factory LineaFactura.fromJson(Map<String, dynamic> json) => LineaFactura(
    descripcion: json['descripcion'] as String,
    codigo: json['codigo'] as String?,
    cantidad: _importe(json['cantidad']),
    precioUnitario: _importe(json['precio_unitario']),
    tipoIva: _importe(json['tipo_iva']),
    importe: _importe(json['importe']),
  );
}

class Cobro {
  const Cobro(this.j);

  final Map<String, dynamic> j;

  int get id => j['id'] as int;
  DateTime get fecha => DateTime.parse(j['fecha'] as String);
  double get importe => _importe(j['importe']);
  String get medio => j['medio'] as String;
  String? get referencia => j['referencia'] as String?;
  bool get anulado => j['anulado'] as bool? ?? false;
}

class RegistroVerifactu {
  const RegistroVerifactu(this.j);

  final Map<String, dynamic> j;

  int get id => j['id'] as int;
  String get estado => j['estado'] as String;
  String get tipoFactura => j['tipo_factura'] as String? ?? '';
  String get huella => j['huella'] as String;
  bool get subsanacion => j['subsanacion'] as bool? ?? false;
  int? get codigoError => j['codigo_error'] as int?;
  String? get descripcionError => j['descripcion_error'] as String?;
  DateTime? get creado => _fecha(j['creado_en']);
  bool get subsanable =>
      estado == 'incorrecto' || estado == 'aceptado_con_errores';
}

class Factura {
  const Factura({
    required this.resumen,
    this.direccionCliente,
    required this.lineas,
    this.cobros = const [],
    this.registros = const [],
    this.rectificativas = const [],
    this.urlQr,
    this.motivoRectificacion,
    this.facturaRectificadaId,
    this.ordenId,
    this.formaPago,
    this.vencimiento,
  });

  final FacturaResumen resumen;
  final String? direccionCliente;
  final List<LineaFactura> lineas;
  final List<Cobro> cobros;
  final List<RegistroVerifactu> registros;
  final List<FacturaResumen> rectificativas;
  final String? urlQr;
  final String? motivoRectificacion;
  final int? facturaRectificadaId;
  final int? ordenId;
  final String? formaPago;
  final DateTime? vencimiento;

  factory Factura.fromJson(Map<String, dynamic> json) => Factura(
    resumen: FacturaResumen.fromJson(json),
    direccionCliente: json['direccion_cliente'] as String?,
    lineas: (json['lineas'] as List)
        .map((e) => LineaFactura.fromJson(e as Map<String, dynamic>))
        .toList(),
    cobros: [
      for (final c in (json['cobros'] as List? ?? []))
        Cobro(c as Map<String, dynamic>),
    ],
    registros: [
      for (final r in (json['registros_verifactu'] as List? ?? []))
        RegistroVerifactu(r as Map<String, dynamic>),
    ],
    rectificativas: [
      for (final r in (json['rectificativas'] as List? ?? []))
        FacturaResumen.fromJson(r as Map<String, dynamic>),
    ],
    urlQr: json['url_qr'] as String?,
    motivoRectificacion: json['motivo_rectificacion'] as String?,
    facturaRectificadaId: json['factura_rectificada_id'] as int?,
    ordenId: json['orden_reparacion_id'] as int?,
    formaPago: json['forma_pago'] as String?,
    vencimiento: json['fecha_vencimiento'] == null
        ? null
        : DateTime.parse(json['fecha_vencimiento'] as String),
  );
}

/// Caja: sesión (apertura y cierre con arqueo) y sus movimientos.
class SesionCaja {
  const SesionCaja(this.j);

  final Map<String, dynamic> j;

  int get id => j['id'] as int;
  DateTime get abierta => _fecha(j['abierta_en'])!;
  DateTime? get cerrada => _fecha(j['cerrada_en']);
  double get saldoInicial => _importe(j['saldo_inicial']);
  double get saldoActual => _importe(j['saldo_actual']);
  double? get saldoContado =>
      j['saldo_contado'] == null ? null : _importe(j['saldo_contado']);
  double? get descuadre =>
      j['descuadre'] == null ? null : _importe(j['descuadre']);
  String? get observaciones => j['observaciones'] as String?;
  List<MovimientoCaja> get movimientos => [
    for (final m in (j['movimientos'] as List? ?? []))
      MovimientoCaja(m as Map<String, dynamic>),
  ];
  Map<String, double> get resumenMedios => {
    for (final e in ((j['resumen_medios'] as Map?) ?? {}).entries)
      e.key as String: _importe(e.value),
  };
}

class MovimientoCaja {
  const MovimientoCaja(this.j);

  final Map<String, dynamic> j;

  DateTime get fecha => _fecha(j['fecha'])!;
  String get tipo => j['tipo'] as String;
  String get concepto => j['concepto'] as String;
  double get importe => _importe(j['importe']);
}
