import 'package:material_ui/material_ui.dart';

import '../api/api_client.dart';
import '../formato.dart';
import '../models/factura.dart';
import '../models/taller.dart';
import 'comun.dart';
import 'editor_lineas.dart';
import 'factura_screen.dart';
import 'presupuesto_screen.dart';

/// Ficha de la orden de reparación. El empleado la ve sin precios y solo
/// puede fichar y cambiar el estado de sus tareas.
class OrdenScreen extends StatefulWidget {
  const OrdenScreen({
    super.key,
    required this.api,
    required this.id,
    this.usuario,
  });

  final ApiClient api;
  final int id;
  final Usuario? usuario;

  @override
  State<OrdenScreen> createState() => _OrdenScreenState();
}

class _OrdenScreenState extends State<OrdenScreen> {
  Orden? _o;
  List<Empleado> _empleados = [];
  Usuario? _yo;

  bool get _esEmpleado => _yo?.esEmpleado ?? false;
  bool get _esAdmin => _yo?.esAdmin ?? false;

  @override
  void initState() {
    super.initState();
    _cargar();
  }

  Future<void> _cargar() async {
    final datos = await ejecutar(context, () async {
      final yo = widget.usuario ?? await widget.api.yo();
      return (
        await widget.api.orden(widget.id),
        yo.esAdmin ? await widget.api.empleados() : <Empleado>[],
        yo,
      );
    });
    if (datos != null && mounted) {
      setState(() {
        _o = datos.$1;
        _empleados = datos.$2;
        _yo = datos.$3;
      });
    }
  }

  Future<void> _hacer(Future<Object?> Function() f) async {
    final r = await ejecutar(context, f);
    if (r is Orden && mounted) {
      setState(() => _o = r);
    } else {
      await _cargar();
    }
  }

  String _nombreEmpleado(int? id) => id != null && id == _yo?.empleadoId
      ? _yo!.nombre
      : _empleados.where((e) => e.id == id).map((e) => e.nombre).firstOrNull ??
            'Sin asignar';

