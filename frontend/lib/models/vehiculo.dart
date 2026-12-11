class Vehiculo {
  const Vehiculo({
    required this.id,
    required this.matricula,
    this.clienteId,
    this.marca,
    this.modelo,
    this.bastidor,
    this.anio,
  });

  final int id;
  final String matricula;
  final int? clienteId;
  final String? marca;
  final String? modelo;
  final String? bastidor;
  final int? anio;

  String get descripcion =>
      [marca, modelo].whereType<String>().where((s) => s.isNotEmpty).join(' ');

  factory Vehiculo.fromJson(Map<String, dynamic> json) => Vehiculo(
    id: json['id'] as int,
    matricula: json['matricula'] as String,
    clienteId: json['cliente_id'] as int?,
    marca: json['marca'] as String?,
    modelo: json['modelo'] as String?,
    bastidor: json['bastidor'] as String?,
    anio: json['anio'] as int?,
  );
}
