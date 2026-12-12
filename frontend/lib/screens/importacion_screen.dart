import 'dart:typed_data';

import 'package:file_picker/file_picker.dart';
import 'package:material_ui/material_ui.dart';

import '../api/api_client.dart';
import '../formato.dart';
import '../models/importacion.dart';
import 'comun.dart';

const _extensiones = ['mdb', 'accdb', 'sqlite', 'sqlite3', 'db', 'csv', 'zip'];
const _sinAsignar = '';

/// Importación de datos desde otra base de datos (solo gerente):
/// origen → correspondencia de campos → simulación → importación.
class ImportacionScreen extends StatefulWidget {
  const ImportacionScreen({super.key, required this.api, this.elegirFichero});

  final ApiClient api;

  /// Para pruebas: sustituye el diálogo de selección de fichero.
  final Future<(String, List<int>)?> Function()? elegirFichero;

  @override
  State<ImportacionScreen> createState() => _ImportacionScreenState();
}

class _ImportacionScreenState extends State<ImportacionScreen> {
  final _url = TextEditingController();
  final _serie = TextEditingController(text: 'HIST');
  List<EntidadDestino> _entidades = const [];
  OrigenImportacion? _origen;
  final Map<String, MapeoEntidad> _mapeo = {};
  ResultadoImportacion? _resultado;
  bool _simulacionVigente = false;
  bool _trabajando = false;

  ApiClient get api => widget.api;

  @override
  void initState() {
    super.initState();
    api
        .entidadesImportacion()
        .then((e) {
          if (mounted) setState(() => _entidades = e);
        })
        .catchError((_) {});
  }

  @override
  void dispose() {
    final o = _origen;
    if (o != null) api.cerrarOrigen(o.id).catchError((_) {});
    _url.dispose();
    _serie.dispose();
    super.dispose();
  }

  Future<void> _ocupado(Future<void> Function() tarea) async {
    setState(() => _trabajando = true);
    try {
      await tarea();
    } finally {
      if (mounted) setState(() => _trabajando = false);
    }
  }

  void _usarOrigen(OrigenImportacion o) {
    final anterior = _origen;
    if (anterior != null) api.cerrarOrigen(anterior.id).catchError((_) {});
    setState(() {
      _origen = o;
      _resultado = null;
      _simulacionVigente = false;
      _mapeo
        ..clear()
        ..addAll({
          for (final e in _entidades)
            e.entidad: MapeoEntidad.fromJson(
              o.mapeoSugerido[e.entidad] as Map<String, dynamic>?,
            ),
        });
    });
  }

  Future<void> _subirFichero() async {
    final elegido = widget.elegirFichero != null
        ? await widget.elegirFichero!()
        : await _dialogoFichero();
    if (elegido == null || !mounted) return;
    await _ocupado(() async {
      final o = await ejecutar(
        context,
        () =>
            api.abrirOrigenFichero(elegido.$1, Uint8List.fromList(elegido.$2)),
      );
      if (o != null) _usarOrigen(o);
    });
  }

  Future<(String, List<int>)?> _dialogoFichero() async {
    final f = await FilePicker.pickFile(
      dialogTitle: 'Base de datos a importar',
      type: FileType.custom,
      allowedExtensions: _extensiones,
    );
    if (f == null) return null;
    return (f.name, await f.readAsBytes());
  }

  Future<void> _conectarUrl() async {
    final url = _url.text.trim();
    if (url.isEmpty) return;
    await _ocupado(() async {
      final o = await ejecutar(context, () => api.abrirOrigenUrl(url));
      if (o != null) _usarOrigen(o);
    });
  }

  Map<String, dynamic> get _mapeoJson => {
    for (final e in _mapeo.entries) e.key: e.value.toJson(),
  };

