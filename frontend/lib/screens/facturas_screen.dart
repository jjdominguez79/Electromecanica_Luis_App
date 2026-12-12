import 'package:material_ui/material_ui.dart';

import '../api/api_client.dart';
import '../formato.dart';
import '../models/factura.dart';
import 'buscador_lista.dart';
import 'comun.dart';
import 'factura_screen.dart';

class FacturasScreen extends StatefulWidget {
  const FacturasScreen({super.key, required this.api});

  final ApiClient api;

  @override
  State<FacturasScreen> createState() => _FacturasScreenState();
}

class _FacturasScreenState extends State<FacturasScreen> {
  String? _cobro;

  @override
  Widget build(BuildContext context) {
    final api = widget.api;
    return Column(
      children: [
        Padding(
          padding: const EdgeInsets.fromLTRB(16, 12, 16, 0),
          child: Wrap(
            spacing: 8,
            children: [
              for (final e in const {
                null: 'Todas',
                'pendiente': 'Pendientes de cobro',
                'cobrada': 'Cobradas',
                'no_aplica': 'Históricas',
              }.entries)
                ChoiceChip(
                  label: Text(e.value),
                  selected: _cobro == e.key,
                  onSelected: (_) => setState(() => _cobro = e.key),
                ),
            ],
          ),
        ),
        Expanded(
          child: BuscadorLista<FacturaResumen>(
            key: ValueKey(_cobro),
            etiquetaBusqueda: 'Buscar por cliente o NIF',
            cargar: (texto) => api.facturas(cliente: texto, cobro: _cobro),
            itemBuilder: (context, f) => ListTile(
              leading: Icon(
                f.historica
                    ? Icons.history
                    : f.tipo == 'rectificativa'
                    ? Icons.edit_note
                    : Icons.receipt_long,
                color: f.estadoVerifactu == null
                    ? null
                    : colorVerifactu(f.estadoVerifactu),
              ),
              title: Text('${f.codigo} · ${f.nombreCliente}'),
              subtitle: Text(
                [
                  fecha(f.fecha),
                  f.matricula,
                  if (f.estado == 'anulada') 'anulada',
                  if (f.estado == 'rectificada') 'rectificada',
                ].whereType<String>().join(' · '),
              ),
              trailing: Column(
                mainAxisAlignment: MainAxisAlignment.center,
                crossAxisAlignment: CrossAxisAlignment.end,
                children: [
                  Text(
                    euros(f.total),
                    style: Theme.of(context).textTheme.titleMedium,
                  ),
                  if (!f.historica)
                    EtiquetaEstado(
                      estadosCobro[f.estadoCobro] ?? f.estadoCobro,
                      color: colorCobro(f.estadoCobro),
                    ),
                ],
              ),
              onTap: () => Navigator.push(
                context,
                MaterialPageRoute<void>(
                  builder: (_) => FacturaScreen(api: api, id: f.id),
                ),
              ),
            ),
          ),
        ),
      ],
    );
  }
}
