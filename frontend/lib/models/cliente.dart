import 'factura.dart';
import 'taller.dart';
import 'vehiculo.dart';

class Cliente {
  const Cliente({
    required this.id,
    required this.nombre,
    this.nif,
    this.tipo = 'particular',
    this.direccion,
    this.codigoPostal,
    this.poblacion,
    this.provincia,
    this.telefono,
    this.email,
    this.formaPago,
    this.diasPago = 0,
    this.notas,
    this.activo = true,
  });

  final int id;
  final String nombre;
  final String? nif;
  final String tipo;
  final String? direccion;
  final String? codigoPostal;
  final String? poblacion;
  final String? provincia;
  final String? telefono;
  final String? email;
  final String? formaPago;
  final int diasPago;
  final String? notas;
  final bool activo;

  String get domicilio => [
    direccion,
    [codigoPostal, poblacion].whereType<String>().join(' '),
    provincia,
  ].whereType<String>().where((s) => s.isNotEmpty).join(', ');

  factory Cliente.fromJson(Map<String, dynamic> json) => Cliente(
    id: json['id'] as int,
    nombre: json['nombre'] as String,
    nif: json['nif'] as String?,
    tipo: json['tipo'] as String? ?? 'particular',
    direccion: json['direccion'] as String?,
    codigoPostal: json['codigo_postal'] as String?,
    poblacion: json['poblacion'] as String?,
    provincia: json['provincia'] as String?,
    telefono: json['telefono'] as String?,
    email: json['email'] as String?,
    formaPago: json['forma_pago'] as String?,
    diasPago: json['dias_pago'] as int? ?? 0,
    notas: json['notas'] as String?,
    activo: json['activo'] as bool? ?? true,
  );
}

class ClienteNuevo {
  const ClienteNuevo({
    required this.nombre,
    this.nif,
    this.tipo = 'particular',
    this.direccion,
    this.codigoPostal,
    this.poblacion,
    this.provincia,
    this.telefono,
    this.email,
    this.formaPago,
    this.diasPago = 0,
    this.notas,
  });

  factory ClienteNuevo.desde(Cliente c) => ClienteNuevo(
    nombre: c.nombre,
    nif: c.nif,
    tipo: c.tipo,
    direccion: c.direccion,
    codigoPostal: c.codigoPostal,
    poblacion: c.poblacion,
    provincia: c.provincia,
    telefono: c.telefono,
    email: c.email,
    formaPago: c.formaPago,
    diasPago: c.diasPago,
    notas: c.notas,
  );

  final String nombre;
  final String? nif;
  final String tipo;
  final String? direccion;
  final String? codigoPostal;
  final String? poblacion;
  final String? provincia;
  final String? telefono;
  final String? email;
  final String? formaPago;
  final int diasPago;
  final String? notas;

  Map<String, dynamic> toJson() => {
    'nombre': nombre,
    'nif': nif,
    'tipo': tipo,
    'direccion': direccion,
    'codigo_postal': codigoPostal,
    'poblacion': poblacion,
    'provincia': provincia,
    'telefono': telefono,
    'email': email,
    'forma_pago': formaPago,
    'dias_pago': diasPago,
    'notas': notas,
  };
}

class ComunicacionCliente {
  const ComunicacionCliente(this.j);
  final Map<String, dynamic> j;

  int get id => j['id'] as int;
  String get canal => j['canal'] as String;
  String get destinatario => j['destinatario'] as String;
  String? get asunto => j['asunto'] as String?;
  String? get mensaje => j['mensaje'] as String?;
  String get estado => j['estado'] as String? ?? 'iniciada';
  DateTime get fecha => DateTime.parse(j['fecha'] as String).toLocal();
}

class FichaCliente {
  const FichaCliente({
    required this.cliente,
    required this.vehiculos,
    required this.presupuestos,
    required this.facturas,
    required this.cobros,
    required this.comunicaciones,
  });

  final Cliente cliente;
  final List<Vehiculo> vehiculos;
  final List<Presupuesto> presupuestos;
  final List<FacturaResumen> facturas;
  final List<Cobro> cobros;
  final List<ComunicacionCliente> comunicaciones;

  factory FichaCliente.fromJson(Map<String, dynamic> j) => FichaCliente(
    cliente: Cliente.fromJson(j['cliente'] as Map<String, dynamic>),
    vehiculos: [
      for (final v in j['vehiculos'] as List)
        Vehiculo.fromJson(v as Map<String, dynamic>),
    ],
    presupuestos: [
      for (final p in j['presupuestos'] as List)
        Presupuesto(p as Map<String, dynamic>),
    ],
    facturas: [
      for (final f in j['facturas'] as List)
        FacturaResumen.fromJson(f as Map<String, dynamic>),
    ],
    cobros: [
      for (final c in j['cobros'] as List) Cobro(c as Map<String, dynamic>),
    ],
    comunicaciones: [
      for (final c in j['comunicaciones'] as List)
        ComunicacionCliente(c as Map<String, dynamic>),
    ],
  );
}
