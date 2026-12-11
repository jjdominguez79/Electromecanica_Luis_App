import 'package:material_ui/material_ui.dart';

import '../api/api_client.dart';
import '../formato.dart';
import '../models/taller.dart';
import 'comun.dart';
import 'editor_lineas.dart';
import 'orden_screen.dart';

class PresupuestoScreen extends StatefulWidget {
  const PresupuestoScreen({super.key, required this.api, required this.id});

  final ApiClient api;
  final int id;

  @override
  State<PresupuestoScreen> createState() => _PresupuestoScreenState();
}

class _PresupuestoScreenState extends State<PresupuestoScreen> {
  Presupuesto? _p;

  @override
  void initState() {
    super.initState();
    _cargar();
  }

  Future<void> _cargar() async {
    final p = await ejecutar(context, () => widget.api.presupuesto(widget.id));
    if (p != null && mounted) setState(() => _p = p);
  }

  Future<void> _hacer(Future<Presupuesto> Function() f) async {
    final p = await ejecutar(context, f);
    if (p != null && mounted) setState(() => _p = p);
  }

  Future<void> _editar(Presupuesto p) async {
    final lineas = await dialogoLineas(
      context,
      titulo: 'Editar líneas',
      iniciales: [
        for (final l in p.lineas)
          LineaNueva(
            tipo: l.tipo,
            codigo: l.codigo,
            descripcion: l.descripcion,
            cantidad: l.cantidad,
            precio: l.precio,
            descuento: l.descuento ?? 0,
          ),
      ],
    );
    if (lineas != null) {
      await _hacer(
        () => widget.api.actualizarPresupuesto(p.id, lineas: lineas),
      );
    }
  }

  Future<void> _enviar(Presupuesto p) async {
    final canal = await pedirTexto(
      context,
      titulo: 'Comunicación al cliente',
      etiqueta: 'Canal',
      opciones: const ['en persona', 'teléfono', 'email', 'whatsapp'],
    );
    if (canal != null && canal.isNotEmpty) {
      await _hacer(() => widget.api.enviarPresupuesto(p.id, canal));
    }
  }

  Future<void> _abrirOrden(Presupuesto p) async {
    final o = await ejecutar(
      context,
      () => widget.api.crearOrden(
        recepcionId: p.recepcionId!,
        presupuestoId: p.id,
      ),
    );
    if (o != null && mounted) {
      await Navigator.pushReplacement(
        context,
        MaterialPageRoute<void>(
          builder: (_) => OrdenScreen(api: widget.api, id: o.id),
        ),
      );
    }
  }

  @override
  Widget build(BuildContext context) {
    final p = _p;
    return Scaffold(
      appBar: AppBar(
        title: Text(p == null ? 'Presupuesto' : 'Presupuesto ${p.codigo}'),
        actions: [
          if (p != null)
            IconButton(
              tooltip: 'Imprimir',
              icon: const Icon(Icons.print),
              onPressed: () => mostrarPdf(
                context,
                'presupuesto-${p.codigo}',
                () => widget.api.pdf('/presupuestos/${p.id}/pdf'),
              ),
            ),
        ],
      ),
      body: p == null
          ? const Center(child: CircularProgressIndicator())
          : ListView(
              padding: const EdgeInsets.all(16),
              children: [
                Wrap(
                  spacing: 8,
                  children: [
                    EtiquetaEstado(p.estado, color: colorEstado(p.estado)),
                    if (p.tipo == 'ampliacion')
                      const EtiquetaEstado('Ampliación por avería oculta'),
                    if (p.fueraDePlazo)
                      const EtiquetaEstado(
                        'Comunicada después de 48 h',
                        color: Colors.red,
                      ),
                  ],
                ),
                const SizedBox(height: 12),
                Dato('Cliente', p.nombreCliente),
                Dato(
                  'Vehículo',
                  '${p.matricula} · ${p.descripcionVehiculo ?? ''}',
                ),
                Dato('Fecha', fecha(p.fecha)),
                Dato('Válido hasta', fecha(p.validoHasta)),
                Dato(
                  p.tipo == 'ampliacion' ? 'Avería detectada' : 'Observaciones',
                  p.observaciones,
                ),
                const SizedBox(height: 12),
                DataTable(
                  columns: const [
                    DataColumn(label: Text('Concepto')),
                    DataColumn(label: Text('Tipo')),
                    DataColumn(label: Text('Cant./h'), numeric: true),
                    DataColumn(label: Text('Precio'), numeric: true),
                    DataColumn(label: Text('Dto.'), numeric: true),
                    DataColumn(label: Text('Importe'), numeric: true),
                  ],
                  rows: [
                    for (final l in p.lineas)
                      DataRow(
                        cells: [
                          DataCell(Text(l.descripcion)),
                          DataCell(Text(l.tipoTexto)),
                          DataCell(Text('${l.cantidad}')),
                          DataCell(Text(eurosOpc(l.precio))),
                          DataCell(
                            Text(
                              l.descuento == null || l.descuento == 0
                                  ? ''
                                  : '${l.descuento} %',
                            ),
                          ),
                          DataCell(Text(eurosOpc(l.importe))),
                        ],
                      ),
                  ],
                ),
                const Divider(),
                Align(
                  alignment: Alignment.centerRight,
                  child: Text(
                    'Base ${euros(p.base)}   IVA ${euros(p.iva)}   Total ${euros(p.total)}',
                    style: Theme.of(context).textTheme.titleMedium,
                  ),
                ),
                const SizedBox(height: 16),
                Wrap(
                  spacing: 8,
                  runSpacing: 8,
                  children: [
                    if (p.estado == 'borrador')
                      OutlinedButton.icon(
                        onPressed: () => _editar(p),
                        icon: const Icon(Icons.edit),
                        label: const Text('Editar líneas'),
                      ),
                    if (p.pendiente) ...[
                      OutlinedButton.icon(
                        onPressed: () => _enviar(p),
                        icon: const Icon(Icons.send),
                        label: const Text('Registrar comunicación'),
                      ),
                      FilledButton.icon(
                        onPressed: () => _hacer(
                          () => widget.api.accionPresupuesto(p.id, 'aceptar'),
                        ),
                        icon: const Icon(Icons.check),
                        label: const Text('Aceptado por el cliente'),
                      ),
                    ],
                    if (p.pendiente || p.estado == 'caducado')
                      OutlinedButton.icon(
                        onPressed: () => _hacer(
                          () => widget.api.accionPresupuesto(p.id, 'rechazar'),
                        ),
                        icon: const Icon(Icons.close),
                        label: const Text('Rechazado'),
                      ),
                    if (p.estado == 'aceptado' &&
                        p.tipo == 'inicial' &&
                        p.recepcionId != null)
                      FilledButton.icon(
                        onPressed: () => _abrirOrden(p),
                        icon: const Icon(Icons.build),
                        label: const Text('Abrir orden de reparación'),
                      ),
                  ],
                ),
              ],
            ),
    );
  }
}
