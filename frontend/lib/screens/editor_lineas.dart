import 'package:material_ui/material_ui.dart';

import '../formato.dart';
import '../models/taller.dart';

/// Editor de líneas (mano de obra, recambios, otros) para presupuestos,
/// ampliaciones y órdenes. Si la mano de obra va sin precio, la API aplica
/// el precio hora del taller.
class EditorLineas extends StatefulWidget {
  const EditorLineas({super.key, required this.lineas});

  final List<LineaNueva> lineas;

  @override
  State<EditorLineas> createState() => _EditorLineasState();
}

class _EditorLineasState extends State<EditorLineas> {
  double? _parse(String v) =>
      v.trim().isEmpty ? null : double.tryParse(v.trim().replaceAll(',', '.'));

  @override
  Widget build(BuildContext context) {
    final estimado = widget.lineas.fold<double>(
      0,
      (s, l) => s + (l.precio ?? 0) * l.cantidad * (1 - l.descuento / 100),
    );
    return Column(
      crossAxisAlignment: CrossAxisAlignment.stretch,
      children: [
        for (final (i, l) in widget.lineas.indexed)
          Padding(
            key: ObjectKey(l),
            padding: const EdgeInsets.symmetric(vertical: 4),
            child: Row(
              children: [
                SizedBox(
                  width: 140,
                  child: DropdownButtonFormField<String>(
                    initialValue: l.tipo,
                    isDense: true,
                    decoration: const InputDecoration(labelText: 'Tipo'),
                    items: [
                      for (final e in Linea.tipos.entries)
                        DropdownMenuItem(value: e.key, child: Text(e.value)),
                    ],
                    onChanged: (v) => setState(() => l.tipo = v!),
                  ),
                ),
                const SizedBox(width: 8),
                SizedBox(
                  width: 100,
                  child: TextFormField(
                    initialValue: l.codigo,
                    decoration: const InputDecoration(labelText: 'Referencia'),
                    onChanged: (v) => l.codigo = v.trim(),
                  ),
                ),
                const SizedBox(width: 8),
                Expanded(
                  child: TextFormField(
                    initialValue: l.descripcion,
                    decoration: const InputDecoration(labelText: 'Descripción'),
                    onChanged: (v) => l.descripcion = v.trim(),
                  ),
                ),
                const SizedBox(width: 8),
                SizedBox(
                  width: 80,
                  child: TextFormField(
                    initialValue: l.cantidad.toString(),
                    decoration: InputDecoration(
                      labelText: l.tipo == 'mano_obra' ? 'Horas' : 'Cant.',
                    ),
                    onChanged: (v) =>
                        setState(() => l.cantidad = _parse(v) ?? 0),
                  ),
                ),
                const SizedBox(width: 8),
                SizedBox(
                  width: 100,
                  child: TextFormField(
                    initialValue: l.precio?.toString() ?? '',
                    decoration: InputDecoration(
                      labelText: 'Precio',
                      hintText: l.tipo == 'mano_obra' ? 'Tarifa' : null,
                    ),
                    onChanged: (v) => setState(() => l.precio = _parse(v)),
                  ),
                ),
                const SizedBox(width: 8),
                SizedBox(
                  width: 70,
                  child: TextFormField(
                    initialValue: l.descuento == 0
                        ? ''
                        : l.descuento.toString(),
                    decoration: const InputDecoration(labelText: 'Dto. %'),
                    onChanged: (v) =>
                        setState(() => l.descuento = _parse(v) ?? 0),
                  ),
                ),
                IconButton(
                  tooltip: 'Quitar línea',
                  icon: const Icon(Icons.delete_outline),
                  onPressed: () => setState(() => widget.lineas.removeAt(i)),
                ),
              ],
            ),
          ),
        Row(
          children: [
            TextButton.icon(
              onPressed: () => setState(() => widget.lineas.add(LineaNueva())),
              icon: const Icon(Icons.add),
              label: const Text('Mano de obra'),
            ),
            TextButton.icon(
              onPressed: () => setState(
                () => widget.lineas.add(LineaNueva(tipo: 'recambio')),
              ),
              icon: const Icon(Icons.add),
              label: const Text('Recambio'),
            ),
            const Spacer(),
            Text(
              'Base estimada: ${euros(estimado)}'
              '${widget.lineas.any((l) => l.precio == null) ? ' + mano de obra a tarifa' : ''}',
              style: Theme.of(context).textTheme.bodySmall,
            ),
          ],
        ),
      ],
    );
  }
}

/// Valida que las líneas tienen descripción y cantidad.
String? validarLineas(List<LineaNueva> lineas) {
  if (lineas.isEmpty) return 'Añade al menos una línea';
  for (final (i, l) in lineas.indexed) {
    if (l.descripcion.isEmpty) return 'Línea ${i + 1}: falta la descripción';
    if (l.cantidad <= 0) {
      return 'Línea ${i + 1}: la cantidad debe ser mayor que 0';
    }
    if (l.tipo != 'mano_obra' && l.precio == null) {
      return 'Línea ${i + 1}: falta el precio';
    }
  }
  return null;
}

/// Diálogo con editor de líneas. Devuelve las líneas o null si se cancela.
Future<List<LineaNueva>?> dialogoLineas(
  BuildContext context, {
  required String titulo,
  List<LineaNueva>? iniciales,
  TextEditingController? texto,
  String? etiquetaTexto,
}) {
  final lineas = iniciales ?? [LineaNueva()];
  return showDialog<List<LineaNueva>>(
    context: context,
    builder: (context) => StatefulBuilder(
      builder: (context, setState) => AlertDialog(
        title: Text(titulo),
        content: SizedBox(
          width: 900,
          child: SingleChildScrollView(
            child: Column(
              mainAxisSize: MainAxisSize.min,
              children: [
                if (texto != null)
                  TextField(
                    controller: texto,
                    maxLines: 2,
                    decoration: InputDecoration(labelText: etiquetaTexto),
                  ),
                EditorLineas(lineas: lineas),
              ],
            ),
          ),
        ),
        actions: [
          TextButton(
            onPressed: () => Navigator.pop(context),
            child: const Text('Cancelar'),
          ),
          FilledButton(
            onPressed: () {
              final error = validarLineas(lineas);
              if (error != null) {
                ScaffoldMessenger.of(context)
                    .showSnackBar(SnackBar(content: Text(error)));
                return;
              }
              Navigator.pop(context, lineas);
            },
            child: const Text('Guardar'),
          ),
        ],
      ),
    ),
  );
}
