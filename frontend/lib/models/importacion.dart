/// Importación de datos desde otra base de datos.
library;

class TablaOrigen {
  const TablaOrigen(this.nombre, this.columnas, this.filas);

  final String nombre;
  final List<String> columnas;
  final int filas;

  factory TablaOrigen.fromJson(Map<String, dynamic> j) => TablaOrigen(
    j['nombre'] as String,
    [for (final c in j['columnas'] as List) '$c'],
    j['filas'] as int,
  );
}

class OrigenImportacion {
  const OrigenImportacion({
    required this.id,
    required this.tipo,
    required this.descripcion,
    required this.tablas,
    required this.mapeoSugerido,
  });

  final String id;
  final String tipo;
  final String descripcion;
  final List<TablaOrigen> tablas;
  final Map<String, dynamic> mapeoSugerido;

  /// Nombre de la plantilla reconocida (p. ej. la aplicación Access anterior).
  String? get plantilla => mapeoSugerido['plantilla'] as String?;

  TablaOrigen? tabla(String? nombre) {
    for (final t in tablas) {
      if (t.nombre == nombre) return t;
    }
    return null;
  }

  factory OrigenImportacion.fromJson(Map<String, dynamic> j) =>
      OrigenImportacion(
        id: j['id'] as String,
        tipo: j['tipo'] as String,
        descripcion: j['descripcion'] as String,
        tablas: [
          for (final t in j['tablas'] as List)
            TablaOrigen.fromJson(t as Map<String, dynamic>),
        ],
        mapeoSugerido: j['mapeo_sugerido'] as Map<String, dynamic>,
      );
}

class CampoDestino {
  const CampoDestino(this.nombre, this.etiqueta, this.obligatorio);

  final String nombre;
  final String etiqueta;
  final bool obligatorio;
}

class EntidadDestino {
  const EntidadDestino(this.entidad, this.etiqueta, this.campos);

  final String entidad;
  final String etiqueta;
  final List<CampoDestino> campos;

  factory EntidadDestino.fromJson(Map<String, dynamic> j) =>
      EntidadDestino(j['entidad'] as String, j['etiqueta'] as String, [
        for (final c in (j['campos'] as List).cast<Map<String, dynamic>>())
          CampoDestino(
            c['nombre'] as String,
            c['etiqueta'] as String,
            c['obligatorio'] as bool,
          ),
      ]);
}

/// Tabla de origen elegida para una entidad y columna asignada a cada campo.
class MapeoEntidad {
  MapeoEntidad({this.tabla, Map<String, String>? campos})
    : campos = campos ?? {};

  String? tabla;
  final Map<String, String> campos;

  factory MapeoEntidad.fromJson(Map<String, dynamic>? j) => j == null
      ? MapeoEntidad()
      : MapeoEntidad(
          tabla: j['tabla'] as String?,
          campos: {
            for (final e in (j['campos'] as Map<String, dynamic>).entries)
              if (e.value != null) e.key: '${e.value}',
          },
        );

  Map<String, dynamic>? toJson() =>
      tabla == null ? null : {'tabla': tabla, 'campos': campos};
}

class ResultadoImportacion {
  const ResultadoImportacion({
    required this.simulacion,
    required this.contadores,
    required this.cuadre,
    required this.totalIncidencias,
    required this.incidencias,
  });

  final bool simulacion;
  final Map<String, int> contadores;
  final List<Map<String, dynamic>> cuadre;
  final int totalIncidencias;
  final List<Map<String, dynamic>> incidencias;

  factory ResultadoImportacion.fromJson(Map<String, dynamic> j) =>
      ResultadoImportacion(
        simulacion: j['simulacion'] as bool,
        contadores: {
          for (final e in (j['contadores'] as Map<String, dynamic>).entries)
            e.key: e.value as int,
        },
        cuadre: (j['cuadre'] as List).cast<Map<String, dynamic>>(),
        totalIncidencias: j['total_incidencias'] as int,
        incidencias: (j['incidencias'] as List).cast<Map<String, dynamic>>(),
      );
}
