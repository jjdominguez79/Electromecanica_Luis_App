import 'package:material_ui/material_ui.dart';

import '../api/api_client.dart';
import '../formato.dart';
import '../models/factura.dart';
import 'buscador_lista.dart';

class FacturasScreen extends StatelessWidget {
  const FacturasScreen({super.key, required this.api});

  final ApiClient api;

  @override
  Widget build(BuildContext context) {
    return BuscadorLista<FacturaResumen>(
      etiquetaBusqueda: 'Buscar por cliente o NIF',
      cargar: (texto) => api.facturas(cliente: texto),
      itemBuilder: (context, f) => ListTile(
        leading: Icon(
          f.origen == 'legacy' ? Icons.history : Icons.receipt_long,
        ),
        title: Text('${f.codigo} · ${f.nombreCliente}'),
        subtitle: Text(
          [fecha(f.fecha), f.matricula].whereType<String>().join(' · '),
        ),
        trailing: Text(
          euros(f.total),
          style: Theme.of(context).textTheme.titleMedium,
        ),
        onTap: () => showDialog<void>(
          context: context,
          builder: (_) => _DetalleFactura(api: api, id: f.id),
        ),
      ),
    );
  }
}

class _DetalleFactura extends StatelessWidget {
  const _DetalleFactura({required this.api, required this.id});

  final ApiClient api;
  final int id;

  @override
  Widget build(BuildContext context) {
    return AlertDialog(
      content: SizedBox(
        width: 640,
        child: FutureBuilder<Factura>(
          future: api.factura(id),
          builder: (context, snap) {
            if (snap.hasError) return Text('Error: ${snap.error}');
            if (!snap.hasData) {
              return const SizedBox(
                height: 120,
                child: Center(child: CircularProgressIndicator()),
              );
            }
            final f = snap.data!;
            final r = f.resumen;
            return SingleChildScrollView(
              child: Column(
                mainAxisSize: MainAxisSize.min,
                crossAxisAlignment: CrossAxisAlignment.start,
                children: [
                  Text(
                    'Factura ${r.codigo}',
                    style: Theme.of(context).textTheme.titleLarge,
                  ),
                  Text(
                    '${fecha(r.fecha)}  ·  ${r.nombreCliente}  ${r.nifCliente ?? ''}',
                  ),
                  if (r.matricula != null) Text('Matrícula: ${r.matricula}'),
                  const SizedBox(height: 12),
                  DataTable(
                    columns: const [
                      DataColumn(label: Text('Concepto')),
                      DataColumn(label: Text('Cant.'), numeric: true),
                      DataColumn(label: Text('Precio'), numeric: true),
                      DataColumn(label: Text('Importe'), numeric: true),
                    ],
                    rows: [
                      for (final l in f.lineas)
                        DataRow(
                          cells: [
                            DataCell(Text(l.descripcion)),
                            DataCell(Text(l.cantidad.toString())),
                            DataCell(Text(euros(l.precioUnitario))),
                            DataCell(Text(euros(l.importe))),
                          ],
                        ),
                    ],
                  ),
                  const Divider(),
                  Align(
                    alignment: Alignment.centerRight,
                    child: Text(
                      'Base ${euros(r.baseImponible)}   IVA ${euros(r.cuotaIva)}   '
                      'Total ${euros(r.total)}',
                      style: Theme.of(context).textTheme.titleMedium,
                    ),
                  ),
                ],
              ),
            );
          },
        ),
      ),
      actions: [
        TextButton(
          onPressed: () => Navigator.pop(context),
          child: const Text('Cerrar'),
        ),
      ],
    );
  }
}
