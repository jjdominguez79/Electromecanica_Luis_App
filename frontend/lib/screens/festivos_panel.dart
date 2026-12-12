import 'package:material_ui/material_ui.dart';

import '../api/api_client.dart';
import 'comun.dart';

const _ambitos = {
  'nacional': 'Nacional',
  'autonomico': 'Autonómico',
  'local': 'Local',
};

/// Festivos que no cuentan como días hábiles (validez de presupuestos y
/// estancia del vehículo). Los dos locales los fija cada ayuntamiento.
class FestivosPanel extends StatefulWidget {
  const FestivosPanel({super.key, required this.api, this.comunidad});

  final ApiClient api;
  final String? comunidad;

  @override
  State<FestivosPanel> createState() => _FestivosPanelState();
}

class _FestivosPanelState extends State<FestivosPanel> {
  int _anio = DateTime.now().year + (DateTime.now().month == 12 ? 1 : 0);
  List<Map<String, dynamic>> _festivos = [];
  List<Map<String, dynamic>> _predefinidos = [];

  @override
  void initState() {
    super.initState();
    _cargar();
  }

  Future<void> _cargar() async {
    final r = await ejecutar(
      context,
      () async => (
        await widget.api.festivos(_anio),
        await widget.api.calendariosPredefinidos(),
      ),
    );
    if (r != null && mounted) {
      setState(() {
        _festivos = r.$1;
        _predefinidos = r.$2;
      });
    }
  }

  Future<void> _hacer(Future<Object?> Function() f) async {
    await ejecutar(context, f);
    await _cargar();
  }

  Future<void> _nuevo() async {
    final fecha = await showDatePicker(
      context: context,
      firstDate: DateTime(_anio),
      lastDate: DateTime(_anio, 12, 31),
      initialDate: DateTime(_anio),
    );
    if (fecha == null || !mounted) return;
    final nombre = await pedirTexto(
      context,
      titulo: 'Festivo local',
      etiqueta: 'Descripción (p. ej. fiesta patronal)',
    );
    if (nombre == null || nombre.isEmpty) return;
    final iso =
        '${fecha.year}-${fecha.month.toString().padLeft(2, '0')}-${fecha.day.toString().padLeft(2, '0')}';
    await _hacer(() => widget.api.crearFestivo(iso, nombre, 'local'));
  }

  @override
  Widget build(BuildContext context) {
    final disponible = _predefinidos.firstWhere(
      (p) => p['comunidad'] == widget.comunidad && p['anio'] == _anio,
      orElse: () => {},
    );
    return Card(
      child: Padding(
        padding: const EdgeInsets.all(16),
        child: Column(
          crossAxisAlignment: CrossAxisAlignment.start,
          children: [
            Row(
              children: [
                Expanded(
                  child: Text(
                    'Festivos (días inhábiles)',
                    style: Theme.of(context).textTheme.titleMedium,
                  ),
                ),
                IconButton(
                  onPressed: () {
                    setState(() => _anio--);
                    _cargar();
                  },
                  icon: const Icon(Icons.chevron_left),
                ),
                Text('$_anio'),
                IconButton(
                  onPressed: () {
                    setState(() => _anio++);
                    _cargar();
                  },
                  icon: const Icon(Icons.chevron_right),
                ),
              ],
            ),
            Wrap(
              spacing: 8,
              children: [
                if (disponible.isNotEmpty)
                  OutlinedButton.icon(
                    onPressed: () => _hacer(
                      () => widget.api.cargarFestivos(widget.comunidad!, _anio),
                    ),
                    icon: const Icon(Icons.event_available),
                    label: Text(
                      'Cargar calendario de ${widget.comunidad} $_anio',
                    ),
                  ),
                OutlinedButton.icon(
                  onPressed: _nuevo,
                  icon: const Icon(Icons.add),
                  label: const Text('Festivo local'),
                ),
              ],
            ),
            for (final f in _festivos)
              ListTile(
                dense: true,
                title: Text('${f['fecha']} · ${f['descripcion']}'),
                subtitle: Text(_ambitos[f['ambito']] ?? '${f['ambito']}'),
                trailing: IconButton(
                  tooltip: 'Quitar',
                  icon: const Icon(Icons.delete_outline),
                  onPressed: () =>
                      _hacer(() => widget.api.borrarFestivo(f['id'] as int)),
                ),
              ),
            if (_festivos.isEmpty)
              const Text('No hay festivos dados de alta para este año.'),
          ],
        ),
      ),
    );
  }
}