  Future<void> _lanzar({required bool simular}) async {
    final o = _origen;
    if (o == null) return;
    if (!simular) {
      final ok = await showDialog<bool>(
        context: context,
        builder: (context) => AlertDialog(
          title: const Text('Importar datos'),
          content: const SizedBox(
            width: 520,
            child: Text(
              'Se grabarán los datos en la base del taller. Los clientes y '
              'vehículos existentes no se sobrescriben (solo se completan los '
              'campos vacíos) y las facturas importadas sustituyen a las de una '
              'importación anterior de la misma serie. ¿Continuar?',
            ),
          ),
          actions: [
            TextButton(
              onPressed: () => Navigator.pop(context, false),
              child: const Text('Cancelar'),
            ),
            FilledButton(
              onPressed: () => Navigator.pop(context, true),
              child: const Text('Importar'),
            ),
          ],
        ),
      );
      if (ok != true) return;
    }
    if (!mounted) return;
    await _ocupado(() async {
      final r = await ejecutar(
        context,
        () => api.importar(
          o.id,
          mapeo: _mapeoJson,
          serie: _serie.text.trim().isEmpty ? 'HIST' : _serie.text.trim(),
          simular: simular,
        ),
      );
      if (r == null) return;
      setState(() {
        _resultado = r;
        _simulacionVigente = simular;
      });
      if (!simular && mounted) {
        ScaffoldMessenger.of(context).showSnackBar(
          SnackBar(
            content: Text(
              'Importación terminada: ${r.contadores['facturas cargadas'] ?? 0} '
              'facturas, ${r.contadores['clientes creados'] ?? 0} clientes nuevos',
            ),
          ),
        );
      }
    });
  }

  void _cambiado(VoidCallback cambio) => setState(() {
    cambio();
    _simulacionVigente = false;
  });

  Future<void> _verMuestra(TablaOrigen t) async {
    final o = _origen!;
    final datos = await ejecutar(
      context,
      () => api.muestraTabla(o.id, t.nombre),
    );
    if (datos == null || !mounted) return;
    final columnas = [for (final c in datos['columnas'] as List) '$c'];
    final filas = (datos['filas'] as List).cast<Map<String, dynamic>>();
    await showDialog<void>(
      context: context,
      builder: (context) => AlertDialog(
        title: Text(
          '${t.nombre} · primeras ${filas.length} de ${t.filas} filas',
        ),
        content: SizedBox(
          width: 900,
          height: 420,
          child: SingleChildScrollView(
            child: SingleChildScrollView(
              scrollDirection: Axis.horizontal,
              child: DataTable(
                columns: [for (final c in columnas) DataColumn(label: Text(c))],
                rows: [
                  for (final f in filas)
                    DataRow(
                      cells: [
                        for (final c in columnas)
                          DataCell(Text(f[c] == null ? '' : '${f[c]}')),
                      ],
                    ),
                ],
              ),
            ),
          ),
        ),
        actions: [
          TextButton(
            onPressed: () => Navigator.pop(context),
            child: const Text('Cerrar'),
          ),
        ],
      ),
    );
  }

  @override
  Widget build(BuildContext context) {
    final o = _origen;
    return Stack(
      children: [
        ListView(
          padding: const EdgeInsets.all(16),
          children: [
            Text(
              'Importar datos de otra base de datos',
              style: Theme.of(context).textTheme.headlineSmall,
            ),
            const SizedBox(height: 4),
            const Text(
              'Admite la base Access de la aplicación anterior (.mdb/.accdb), '
              'SQLite, CSV (sueltos o en .zip) y conexión directa a PostgreSQL, '
              'MySQL/MariaDB o SQL Server. Primero se simula y se revisa el '
              'informe; después se importa.',
            ),
            const SizedBox(height: 16),
            _paso1(),
            if (o != null) ...[
              const SizedBox(height: 16),
              _paso2(o),
              const SizedBox(height: 16),
              _acciones(),
            ],
            if (_resultado != null) ...[
              const SizedBox(height: 16),
              _Informe(resultado: _resultado!),
            ],
          ],
        ),
        if (_trabajando) const LinearProgressIndicator(),
      ],
    );
  }

