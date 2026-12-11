import 'dart:typed_data';

import 'package:material_ui/material_ui.dart';
import 'package:printing/printing.dart';

/// Ejecuta una acción contra la API y muestra el error, si lo hay, en una
/// barra inferior. Devuelve el resultado o null si falló.
Future<T?> ejecutar<T>(
  BuildContext context,
  Future<T> Function() accion,
) async {
  try {
    return await accion();
  } catch (e) {
    if (context.mounted) {
      ScaffoldMessenger.of(context).showSnackBar(
        SnackBar(
          content: Text('$e'),
          backgroundColor: Theme.of(context).colorScheme.error,
        ),
      );
    }
    return null;
  }
}

/// Abre la vista previa / impresión de un PDF de la API.
Future<void> mostrarPdf(
  BuildContext context,
  String nombre,
  Future<Uint8List> Function() descargar,
) async {
  final bytes = await ejecutar(context, descargar);
  if (bytes == null) return;
  await Printing.layoutPdf(name: nombre, onLayout: (_) async => bytes);
}

Future<String?> pedirTexto(
  BuildContext context, {
  required String titulo,
  required String etiqueta,
  String inicial = '',
  List<String> opciones = const [],
}) {
  final c = TextEditingController(text: inicial);
  return showDialog<String>(
    context: context,
    builder: (context) => AlertDialog(
      title: Text(titulo),
      content: Column(
        mainAxisSize: MainAxisSize.min,
        children: [
          TextField(
            controller: c,
            autofocus: true,
            decoration: InputDecoration(labelText: etiqueta),
          ),
          if (opciones.isNotEmpty)
            Wrap(
              spacing: 8,
              children: [
                for (final o in opciones)
                  ActionChip(label: Text(o), onPressed: () => c.text = o),
              ],
            ),
        ],
      ),
      actions: [
        TextButton(
          onPressed: () => Navigator.pop(context),
          child: const Text('Cancelar'),
        ),
        FilledButton(
          onPressed: () => Navigator.pop(context, c.text.trim()),
          child: const Text('Aceptar'),
        ),
      ],
    ),
  );
}

Future<bool> confirmar(BuildContext context, String pregunta) async =>
    await showDialog<bool>(
      context: context,
      builder: (context) => AlertDialog(
        content: Text(pregunta),
        actions: [
          TextButton(
            onPressed: () => Navigator.pop(context, false),
            child: const Text('No'),
          ),
          FilledButton(
            onPressed: () => Navigator.pop(context, true),
            child: const Text('Sí'),
          ),
        ],
      ),
    ) ??
    false;

/// Etiqueta de estado coloreada.
class EtiquetaEstado extends StatelessWidget {
  const EtiquetaEstado(this.texto, {super.key, this.color});

  final String texto;
  final Color? color;

  @override
  Widget build(BuildContext context) {
    final c = color ?? Theme.of(context).colorScheme.secondary;
    return Container(
      padding: const EdgeInsets.symmetric(horizontal: 8, vertical: 2),
      decoration: BoxDecoration(
        color: c.withValues(alpha: 0.12),
        borderRadius: BorderRadius.circular(12),
        border: Border.all(color: c.withValues(alpha: 0.5)),
      ),
      child: Text(texto, style: TextStyle(color: c, fontSize: 12)),
    );
  }
}

Color colorEstado(String estado) => switch (estado) {
  'abierta' || 'borrador' || 'pendiente' => Colors.blueGrey,
  'espera_piezas' || 'enviado' => Colors.orange,
  'en_curso' => Colors.blue,
  'terminada' || 'aceptado' => Colors.green,
  'entregada' || 'facturada' || 'cerrada' => Colors.grey,
  'anulada' || 'rechazado' || 'caducado' => Colors.red,
  _ => Colors.blueGrey,
};

/// Fila "etiqueta: valor" para fichas.
class Dato extends StatelessWidget {
  const Dato(this.etiqueta, this.valor, {super.key});

  final String etiqueta;
  final String? valor;

  @override
  Widget build(BuildContext context) => Padding(
    padding: const EdgeInsets.symmetric(vertical: 2),
    child: Row(
      crossAxisAlignment: CrossAxisAlignment.start,
      children: [
        SizedBox(
          width: 150,
          child: Text(etiqueta, style: Theme.of(context).textTheme.bodySmall),
        ),
        Expanded(child: Text(valor == null || valor!.isEmpty ? '—' : valor!)),
      ],
    ),
  );
}
