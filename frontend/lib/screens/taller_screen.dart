import 'package:material_ui/material_ui.dart';

import '../api/api_client.dart';
import '../formato.dart';
import '../models/taller.dart';
import 'buscador_lista.dart';
import 'comun.dart';
import 'orden_screen.dart';

/// Órdenes de reparación activas. Para el empleado, solo las suyas.
class TallerScreen extends StatefulWidget {
  const TallerScreen({super.key, required this.api, required this.usuario});

  final ApiClient api;
  final Usuario usuario;

  @override
  State<TallerScreen> createState() => _TallerScreenState();
}

class _TallerScreenState extends State<TallerScreen> {
  final _lista = GlobalKey<BuscadorListaState<Orden>>();
  static const _activas = ['abierta', 'espera_piezas', 'en_curso', 'terminada'];
  bool _soloActivas = true;

  @override
  Widget build(BuildContext context) {
    final u = widget.usuario;
    return BuscadorLista<Orden>(
      key: _lista,
      etiquetaBusqueda: 'Buscar por matrícula',
      cargar: (texto) => widget.api.ordenes(
        matricula: texto,
        estados: _soloActivas ? _activas : const [],
        empleadoId: u.esEmpleado ? u.empleadoId : null,
      ),
      acciones: [
        FilterChip(
          label: const Text('Solo activas'),
          selected: _soloActivas,
          onSelected: (v) {
            setState(() => _soloActivas = v);
            _lista.currentState?.recargar();
          },
        ),
      ],
      itemBuilder: (context, o) => ListTile(
        leading: const Icon(Icons.build),
        title: Text('${o.matricula} · ${o.descripcionVehiculo ?? ''}'),
        subtitle: Text(
          [
            o.codigo,
            if (u.esAdmin) o.nombreCliente,
            'prevista ${fechaOpc(o.fechaPrevista)}',
          ].join(' · '),
        ),
        trailing: Row(
          mainAxisSize: MainAxisSize.min,
          children: [
            if (o.total != null) Text(euros(o.total!)),
            const SizedBox(width: 12),
            EtiquetaEstado(o.estadoTexto, color: colorEstado(o.estado)),
          ],
        ),
        onTap: () async {
          await Navigator.push(
            context,
            MaterialPageRoute<void>(
              builder: (_) =>
                  OrdenScreen(api: widget.api, id: o.id, usuario: u),
            ),
          );
          await _lista.currentState?.recargar();
        },
      ),
    );
  }
}
