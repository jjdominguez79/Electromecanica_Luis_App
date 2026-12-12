import 'package:material_ui/material_ui.dart';

import '../api/api_client.dart';
import '../formato.dart';
import '../models/factura.dart';
import 'comun.dart';

const _tiposMovimiento = {
  'cobro': 'Cobro',
  'anulacion_cobro': 'Anulación de cobro',
  'entrada': 'Entrada',
  'salida': 'Salida',
  'retirada': 'Ingreso en banco',
};

/// Caja de efectivo: apertura, movimientos y cierre con arqueo.
class CajaScreen extends StatefulWidget {
  const CajaScreen({super.key, required this.api});

  final ApiClient api;

  @override
  State<CajaScreen> createState() => _CajaScreenState();
}

class _CajaScreenState extends State<CajaScreen> {
  SesionCaja? _actual;
  List<SesionCaja> _historial = [];
  bool _cargado = false;

  @override
  void initState() {
    super.initState();
    _cargar();
  }

  Future<void> _cargar() async {
    final r = await ejecutar(
      context,
      () async =>
          (await widget.api.cajaActual(), await widget.api.sesionesCaja()),
    );
    if (!mounted) return;
    setState(() {
      _cargado = true;
      if (r != null) {
        _actual = r.$1;
        _historial = r.$2.where((s) => s.cerrada != null).toList();
      }
    });
  }

  Future<void> _hacer(Future<Object?> Function() f) async {
    if (await ejecutar(context, f) != null) await _cargar();
  }

  Future<void> _abrir() async {
    final saldo = await pedirTexto(
      context,
      titulo: 'Abrir caja',
      etiqueta: 'Efectivo inicial (vacío = lo contado en el último cierre)',
    );
    if (saldo == null) return;
    await _hacer(
      () => widget.api.abrirCaja(
        saldoInicial: saldo.isEmpty ? null : saldo.replaceAll(',', '.'),
      ),
    );
  }

  Future<void> _movimiento(String tipo) async {
    final concepto = TextEditingController();
    final importe = TextEditingController();
    final ok = await showDialog<bool>(
      context: context,
      builder: (context) => AlertDialog(
        title: Text(_tiposMovimiento[tipo]!),
        content: Column(
          mainAxisSize: MainAxisSize.min,
          children: [
            TextField(
              controller: concepto,
              autofocus: true,
              decoration: const InputDecoration(labelText: 'Concepto'),
            ),
            TextField(
              controller: importe,
              keyboardType: const TextInputType.numberWithOptions(
                decimal: true,
              ),
              decoration: const InputDecoration(labelText: 'Importe (€)'),
            ),
          ],
        ),
        actions: [
          TextButton(
            onPressed: () => Navigator.pop(context, false),
            child: const Text('Cancelar'),
          ),
          FilledButton(
            onPressed: () => Navigator.pop(context, true),
            child: const Text('Anotar'),
          ),
        ],
      ),
    );
    if (ok == true) {
      await _hacer(
        () => widget.api.movimientoCaja(
          tipo,
          concepto.text.trim(),
          importe.text.trim().replaceAll(',', '.'),
        ),
      );
    }
  }

  Future<void> _cerrar(SesionCaja s) async {
    final contado = TextEditingController();
    final obs = TextEditingController();
    final ok = await showDialog<bool>(
      context: context,
      builder: (context) => AlertDialog(
        title: const Text('Cerrar caja (arqueo)'),
        content: Column(
          mainAxisSize: MainAxisSize.min,
          children: [
            Text('Saldo teórico: ${euros(s.saldoActual)}'),
            TextField(
              controller: contado,
              autofocus: true,
              keyboardType: const TextInputType.numberWithOptions(
                decimal: true,
              ),
              decoration: const InputDecoration(
                labelText: 'Efectivo contado (€)',
              ),
            ),
            TextField(
              controller: obs,
              decoration: const InputDecoration(
                labelText: 'Observaciones (obligatorias si hay descuadre)',
              ),
            ),
          ],
        ),
        actions: [
          TextButton(
            onPressed: () => Navigator.pop(context, false),
            child: const Text('Cancelar'),
          ),
          FilledButton(
            onPressed: () => Navigator.pop(context, true),
            child: const Text('Cerrar caja'),
          ),
        ],
      ),
    );
    if (ok == true) {
      await _hacer(
        () => widget.api.cerrarCaja(
          contado.text.trim().replaceAll(',', '.'),
          obs.text.trim().isEmpty ? null : obs.text.trim(),
        ),
      );
    }
  }

