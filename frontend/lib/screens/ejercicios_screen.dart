import 'package:material_ui/material_ui.dart';

import '../api/api_client.dart';
import 'comun.dart';

const _tiposDocumento = {
  'resguardo': 'Resguardos',
  'presupuesto': 'Presupuestos',
  'orden': 'Órdenes de reparación',
  'factura': 'Facturas ordinarias',
  'factura_simplificada': 'Facturas simplificadas',
  'factura_rectificativa': 'Facturas rectificativas',
};

class EjerciciosScreen extends StatefulWidget {
  const EjerciciosScreen({super.key, required this.api});

  final ApiClient api;

  @override
  State<EjerciciosScreen> createState() => _EjerciciosScreenState();
}

class _EjerciciosScreenState extends State<EjerciciosScreen> {
  late Future<List<Map<String, dynamic>>> _datos = widget.api.ejercicios();

  void _recargar() => setState(() => _datos = widget.api.ejercicios());

  Future<void> _abrirNuevo() async {
    final texto = await pedirTexto(
      context,
      titulo: 'Abrir ejercicio',
      etiqueta: 'Año',
      inicial: '${DateTime.now().year}',
    );
    if (texto == null || !mounted) return;
    final anio = int.tryParse(texto);
    if (anio == null) {
      ScaffoldMessenger.of(context)
          .showSnackBar(const SnackBar(content: Text('Indica un año válido')));
      return;
    }
    final r = await ejecutar(context, () => widget.api.abrirEjercicio(anio));
    if (r != null && mounted) _recargar();
  }

  Future<void> _cambiarEstado(Map<String, dynamic> e) async {
    final abrir = e['estado'] != 'abierto';
    final confirmado = await confirmar(
      context,
      abrir
          ? '¿Reabrir el ejercicio ${e['anio']}?'
          : '¿Cerrar el ejercicio ${e['anio']}? Ya no se podrán emitir facturas con fechas de ese año.',
    );
    if (!confirmado || !mounted) {
      return;
    }
    final r = await ejecutar(
      context,
      () => widget.api.cambiarEstadoEjercicio(e['anio'] as int, abrir),
    );
    if (r != null && mounted) _recargar();
  }

  Future<void> _nuevaSerie(int anio) async {
    final codigo = TextEditingController();
    final descripcion = TextEditingController();
    var tipo = 'factura';
    final ok = await showDialog<bool>(
      context: context,
      builder: (context) => StatefulBuilder(
        builder: (context, setState) => AlertDialog(
          title: Text('Nueva serie · $anio'),
          content: SizedBox(
            width: 430,
            child: Column(
              mainAxisSize: MainAxisSize.min,
              children: [
                DropdownButtonFormField<String>(
                  initialValue: tipo,
                  decoration: const InputDecoration(
                    labelText: 'Tipo de documento',
                  ),
                  items: [
                    for (final t in _tiposDocumento.entries)
                      DropdownMenuItem(value: t.key, child: Text(t.value)),
                  ],
                  onChanged: (v) => setState(() => tipo = v!),
                ),
                TextField(
                  controller: codigo,
                  textCapitalization: TextCapitalization.characters,
                  decoration: const InputDecoration(
                    labelText: 'Código (p. ej. B)',
                    helperText: 'El año se añadirá al número: B2027/00001',
                  ),
                ),
                TextField(
                  controller: descripcion,
                  decoration: const InputDecoration(labelText: 'Descripción'),
                ),
              ],
            ),
          ),
          actions: [
            TextButton(
              onPressed: () => Navigator.pop(context, false),
              child: const Text('Cancelar'),
            ),
            FilledButton(
              onPressed: () => Navigator.pop(context, true),
              child: const Text('Crear'),
            ),
          ],
        ),
      ),
    );
    if (ok != true || !mounted) return;
    final r = await ejecutar(
      context,
      () => widget.api.crearSerie(
        anio,
        tipo: tipo,
        codigo: codigo.text.trim().toUpperCase(),
        descripcion: descripcion.text.trim().isEmpty
            ? null
            : descripcion.text.trim(),
      ),
    );
    if (r != null && mounted) _recargar();
  }