  Future<void> _entregar(Orden o) async {
    final km = TextEditingController();
    var piezas = !o.renunciaPiezas;
    final ok = await showDialog<bool>(
      context: context,
      builder: (context) => StatefulBuilder(
        builder: (context, setState) => AlertDialog(
          title: const Text('Entrega del vehículo'),
          content: Column(
            mainAxisSize: MainAxisSize.min,
            children: [
              TextField(
                controller: km,
                keyboardType: TextInputType.number,
                decoration: const InputDecoration(
                  labelText: 'Kilómetros a la salida',
                ),
              ),
              CheckboxListTile(
                value: piezas,
                onChanged: (v) => setState(() => piezas = v!),
                title: Text(
                  o.renunciaPiezas
                      ? 'El cliente renunció a las piezas sustituidas'
                      : 'Piezas sustituidas entregadas al cliente',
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
              child: const Text('Entregar'),
            ),
          ],
        ),
      ),
    );
    if (ok == true) {
      await _hacer(
        () => widget.api.entregarOrden(
          o.id,
          kmSalida: int.tryParse(km.text.trim()),
          piezas: piezas,
        ),
      );
    }
  }

  Future<void> _facturar(Orden o) async {
    final ejercicios = await ejecutar(context, widget.api.ejercicios);
    if (ejercicios == null || !mounted) return;
    final hoy = DateTime.now();
    final ejercicio = ejercicios
        .where((e) => e['anio'] == hoy.year && e['estado'] == 'abierto')
        .firstOrNull;
    if (ejercicio == null) {
      ScaffoldMessenger.of(context).showSnackBar(
        SnackBar(
          content: Text(
            'El ejercicio ${hoy.year} no está abierto. Ábrelo en Ejercicios antes de facturar.',
          ),
        ),
      );
      return;
    }
    final series = (ejercicio['series'] as List<dynamic>)
        .cast<Map<String, dynamic>>()
        .where((s) => s['activa'] == true)
        .toList();
    var tipo = 'ordinaria';
    String? forma;
    final seriesOrdinarias = series.where(
      (s) => s['tipo_documento'] == 'factura',
    );
    String? serieCodigo = seriesOrdinarias
        .where((s) => s['codigo'] == 'F')
        .followedBy(seriesOrdinarias)
        .map((s) => s['codigo'] as String)
        .firstOrNull;
    final fechaFactura = TextEditingController(
      text:
          '${hoy.year.toString().padLeft(4, '0')}-${hoy.month.toString().padLeft(2, '0')}-${hoy.day.toString().padLeft(2, '0')}',
    );
    final ok = await showDialog<bool>(
      context: context,
      builder: (context) => StatefulBuilder(
        builder: (context, setState) => AlertDialog(
          title: Text('Facturar la orden ${o.codigo}'),
          content: SizedBox(
            width: 420,
            child: Column(
              mainAxisSize: MainAxisSize.min,
              children: [
                Text('Total: ${eurosOpc(o.total)}'),
                RadioGroup<String>(
                  groupValue: tipo,
                  onChanged: (v) => setState(() {
                    tipo = v!;
                    final tipoDocumento = tipo == 'ordinaria'
                        ? 'factura'
                        : 'factura_simplificada';
                    final preferida = tipo == 'ordinaria' ? 'F' : 'FS';
                    final candidatas = series.where(
                      (s) => s['tipo_documento'] == tipoDocumento,
                    );
                    serieCodigo = candidatas
                        .where((s) => s['codigo'] == preferida)
                        .followedBy(candidatas)
                        .map((s) => s['codigo'] as String)
                        .firstOrNull;
                  }),
                  child: const Column(
                    children: [
                      RadioListTile(
                        value: 'ordinaria',
                        title: Text('Factura completa'),
                      ),
                      RadioListTile(
                        value: 'simplificada',
                        title: Text('Factura simplificada (hasta 400 €)'),
                      ),
                    ],
                  ),
                ),
                TextField(
                  controller: fechaFactura,
                  decoration: InputDecoration(
                    labelText: 'Fecha de factura',
                    helperText:
                        'Debe pertenecer al ejercicio ${ejercicio['anio']}',
                  ),
                ),
                DropdownButtonFormField<String>(
                  key: ValueKey(tipo),
                  initialValue: serieCodigo,
                  decoration: const InputDecoration(labelText: 'Serie'),
                  items: [
                    for (final s in series.where(
                      (s) =>
                          s['tipo_documento'] ==
                          (tipo == 'ordinaria'
                              ? 'factura'
                              : 'factura_simplificada'),
                    ))
                      DropdownMenuItem(
                        value: s['codigo'] as String,
                        child: Text(
                          '${s['codigo']}${ejercicio['anio']} · ${s['descripcion'] ?? ''}',
                        ),
                      ),
                  ],
                  onChanged: (v) => setState(() => serieCodigo = v),
                ),
                DropdownButtonFormField<String>(
                  initialValue: forma,
                  decoration: const InputDecoration(
                    labelText: 'Forma de pago prevista',
                  ),
                  items: [
                    for (final e in mediosPago.entries)
                      if (e.key != 'compensacion')
                        DropdownMenuItem(value: e.key, child: Text(e.value)),
                  ],
                  onChanged: (v) => setState(() => forma = v),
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
              child: const Text('Emitir factura'),
            ),
          ],
        ),
      ),
    );
    if (ok != true || !mounted) return;
    final f = await ejecutar(
      context,
      () => widget.api.facturarOrden(
        o.id,
        tipo: tipo,
        formaPago: forma,
        fecha: fechaFactura.text.trim(),
        serieCodigo: serieCodigo,
      ),
    );
    if (f == null || !mounted) return;
    await Navigator.push(
      context,
      MaterialPageRoute<void>(
        builder: (_) => FacturaScreen(api: widget.api, id: f.resumen.id),
      ),
    );
    await _cargar();
  }

  Future<void> _ampliacion(Orden o) async {
    final averia = TextEditingController();
    final lineas = await dialogoLineas(
      context,
      titulo: 'Ampliación por avería oculta',
      texto: averia,
      etiquetaTexto:
          'Avería detectada (hay que comunicarla al cliente en 48 horas)',
    );
    if (lineas == null || !mounted) return;
    if (averia.text.trim().isEmpty) {
      ScaffoldMessenger.of(context).showSnackBar(
        const SnackBar(content: Text('Describe la avería detectada')),
      );
      return;
    }
    final p = await ejecutar(
      context,
      () => widget.api.crearAmpliacion(
        o.id,
        averia: averia.text.trim(),
        lineas: lineas,
      ),
    );
    if (p != null && mounted) {
      await Navigator.push(
        context,
        MaterialPageRoute<void>(
          builder: (_) => PresupuestoScreen(api: widget.api, id: p.id),
        ),
      );
      await _cargar();
    }
  }

  Future<void> _anadirLineas(Orden o) async {
    final lineas = await dialogoLineas(
      context,
      titulo: 'Añadir conceptos',
      iniciales: [LineaNueva(tipo: 'recambio')],
    );
    if (lineas != null) {
      await _hacer(() => widget.api.anadirLineas(o.id, lineas));
    }
  }

  Future<void> _nuevaTarea(Orden o) async {
    final texto = await pedirTexto(
      context,
      titulo: 'Nueva tarea',
      etiqueta: 'Descripción',
    );
    if (texto != null && texto.isNotEmpty) {
      await _hacer(() => widget.api.crearTarea(o.id, {'descripcion': texto}));
    }
  }

  List<Widget> _accionesEstado(Orden o) => [
    if (_esAdmin && o.facturable)
      FilledButton.icon(
        onPressed: () => _facturar(o),
        icon: const Icon(Icons.receipt_long),
        label: const Text('Facturar'),
      ),
    if (_esAdmin && o.estado == 'facturada' && o.entrega == null)
      FilledButton.icon(
        onPressed: () => _entregar(o),
        icon: const Icon(Icons.key),
        label: const Text('Entregar vehículo'),
      ),
    ..._accionesFlujo(o),
  ];

  List<Widget> _accionesFlujo(Orden o) {
    Widget boton(
      String estado,
      String texto,
      IconData icono, {
      bool principal = false,
    }) {
      void accion() =>
          _hacer(() => widget.api.cambiarEstadoOrden(o.id, estado));
      return principal
          ? FilledButton.icon(
              onPressed: accion,
              icon: Icon(icono),
              label: Text(texto),
            )
          : OutlinedButton.icon(
              onPressed: accion,
              icon: Icon(icono),
              label: Text(texto),
            );
    }

    return switch (o.estado) {
      'abierta' => [
        boton(
          'en_curso',
          'Empezar reparación',
          Icons.play_arrow,
          principal: true,
        ),
        boton('espera_piezas', 'Esperando piezas', Icons.hourglass_top),
        boton('anulada', 'Anular', Icons.cancel),
      ],
      'espera_piezas' => [
        boton(
          'en_curso',
          'Piezas recibidas: empezar',
          Icons.play_arrow,
          principal: true,
        ),
        boton('anulada', 'Anular', Icons.cancel),
      ],
      'en_curso' => [
        boton('terminada', 'Terminar', Icons.done_all, principal: true),
        boton('espera_piezas', 'Esperando piezas', Icons.hourglass_top),
      ],
      'terminada' => [
        if (_esAdmin && o.avisoRecogida == null)
          FilledButton.icon(
            onPressed: () => _hacer(() => widget.api.avisoRecogida(o.id)),
            icon: const Icon(Icons.notifications_active),
            label: const Text('Avisado para recoger'),
          ),
        if (_esAdmin)
          FilledButton.icon(
            onPressed: () => _entregar(o),
            icon: const Icon(Icons.key),
            label: const Text('Entregar vehículo'),
          ),
        boton('en_curso', 'Reabrir', Icons.undo),
      ],
      _ => [],
    };
  }

  @override
  Widget build(BuildContext context) {
    final o = _o;
    return Scaffold(
      appBar: AppBar(
        title: Text(o == null ? 'Orden de reparación' : 'Orden ${o.codigo}'),
        actions: [
          if (o != null)
            IconButton(
              tooltip: 'Hoja de trabajo',
              icon: const Icon(Icons.print),
              onPressed: () => mostrarPdf(
                context,
                'orden-${o.codigo}',
                () => widget.api.pdf('/ordenes/${o.id}/pdf'),
              ),
            ),
        ],
      ),
      body: o == null
          ? const Center(child: CircularProgressIndicator())
          : ListView(
              padding: const EdgeInsets.all(16),
              children: [
                Wrap(
                  spacing: 8,
                  children: [
                    EtiquetaEstado(o.estadoTexto, color: colorEstado(o.estado)),
                    if (o.avisoRecogida != null)
                      EtiquetaEstado(
                        'Avisado ${fechaHoraTexto(o.avisoRecogida!)}',
                      ),
                    if (o.diasEstancia > 0)
                      EtiquetaEstado(
                        '${o.diasEstancia} días de estancia cobrables',
                        color: Colors.red,
                      ),
                    if (!o.renunciaPiezas)
                      const EtiquetaEstado(
                        'Guardar piezas sustituidas',
                        color: Colors.orange,
                      ),
                  ],
                ),
                const SizedBox(height: 12),
                if (_esAdmin)
                  Dato(
                    'Cliente',
                    '${o.nombreCliente} · ${o.telefonoCliente ?? ''}',
                  ),
                Dato(
                  'Vehículo',
                  '${o.matricula} · ${o.descripcionVehiculo ?? ''}',
                ),
                Dato('Km de entrada', o.kmEntrada?.toString()),
                Dato('Entrega prevista', fechaOpc(o.fechaPrevista)),
                Dato('Trabajo solicitado', o.trabajoSolicitado),
                Dato('Diagnóstico', o.diagnostico),
                if (!_esEmpleado)
                  Dato('Jefe de taller', _nombreEmpleado(o.jefeTallerId)),
                const SizedBox(height: 12),
                Wrap(
                  spacing: 8,
                  runSpacing: 8,
                  children: _esEmpleado ? [] : _accionesEstado(o),
                ),
                const Divider(height: 32),
                Row(
                  children: [
                    Text(
                      'Tareas',
                      style: Theme.of(context).textTheme.titleMedium,
                    ),
                    const Spacer(),
                    if (o.editable && !_esEmpleado)
                      TextButton.icon(
                        onPressed: () => _nuevaTarea(o),
                        icon: const Icon(Icons.add),
                        label: const Text('Tarea'),
                      ),
                  ],
                ),
                for (final t in o.tareas)
                  _TareaTile(
                    tarea: t,
                    orden: o,
                    empleados: _empleados,
                    yo: _yo,
                    api: widget.api,
                    alCambiar: _cargar,
                  ),
                const Divider(height: 32),
                Row(
                  children: [
                    Text(
                      'Conceptos',
                      style: Theme.of(context).textTheme.titleMedium,
                    ),
                    const Spacer(),
                    if (o.editable && !_esEmpleado) ...[
                      TextButton.icon(
                        onPressed: () => _anadirLineas(o),
                        icon: const Icon(Icons.add),
                        label: const Text('Recambios / otros'),
                      ),
                      TextButton.icon(
                        onPressed: () => _ampliacion(o),
                        icon: const Icon(Icons.add_alert),
                        label: const Text('Avería oculta'),
                      ),
                    ],
                  ],
                ),
                for (final l in o.lineas)
                  ListTile(
                    dense: true,
                    title: Text(l.descripcion),
                    subtitle: Text(
                      '${l.tipoTexto} · ${l.cantidad}${l.codigo == null ? '' : ' · ${l.codigo}'}',
                    ),
                    trailing: _esEmpleado ? null : Text(eurosOpc(l.importe)),
                  ),
                if (!_esEmpleado && o.total != null)
                  Align(
                    alignment: Alignment.centerRight,
                    child: Text(
                      'Base ${eurosOpc(o.base)}   IVA ${eurosOpc(o.iva)}   Total ${eurosOpc(o.total)}',
                      style: Theme.of(context).textTheme.titleMedium,
                    ),
                  ),
                if (o.facturas.isNotEmpty) ...[
                  const Divider(height: 32),
                  Text(
                    'Facturas',
                    style: Theme.of(context).textTheme.titleMedium,
                  ),
                  for (final f in o.facturas)
                    ListTile(
                      leading: const Icon(Icons.receipt_long),
                      title: Text('${tiposFactura[f.tipo]} ${f.codigo}'),
                      subtitle: Text(
                        '${fecha(f.fecha)} · ${estadosCobro[f.estadoCobro]}'
                        '${f.estado == 'anulada' ? ' · anulada' : ''}',
                      ),
                      trailing: Text(euros(f.total)),
                      onTap: () async {
                        await Navigator.push(
                          context,
                          MaterialPageRoute<void>(
                            builder: (_) =>
                                FacturaScreen(api: widget.api, id: f.id),
                          ),
                        );
                        await _cargar();
                      },
                    ),
                ],
                if (o.ampliaciones.isNotEmpty) ...[
                  const Divider(height: 32),
                  Text(
                    'Ampliaciones',
                    style: Theme.of(context).textTheme.titleMedium,
                  ),
                  for (final a in o.ampliaciones)
                    ListTile(
                      leading: const Icon(Icons.add_alert),
                      title: Text(a.codigo),
                      trailing: EtiquetaEstado(
                        a.estado,
                        color: colorEstado(a.estado),
                      ),
                      onTap: () async {
                        await Navigator.push(
                          context,
                          MaterialPageRoute<void>(
                            builder: (_) =>
                                PresupuestoScreen(api: widget.api, id: a.id),
                          ),
                        );
                        await _cargar();
                      },
                    ),
                ],
              ],
            ),
    );
  }
}

class _TareaTile extends StatelessWidget {
  const _TareaTile({
    required this.tarea,
    required this.orden,
    required this.empleados,
    required this.yo,
    required this.api,
    required this.alCambiar,
  });

  final Tarea tarea;
  final Orden orden;
  final List<Empleado> empleados;
  final Usuario? yo;
  final ApiClient api;
  final Future<void> Function() alCambiar;

  Future<void> _hacer(BuildContext context, Future<void> Function() f) async {
    await ejecutar(context, f);
    await alCambiar();
  }

  @override
  Widget build(BuildContext context) {
    final esEmpleado = yo?.esEmpleado ?? false;
    final mia = yo?.empleadoId != null && yo?.empleadoId == tarea.empleadoId;
    final abierta = tarea.parteAbierta;
    final puedeFichar =
        orden.estado == 'en_curso' &&
        (mia || !esEmpleado) &&
        yo?.empleadoId != null;
    final previstas = tarea.horasPrevistas == null
        ? ''
        : ' de ${tarea.horasPrevistas} previstas';
    return Card(
      child: ListTile(
        title: Text(tarea.descripcion),
        subtitle: Wrap(
          spacing: 12,
          crossAxisAlignment: WrapCrossAlignment.center,
          children: [
            if (esEmpleado)
              Text(
                empleados
                        .where((e) => e.id == tarea.empleadoId)
                        .map((e) => e.nombre)
                        .firstOrNull ??
                    'Sin asignar',
              )
            else
              DropdownButton<int?>(
                value: tarea.empleadoId,
                hint: const Text('Asignar mecánico'),
                isDense: true,
                items: [
                  const DropdownMenuItem(
                    value: null,
                    child: Text('Sin asignar'),
                  ),
                  for (final e in empleados)
                    DropdownMenuItem(value: e.id, child: Text(e.nombre)),
                ],
                onChanged: orden.editable
                    ? (v) => _hacer(
                        context,
                        () => api.actualizarTarea(orden.id, tarea.id, {
                          'empleado_id': v,
                        }),
                      )
                    : null,
              ),
            Text('${tarea.horasReales.toStringAsFixed(2)} h$previstas'),
            EtiquetaEstado(
              const {
                    'pendiente': 'Pendiente',
                    'en_curso': 'En curso',
                    'terminada': 'Terminada',
                  }[tarea.estado] ??
                  tarea.estado,
              color: colorEstado(tarea.estado),
            ),
          ],
        ),
        trailing: Row(
          mainAxisSize: MainAxisSize.min,
          children: [
            if (puedeFichar && abierta == null && tarea.estado != 'terminada')
              IconButton(
                tooltip: 'Empezar (fichar)',
                icon: const Icon(Icons.play_circle, color: Colors.green),
                onPressed: () =>
                    _hacer(context, () => api.ficharInicio(orden.id, tarea.id)),
              ),
            if (abierta != null && (mia || !esEmpleado))
              IconButton(
                tooltip: 'Parar (cerrar fichaje)',
                icon: const Icon(Icons.stop_circle, color: Colors.red),
                onPressed: () => _hacer(
                  context,
                  () => api.ficharFin(orden.id, tarea.id, abierta.id),
                ),
              ),
            if ((mia || !esEmpleado) &&
                orden.editable &&
                tarea.estado != 'terminada')
              IconButton(
                tooltip: 'Marcar terminada',
                icon: const Icon(Icons.check_circle_outline),
                onPressed: () => _hacer(
                  context,
                  () => api.actualizarTarea(orden.id, tarea.id, {
                    'estado': 'terminada',
                  }),
                ),
              ),
          ],
        ),
      ),
    );
  }
}