  Widget _paso1() {
    final o = _origen;
    return Card(
      child: Padding(
        padding: const EdgeInsets.all(16),
        child: Column(
          crossAxisAlignment: CrossAxisAlignment.start,
          children: [
            Text('1. Origen', style: Theme.of(context).textTheme.titleMedium),
            const SizedBox(height: 8),
            Wrap(
              spacing: 12,
              runSpacing: 12,
              crossAxisAlignment: WrapCrossAlignment.center,
              children: [
                FilledButton.icon(
                  onPressed: _trabajando ? null : _subirFichero,
                  icon: const Icon(Icons.upload_file),
                  label: const Text('Subir fichero'),
                ),
                const Text('o bien'),
                SizedBox(
                  width: 460,
                  child: TextField(
                    controller: _url,
                    decoration: const InputDecoration(
                      labelText: 'Dirección de la base de datos',
                      hintText:
                          'postgresql+psycopg://usuario:clave@servidor/base',
                    ),
                    onSubmitted: (_) => _conectarUrl(),
                  ),
                ),
                OutlinedButton.icon(
                  onPressed: _trabajando ? null : _conectarUrl,
                  icon: const Icon(Icons.link),
                  label: const Text('Conectar'),
                ),
              ],
            ),
            if (o != null) ...[
              const Divider(height: 24),
              Text('${o.descripcion} (${o.tipo})'),
              if (o.plantilla == 'aplicacion_anterior')
                const Padding(
                  padding: EdgeInsets.only(top: 4),
                  child: Chip(
                    avatar: Icon(Icons.check_circle),
                    label: Text(
                      'Reconocida la estructura de la aplicación anterior',
                    ),
                  ),
                ),
              const SizedBox(height: 8),
              Wrap(
                spacing: 8,
                runSpacing: 8,
                children: [
                  for (final t in o.tablas)
                    ActionChip(
                      avatar: const Icon(Icons.table_chart, size: 18),
                      label: Text('${t.nombre} (${t.filas})'),
                      tooltip: 'Ver las primeras filas',
                      onPressed: () => _verMuestra(t),
                    ),
                ],
              ),
            ],
          ],
        ),
      ),
    );
  }

  Widget _paso2(OrigenImportacion o) {
    return Card(
      child: Padding(
        padding: const EdgeInsets.all(16),
        child: Column(
          crossAxisAlignment: CrossAxisAlignment.start,
          children: [
            Text(
              '2. Correspondencia de campos',
              style: Theme.of(context).textTheme.titleMedium,
            ),
            const Text(
              'Elige la tabla de origen de cada bloque y la columna de cada '
              'campo. Los marcados con * son obligatorios.',
            ),
            for (final e in _entidades) _entidad(o, e),
          ],
        ),
      ),
    );
  }

  Widget _entidad(OrigenImportacion o, EntidadDestino e) {
    final m = _mapeo.putIfAbsent(e.entidad, MapeoEntidad.new);
    final tabla = o.tabla(m.tabla);
    return ExpansionTile(
      key: PageStorageKey('${o.id}-${e.entidad}'),
      initiallyExpanded: m.tabla != null,
      title: Text(e.etiqueta),
      subtitle: Text(
        m.tabla == null
            ? 'No se importa'
            : 'Tabla ${m.tabla}: ${m.campos.length} campos asignados',
      ),
      childrenPadding: const EdgeInsets.fromLTRB(16, 0, 16, 16),
      expandedCrossAxisAlignment: CrossAxisAlignment.start,
      children: [
        Align(
          alignment: Alignment.centerLeft,
          child: SizedBox(
            width: 360,
            child: DropdownButtonFormField<String>(
              initialValue: m.tabla ?? _sinAsignar,
              decoration: const InputDecoration(labelText: 'Tabla de origen'),
              items: [
                const DropdownMenuItem(
                  value: _sinAsignar,
                  child: Text('— No importar —'),
                ),
                for (final t in o.tablas)
                  DropdownMenuItem(value: t.nombre, child: Text(t.nombre)),
              ],
              onChanged: (v) => _cambiado(() {
                m.tabla = (v == null || v.isEmpty) ? null : v;
                m.campos.clear();
              }),
            ),
          ),
        ),
        if (tabla != null)
          Wrap(
            spacing: 16,
            runSpacing: 4,
            children: [
              for (final c in e.campos)
                SizedBox(
                  width: 260,
                  child: DropdownButtonFormField<String>(
                    key: ValueKey(
                      '${o.id}-${e.entidad}-${m.tabla}-${c.nombre}',
                    ),
                    initialValue: tabla.columnas.contains(m.campos[c.nombre])
                        ? m.campos[c.nombre]
                        : _sinAsignar,
                    isExpanded: true,
                    decoration: InputDecoration(
                      labelText: c.obligatorio ? '${c.etiqueta} *' : c.etiqueta,
                    ),
                    items: [
                      const DropdownMenuItem(
                        value: _sinAsignar,
                        child: Text('—'),
                      ),
                      for (final col in tabla.columnas)
                        DropdownMenuItem(value: col, child: Text(col)),
                    ],
                    onChanged: (v) => _cambiado(() {
                      if (v == null || v.isEmpty) {
                        m.campos.remove(c.nombre);
                      } else {
                        m.campos[c.nombre] = v;
                      }
                    }),
                  ),
                ),
            ],
          ),
      ],
    );
  }

