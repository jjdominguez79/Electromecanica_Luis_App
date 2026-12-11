/// Los importes llegan de la API como texto ("121.00") para no perder
/// precisión. Aquí se convierten a double solo para mostrarlos; los cálculos
/// fiscales se hacen siempre en el backend.
double _importe(Object? v) => double.parse(v.toString());

class FacturaResumen {
  const FacturaResumen({
    required this.id,
    required this.serie,
    required this.numero,
    required this.fecha,
    required this.nombreCliente,
    this.nifCliente,
    this.matricula,
    required this.baseImponible,
    required this.cuotaIva,
    required this.total,
    required this.origen,
  });

  final int id;
  final String serie;
  final int numero;
  final DateTime fecha;
  final String nombreCliente;
  final String? nifCliente;
  final String? matricula;
  final double baseImponible;
  final double cuotaIva;
  final double total;
  final String origen;

  String get codigo => '$serie-$numero';

  factory FacturaResumen.fromJson(Map<String, dynamic> json) => FacturaResumen(
    id: json['id'] as int,
    serie: json['serie'] as String,
    numero: json['numero'] as int,
    fecha: DateTime.parse(json['fecha'] as String),
    nombreCliente: json['nombre_cliente'] as String,
    nifCliente: json['nif_cliente'] as String?,
    matricula: json['matricula'] as String?,
    baseImponible: _importe(json['base_imponible']),
    cuotaIva: _importe(json['cuota_iva']),
    total: _importe(json['total']),
    origen: json['origen'] as String,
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

class Factura {
  const Factura({
    required this.resumen,
    this.direccionCliente,
    required this.lineas,
  });

  final FacturaResumen resumen;
  final String? direccionCliente;
  final List<LineaFactura> lineas;

  factory Factura.fromJson(Map<String, dynamic> json) => Factura(
    resumen: FacturaResumen.fromJson(json),
    direccionCliente: json['direccion_cliente'] as String?,
    lineas: (json['lineas'] as List)
        .map((e) => LineaFactura.fromJson(e as Map<String, dynamic>))
        .toList(),
  );
}