  Future<void> _activar(
    int anio,
    Map<String, dynamic> serie,
    bool valor,
  ) async {
    final r = await ejecutar(
      context,
      () => widget.api.actualizarSerie(anio, serie['id'] as int, {
        'activa': valor,
      }),
    );
    if (r != null && mounted) _recargar();
  }

  Future<void> _editarDescripcion(int anio, Map<String, dynamic> serie) async {
    final descripcion = await pedirTexto(
      context,
      titulo: 'Descripción de la serie ${serie['codigo']}$anio',
      etiqueta: 'Descripción',
      inicial: serie['descripcion'] as String? ?? '',
    );
    if (descripcion == null || !mounted) return;
    final r = await ejecutar(
      context,
      () => widget.api.actualizarSerie(anio, serie['id'] as int, {
        'descripcion': descripcion.isEmpty ? null : descripcion,
      }),
    );
    if (r != null && mounted) _recargar();
  }

  @override
  Widget build(BuildContext context) => Column(
    children: [
      ListTile(
        title: const Text('Ejercicios y series'),
        subtitle: const Text(
          'Cada año debe abrirse antes de emitir su primera factura.',
        ),
        trailing: FilledButton.icon(
          onPressed: _abrirNuevo,
          icon: const Icon(Icons.add),
          label: const Text('Abrir ejercicio'),
        ),
      ),
      Expanded(
        child: FutureBuilder<List<Map<String, dynamic>>>(
          future: _datos,
          builder: (context, snapshot) {
            if (snapshot.hasError) {
              return Center(
                child: TextButton(
                  onPressed: _recargar,
                  child: Text('${snapshot.error}. Reintentar'),
                ),
              );
            }
            if (!snapshot.hasData) {
              return const Center(child: CircularProgressIndicator());
            }
            if (snapshot.data!.isEmpty) {
              return const Center(
                child: Text(
                  'No hay ejercicios. Abre el primero para poder facturar.',
                ),
              );
            }
            return ListView(
              padding: const EdgeInsets.all(12),
              children: [
                for (final e in snapshot.data!)
                  Card(
                    child: ExpansionTile(
                      initiallyExpanded: e == snapshot.data!.first,
                      leading: Icon(
                        e['estado'] == 'abierto' ? Icons.lock_open : Icons.lock,
                        color: e['estado'] == 'abierto' ? Colors.green : null,
                      ),
                      title: Text('Ejercicio ${e['anio']}'),
                      subtitle: Text(
                        e['estado'] == 'abierto' ? 'Abierto' : 'Cerrado',
                      ),
                      trailing: Wrap(
                        spacing: 8,
                        children: [
                          TextButton(
                            onPressed: () => _cambiarEstado(e),
                            child: Text(
                              e['estado'] == 'abierto' ? 'Cerrar' : 'Reabrir',
                            ),
                          ),
                          FilledButton.tonalIcon(
                            onPressed: () => _nuevaSerie(e['anio'] as int),
                            icon: const Icon(Icons.playlist_add),
                            label: const Text('Nueva serie'),
                          ),
                        ],
                      ),
                      children: [
                        for (final s in e['series'] as List<dynamic>)
                          SwitchListTile(
                            value: s['activa'] as bool,
                            onChanged: (v) => _activar(
                              e['anio'] as int,
                              s as Map<String, dynamic>,
                              v,
                            ),
                            secondary: IconButton(
                              tooltip: 'Editar descripción',
                              icon: const Icon(Icons.edit),
                              onPressed: () => _editarDescripcion(
                                e['anio'] as int,
                                s as Map<String, dynamic>,
                              ),
                            ),
                            title: Text(
                              '${s['codigo']}${e['anio']} · ${_tiposDocumento[s['tipo_documento']] ?? s['tipo_documento']}',
                            ),
                            subtitle: Text(
                              '${s['descripcion'] ?? ''}${(s['ultimo_numero'] as int) > 0 ? ' · Último número: ${s['ultimo_numero']}' : ' · Sin utilizar'}',
                            ),
                          ),
                      ],
                    ),
                  ),
              ],
            );
          },
        ),
      ),
    ],
  );
}