  @override
  Widget build(BuildContext context) {
    if (!_cargado) return const Center(child: CircularProgressIndicator());
    final s = _actual;
    final tema = Theme.of(context).textTheme;
    return ListView(
      padding: const EdgeInsets.all(16),
      children: [
        Row(
          children: [
            Expanded(child: Text('Caja', style: tema.headlineSmall)),
            IconButton(
              tooltip: 'Actualizar',
              icon: const Icon(Icons.refresh),
              onPressed: _cargar,
            ),
          ],
        ),
        if (s == null) ...[
          const Text(
            'La caja está cerrada. Ábrela para poder cobrar en efectivo.',
          ),
          const SizedBox(height: 12),
          Align(
            alignment: Alignment.centerLeft,
            child: FilledButton.icon(
              onPressed: _abrir,
              icon: const Icon(Icons.lock_open),
              label: const Text('Abrir caja'),
            ),
          ),
        ] else ...[
          Card(
            child: Padding(
              padding: const EdgeInsets.all(16),
              child: Column(
                crossAxisAlignment: CrossAxisAlignment.start,
                children: [
                  Text(
                    'Abierta el ${fechaHoraTexto(s.abierta)}',
                    style: tema.titleMedium,
                  ),
                  Dato('Saldo inicial', euros(s.saldoInicial)),
                  Dato('Efectivo en caja', euros(s.saldoActual)),
                  for (final e in s.resumenMedios.entries)
                    Dato(
                      'Cobros · ${mediosPago[e.key] ?? e.key}',
                      euros(e.value),
                    ),
                  const SizedBox(height: 12),
                  Wrap(
                    spacing: 8,
                    runSpacing: 8,
                    children: [
                      OutlinedButton.icon(
                        onPressed: () => _movimiento('entrada'),
                        icon: const Icon(Icons.add),
                        label: const Text('Entrada'),
                      ),
                      OutlinedButton.icon(
                        onPressed: () => _movimiento('salida'),
                        icon: const Icon(Icons.remove),
                        label: const Text('Salida'),
                      ),
                      OutlinedButton.icon(
                        onPressed: () => _movimiento('retirada'),
                        icon: const Icon(Icons.account_balance),
                        label: const Text('Ingreso en banco'),
                      ),
                      FilledButton.icon(
                        onPressed: () => _cerrar(s),
                        icon: const Icon(Icons.lock),
                        label: const Text('Cerrar caja'),
                      ),
                    ],
                  ),
                ],
              ),
            ),
          ),
          for (final m in s.movimientos.reversed)
            ListTile(
              dense: true,
              title: Text(m.concepto),
              subtitle: Text(
                '${_tiposMovimiento[m.tipo] ?? m.tipo} · ${fechaHoraTexto(m.fecha)}',
              ),
              trailing: Text(
                euros(m.importe),
                style: TextStyle(color: m.importe < 0 ? Colors.red : null),
              ),
            ),
        ],
        if (_historial.isNotEmpty) ...[
          const Divider(height: 32),
          Text('Cierres anteriores', style: tema.titleMedium),
          for (final h in _historial)
            ListTile(
              dense: true,
              title: Text(
                '${fecha(h.abierta)} · contado ${eurosOpc(h.saldoContado)}',
              ),
              subtitle: h.observaciones == null ? null : Text(h.observaciones!),
              trailing: (h.descuadre ?? 0) == 0
                  ? const EtiquetaEstado('Cuadrada', color: Colors.green)
                  : EtiquetaEstado(
                      'Descuadre ${euros(h.descuadre!)}',
                      color: Colors.red,
                    ),
            ),
        ],
      ],
    );
  }
}