  Widget _acciones() {
    return Card(
      child: Padding(
        padding: const EdgeInsets.all(16),
        child: Wrap(
          spacing: 12,
          runSpacing: 12,
          crossAxisAlignment: WrapCrossAlignment.center,
          children: [
            SizedBox(
              width: 220,
              child: TextField(
                controller: _serie,
                decoration: const InputDecoration(
                  labelText: 'Serie para facturas sin serie',
                  helperText: 'Histórico: HIST',
                ),
                onChanged: (_) => setState(() => _simulacionVigente = false),
              ),
            ),
            OutlinedButton.icon(
              onPressed: _trabajando ? null : () => _lanzar(simular: true),
              icon: const Icon(Icons.fact_check),
              label: const Text('3. Simular y revisar'),
            ),
            FilledButton.icon(
              onPressed: _trabajando || !_simulacionVigente
                  ? null
                  : () => _lanzar(simular: false),
              icon: const Icon(Icons.download_done),
              label: const Text('4. Importar'),
            ),
            if (!_simulacionVigente)
              const Text('Simula antes de importar para revisar el informe.'),
          ],
        ),
      ),
    );
  }
}

class _Informe extends StatelessWidget {
  const _Informe({required this.resultado});

  final ResultadoImportacion resultado;

  @override
  Widget build(BuildContext context) {
    final r = resultado;
    final tema = Theme.of(context);
    final contadores = r.contadores.entries
        .where((e) => !e.key.startsWith('incidencia: '))
        .toList();
    final porTipo = r.contadores.entries
        .where((e) => e.key.startsWith('incidencia: '))
        .toList();
    return Card(
      child: Padding(
        padding: const EdgeInsets.all(16),
        child: Column(
          crossAxisAlignment: CrossAxisAlignment.start,
          children: [
            Text(
              r.simulacion
                  ? 'Resultado de la simulación (no se ha grabado nada)'
                  : 'Importación realizada',
              style: tema.textTheme.titleMedium,
            ),
            const SizedBox(height: 8),
            Wrap(
              spacing: 8,
              runSpacing: 8,
              children: [
                for (final e in contadores)
                  Chip(label: Text('${e.key}: ${e.value}')),
              ],
            ),
            if (r.cuadre.isNotEmpty) ...[
              const SizedBox(height: 12),
              Text(
                'Cuadre de facturas por ejercicio (compáralo con el programa de origen)',
                style: tema.textTheme.titleSmall,
              ),
              DataTable(
                columns: const [
                  DataColumn(label: Text('Ejercicio')),
                  DataColumn(label: Text('Facturas'), numeric: true),
                  DataColumn(label: Text('Base'), numeric: true),
                  DataColumn(label: Text('IVA'), numeric: true),
                  DataColumn(label: Text('Total'), numeric: true),
                ],
                rows: [
                  for (final c in r.cuadre)
                    DataRow(
                      cells: [
                        DataCell(Text('${c['ejercicio']}')),
                        DataCell(Text('${c['facturas']}')),
                        DataCell(Text(euros(double.parse('${c['base']}')))),
                        DataCell(Text(euros(double.parse('${c['iva']}')))),
                        DataCell(Text(euros(double.parse('${c['total']}')))),
                      ],
                    ),
                ],
              ),
            ],
            const SizedBox(height: 12),
            Text(
              r.totalIncidencias == 0
                  ? 'Sin incidencias'
                  : 'Incidencias: ${r.totalIncidencias}'
                        '${r.totalIncidencias > r.incidencias.length ? ' (se muestran ${r.incidencias.length})' : ''}',
              style: tema.textTheme.titleSmall,
            ),
            if (porTipo.isNotEmpty)
              Wrap(
                spacing: 8,
                children: [
                  for (final e in porTipo)
                    Chip(
                      backgroundColor: tema.colorScheme.errorContainer,
                      label: Text(
                        '${e.key.substring('incidencia: '.length)}: ${e.value}',
                      ),
                    ),
                ],
              ),
            for (final i in r.incidencias)
              ListTile(
                dense: true,
                leading: const Icon(Icons.warning_amber),
                title: Text('${i['tipo']} · ${i['referencia']}'),
                subtitle: Text('${i['detalle']}'),
              ),
          ],
        ),
      ),
    );
  }
}
