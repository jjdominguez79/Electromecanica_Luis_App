class Cliente {
  const Cliente({
    required this.id,
    required this.nombre,
    this.nif,
    this.direccion,
    this.poblacion,
    this.telefono,
    this.email,
    this.activo = true,
  });

  final int id;
  final String nombre;
  final String? nif;
  final String? direccion;
  final String? poblacion;
  final String? telefono;
  final String? email;
  final bool activo;

  factory Cliente.fromJson(Map<String, dynamic> json) => Cliente(
    id: json['id'] as int,
    nombre: json['nombre'] as String,
    nif: json['nif'] as String?,
    direccion: json['direccion'] as String?,
    poblacion: json['poblacion'] as String?,
    telefono: json['telefono'] as String?,
    email: json['email'] as String?,
    activo: json['activo'] as bool? ?? true,
  );
}

/// Datos para dar de alta un cliente.
class ClienteNuevo {
  const ClienteNuevo({
    required this.nombre,
    this.nif,
    this.direccion,
    this.poblacion,
    this.telefono,
    this.email,
  });

  final String nombre;
  final String? nif;
  final String? direccion;
  final String? poblacion;
  final String? telefono;
  final String? email;

  Map<String, dynamic> toJson() => {
    'nombre': nombre,
    if (nif != null) 'nif': nif,
    if (direccion != null) 'direccion': direccion,
    if (poblacion != null) 'poblacion': poblacion,
    if (telefono != null) 'telefono': telefono,
    if (email != null) 'email': email,
  };
}
