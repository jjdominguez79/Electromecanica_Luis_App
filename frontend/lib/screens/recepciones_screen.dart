import 'package:material_ui/material_ui.dart';

import '../api/api_client.dart';
import '../formato.dart';
import '../models/cliente.dart';
import '../models/taller.dart';
import '../models/vehiculo.dart';
import 'buscador_lista.dart';
import 'comun.dart';
import 'editor_lineas.dart';
import 'orden_screen.dart';
import 'presupuesto_screen.dart';

/// Vehículos en el taller (recepciones abiertas) y alta de nuevas entradas.
class RecepcionesScreen extends StatefulWidget {
  const RecepcionesScreen({super.key, required this.api});

  final ApiClient api;

  @override
  State<RecepcionesScreen> createState() => _RecepcionesScreenState();
}

class _RecepcionesScreenState extends State<RecepcionesScreen> {
  final _lista = GlobalKey<BuscadorListaState<Recepcion>>();
  bool _soloAbiertas = true;

  Future<void> _abrir(int id) async {
    await Navigator.push(
      context,
      MaterialPageRoute<void>(
        builder: (_) => RecepcionScreen(api: widget.api, id: id),
      ),
    );
    await _lista.currentState?.recargar();
  }

  Future<void> _nueva() async {
    final rec = await Navigator.push<Recepcion>(
      context,
      MaterialPageRoute(builder: (_) => NuevaRecepcionScreen(api: widget.api)),
    );
    if (rec != null) await _abrir(rec.id);
  }

  @override
  Widget build(BuildContext context) {
    return BuscadorLista<Recepcion>(
      key: _lista,
      etiquetaBusqueda: 'Buscar por matrícula',
      cargar: (texto) => widget.api.recepciones(
        matricula: texto,
        estado: _soloAbiertas ? 'abierta' : null,
      ),
      acciones: [
        FilterChip(
          label: const Text('Solo en taller'),
          selected: _soloAbiertas,
          onSelected: (v) {
            setState(() => _soloAbiertas = v);
            _lista.currentState?.recargar();
          },
        ),
        FilledButton.icon(
          onPressed: _nueva,
          icon: const Icon(Icons.login),
          label: const Text('Nueva entrada'),
        ),
      ],
      itemBuilder: (context, r) => ListTile(
        leading: const Icon(Icons.directions_car),
        title: Text('${r.matricula} · ${r.descripcionVehiculo ?? ''}'),
        subtitle: Text(
          '${r.codigo} · ${r.nombreCliente} · entrada ${fechaHoraTexto(r.fechaEntrada)}',
        ),
        trailing: EtiquetaEstado(
          r.abierta ? 'En taller' : 'Entregado',
          color: colorEstado(r.estado),
        ),
        onTap: () => _abrir(r.id),
      ),
    );
  }
}

/// Alta de la entrada del vehículo y resguardo de depósito.
class NuevaRecepcionScreen extends StatefulWidget {
  const NuevaRecepcionScreen({super.key, required this.api});

  final ApiClient api;

  @override
  State<NuevaRecepcionScreen> createState() => _NuevaRecepcionScreenState();
}

class _NuevaRecepcionScreenState extends State<NuevaRecepcionScreen> {
  Cliente? _cliente;
  List<Vehiculo> _vehiculos = [];
  Vehiculo? _vehiculo;
  final _km = TextEditingController();
  final _solicitud = TextEditingController();
  final _danos = TextEditingController();
  final _objetos = TextEditingController();
  String? _combustible;
  String _finalidad = 'presupuesto';
  DateTime? _prevista;
  bool _renunciaPresupuesto = false;
  bool _renunciaPiezas = false;
  bool _autorizaPrueba = true;
  bool _guardando = false;

  Future<void> _elegirCliente(Cliente c) async {
    setState(() {
      _cliente = c;
      _vehiculo = null;
    });
    final p = await ejecutar(
      context,
      () => widget.api.vehiculos(clienteId: c.id),
    );
    if (p != null && mounted) {
      setState(() {
        _vehiculos = p.items;
        if (p.items.length == 1) _vehiculo = p.items.first;
      });
    }
  }

  Future<void> _nuevoVehiculo() async {
    final matricula = TextEditingController();
    final marca = TextEditingController();
    final modelo = TextEditingController();
    final ok = await showDialog<bool>(
      context: context,
      builder: (context) => AlertDialog(
        title: const Text('Nuevo vehículo'),
        content: Column(
          mainAxisSize: MainAxisSize.min,
          children: [
            TextField(
              controller: matricula,
              decoration: const InputDecoration(labelText: 'Matrícula'),
            ),
            TextField(
              controller: marca,
              decoration: const InputDecoration(labelText: 'Marca'),
            ),
            TextField(
              controller: modelo,
              decoration: const InputDecoration(labelText: 'Modelo'),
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
            child: const Text('Crear'),
          ),
        ],
      ),
    );
    if (ok != true || !mounted) return;
    final v = await ejecutar(
      context,
      () => widget.api.crearVehiculo({
        'matricula': matricula.text.trim(),
        'marca': marca.text.trim(),
        'modelo': modelo.text.trim(),
        'cliente_id': _cliente!.id,
      }),
    );
    if (v != null) {
      setState(() {
        _vehiculos = [..._vehiculos, v];
        _vehiculo = v;
      });
    }
  }

  Future<void> _guardar() async {
    if (_cliente == null ||
        _vehiculo == null ||
        _solicitud.text.trim().isEmpty) {
      ScaffoldMessenger.of(context).showSnackBar(
        const SnackBar(
          content: Text('Indica cliente, vehículo y trabajo solicitado'),
        ),
      );
      return;
    }
    setState(() => _guardando = true);
    final rec = await ejecutar(
      context,
      () => widget.api.crearRecepcion({
        'cliente_id': _cliente!.id,
        'vehiculo_id': _vehiculo!.id,
        'km': int.tryParse(_km.text.trim()),
        'nivel_combustible': _combustible,
        'solicitud_cliente': _solicitud.text.trim(),
        'danos_observados': _danos.text.trim(),
        'objetos_en_vehiculo': _objetos.text.trim(),
        'finalidad': _finalidad,
        'fecha_prevista_entrega': _prevista?.toIso8601String().substring(0, 10),
        'renuncia_presupuesto':
            _finalidad == 'reparacion' && _renunciaPresupuesto,
        'renuncia_piezas': _renunciaPiezas,
        'autoriza_prueba': _autorizaPrueba,
      }),
    );
    if (!mounted) return;
    setState(() => _guardando = false);
    if (rec != null) Navigator.pop(context, rec);
  }

  @override
  Widget build(BuildContext context) {
    return Scaffold(
      appBar: AppBar(title: const Text('Entrada de vehículo')),
      body: SingleChildScrollView(
        padding: const EdgeInsets.all(16),
        child: Center(
          child: ConstrainedBox(
            constraints: const BoxConstraints(maxWidth: 800),
            child: Column(
              crossAxisAlignment: CrossAxisAlignment.stretch,
              children: [
                Autocomplete<Cliente>(
                  displayStringForOption: (c) => '${c.nombre} ${c.nif ?? ''}',
                  optionsBuilder: (v) async => v.text.trim().length < 2
                      ? const <Cliente>[]
                      : (await widget.api.clientes(
                          q: v.text.trim(),
                          limit: 15,
                        )).items,
                  onSelected: _elegirCliente,
                  fieldViewBuilder: (context, c, f, _) => TextField(
                    controller: c,
                    focusNode: f,
                    decoration: const InputDecoration(
                      labelText: 'Cliente (nombre o NIF)',
                      prefixIcon: Icon(Icons.person_search),
                    ),
                  ),
                ),
                const SizedBox(height: 12),
                Row(
                  children: [
                    Expanded(
                      child: DropdownButtonFormField<Vehiculo>(
                        key: ValueKey(_vehiculos.length),
                        initialValue: _vehiculo,
                        decoration: const InputDecoration(
                          labelText: 'Vehículo',
                        ),
                        items: [
                          for (final v in _vehiculos)
                            DropdownMenuItem(
                              value: v,
                              child: Text('${v.matricula} ${v.descripcion}'),
                            ),
                        ],
                        onChanged: (v) => setState(() => _vehiculo = v),
                      ),
                    ),
                    const SizedBox(width: 8),
                    OutlinedButton.icon(
                      onPressed: _cliente == null ? null : _nuevoVehiculo,
                      icon: const Icon(Icons.add),
                      label: const Text('Vehículo'),
                    ),
                  ],
                ),
                Row(
                  children: [
                    Expanded(
                      child: TextField(
                        controller: _km,
                        keyboardType: TextInputType.number,
                        decoration: const InputDecoration(
                          labelText: 'Kilómetros',
                        ),
                      ),
                    ),
                    const SizedBox(width: 16),
                    Expanded(
                      child: DropdownButtonFormField<String>(
                        initialValue: _combustible,
                        decoration: const InputDecoration(
                          labelText: 'Combustible',
                        ),
                        items: [
                          for (final n in [
                            'reserva',
                            '1/4',
                            '1/2',
                            '3/4',
                            'lleno',
                          ])
                            DropdownMenuItem(value: n, child: Text(n)),
                        ],
                        onChanged: (v) => setState(() => _combustible = v),
                      ),
                    ),
                  ],
                ),
                TextField(
                  controller: _solicitud,
                  maxLines: 3,
                  decoration: const InputDecoration(
                    labelText: 'Trabajo solicitado por el cliente',
                  ),
                ),
                TextField(
                  controller: _danos,
                  maxLines: 2,
                  decoration: const InputDecoration(
                    labelText: 'Daños o estado visible a la entrada',
                  ),
                ),
                TextField(
                  controller: _objetos,
                  decoration: const InputDecoration(
                    labelText: 'Objetos en el vehículo',
                  ),
                ),
                const SizedBox(height: 16),
                SegmentedButton<String>(
                  segments: const [
                    ButtonSegment(
                      value: 'presupuesto',
                      label: Text('Para presupuesto'),
                    ),
                    ButtonSegment(
                      value: 'reparacion',
                      label: Text('Para reparación'),
                    ),
                  ],
                  selected: {_finalidad},
                  onSelectionChanged: (s) =>
                      setState(() => _finalidad = s.first),
                ),
                ListTile(
                  contentPadding: EdgeInsets.zero,
                  title: const Text('Fecha prevista de entrega'),
                  trailing: Text(fechaOpc(_prevista)),
                  onTap: () async {
                    final d = await showDatePicker(
                      context: context,
                      firstDate: DateTime.now(),
                      lastDate: DateTime.now().add(const Duration(days: 365)),
                    );
                    if (d != null) setState(() => _prevista = d);
                  },
                ),
                if (_finalidad == 'reparacion')
                  CheckboxListTile(
                    contentPadding: EdgeInsets.zero,
                    value: _renunciaPresupuesto,
                    onChanged: (v) => setState(() => _renunciaPresupuesto = v!),
                    title: const Text(
                      'El cliente renuncia por escrito al presupuesto previo',
                    ),
                  ),
                CheckboxListTile(
                  contentPadding: EdgeInsets.zero,
                  value: _renunciaPiezas,
                  onChanged: (v) => setState(() => _renunciaPiezas = v!),
                  title: const Text(
                    'El cliente renuncia a las piezas sustituidas',
                  ),
                ),
                CheckboxListTile(
                  contentPadding: EdgeInsets.zero,
                  value: _autorizaPrueba,
                  onChanged: (v) => setState(() => _autorizaPrueba = v!),
                  title: const Text('Autoriza la prueba en circulación'),
                ),
                const SizedBox(height: 16),
                FilledButton.icon(
                  onPressed: _guardando ? null : _guardar,
                  icon: const Icon(Icons.save),
                  label: const Text('Registrar entrada'),
                ),
              ],
            ),
          ),
        ),
      ),
    );
  }
}

/// Ficha de la recepción: resguardo, presupuestos y órdenes.
class RecepcionScreen extends StatefulWidget {
  const RecepcionScreen({super.key, required this.api, required this.id});

  final ApiClient api;
  final int id;

  @override
  State<RecepcionScreen> createState() => _RecepcionScreenState();
}

class _RecepcionScreenState extends State<RecepcionScreen> {
  Recepcion? _rec;
  List<Presupuesto> _presupuestos = [];
  List<Orden> _ordenes = [];

  @override
  void initState() {
    super.initState();
    _cargar();
  }

  Future<void> _cargar() async {
    final api = widget.api;
    final datos = await ejecutar(
      context,
      () async => (
        await api.recepcion(widget.id),
        await api.presupuestos(recepcionId: widget.id),
        await api.ordenes(recepcionId: widget.id),
      ),
    );
    if (datos != null && mounted) {
      setState(() {
        _rec = datos.$1;
        _presupuestos = datos.$2.items;
        _ordenes = datos.$3.items;
      });
    }
  }

  Future<void> _accion(Future<Object?> Function() f) async {
    await ejecutar(context, f);
    await _cargar();
  }

  Future<void> _nuevoPresupuesto() async {
    final obs = TextEditingController();
    final lineas = await dialogoLineas(
      context,
      titulo: 'Nuevo presupuesto',
      texto: obs,
      etiquetaTexto: 'Diagnóstico u observaciones',
    );
    if (lineas == null || !mounted) return;
    final p = await ejecutar(
      context,
      () => widget.api.crearPresupuesto(
        recepcionId: widget.id,
        lineas: lineas,
        observaciones: obs.text.trim().isEmpty ? null : obs.text.trim(),
      ),
    );
    if (p != null) await _verPresupuesto(p.id);
  }

  Future<void> _verPresupuesto(int id) async {
    await Navigator.push(
      context,
      MaterialPageRoute<void>(
        builder: (_) => PresupuestoScreen(api: widget.api, id: id),
      ),
    );
    await _cargar();
  }

  Future<void> _verOrden(int id) async {
    await Navigator.push(
      context,
      MaterialPageRoute<void>(
        builder: (_) => OrdenScreen(api: widget.api, id: id),
      ),
    );
    await _cargar();
  }

  @override
  Widget build(BuildContext context) {
    final r = _rec;
    return Scaffold(
      appBar: AppBar(
        title: Text(r == null ? 'Recepción' : 'Recepción ${r.codigo}'),
        actions: [
          if (r != null)
            IconButton(
              tooltip: 'Resguardo de depósito',
              icon: const Icon(Icons.print),
              onPressed: () => mostrarPdf(
                context,
                'resguardo-${r.codigo}',
                () => widget.api.pdf('/recepciones/${r.id}/pdf'),
              ),
            ),
        ],
      ),
      body: r == null
          ? const Center(child: CircularProgressIndicator())
          : ListView(
              padding: const EdgeInsets.all(16),
              children: [
                Wrap(
                  spacing: 8,
                  runSpacing: 8,
                  children: [
                    EtiquetaEstado(
                      r.abierta ? 'En taller' : 'Entregado',
                      color: colorEstado(r.estado),
                    ),
                    EtiquetaEstado(
                      r.finalidad == 'presupuesto'
                          ? 'Para presupuesto'
                          : 'Para reparación',
                    ),
                    if (r.renunciaPresupuesto)
                      const EtiquetaEstado('Renuncia a presupuesto'),
                    if (r.firmadoEn == null)
                      const EtiquetaEstado(
                        'Resguardo sin firmar',
                        color: Colors.orange,
                      )
                    else
                      EtiquetaEstado(
                        'Firmado ${fechaHoraTexto(r.firmadoEn!)}',
                        color: Colors.green,
                      ),
                  ],
                ),
                const SizedBox(height: 12),
                Dato('Cliente', '${r.nombreCliente} ${r.nifCliente ?? ''}'),
                Dato('Teléfono', r.telefonoCliente),
                Dato(
                  'Vehículo',
                  '${r.matricula} · ${r.descripcionVehiculo ?? ''}',
                ),
                Dato('Kilómetros', r.km?.toString()),
                Dato('Combustible', r.nivelCombustible),
                Dato('Entrada', fechaHoraTexto(r.fechaEntrada)),
                Dato('Entrega prevista', fechaOpc(r.fechaPrevista)),
                Dato('Trabajo solicitado', r.solicitud),
                Dato('Daños a la entrada', r.danos),
                const SizedBox(height: 12),
                if (r.abierta)
                  Wrap(
                    spacing: 8,
                    runSpacing: 8,
                    children: [
                      if (r.firmadoEn == null)
                        OutlinedButton.icon(
                          onPressed: () => _accion(
                            () => widget.api.accionRecepcion(r.id, 'firmar'),
                          ),
                          icon: const Icon(Icons.draw),
                          label: const Text('Registrar firma del cliente'),
                        ),
                      FilledButton.icon(
                        onPressed: _nuevoPresupuesto,
                        icon: const Icon(Icons.request_quote),
                        label: const Text('Nuevo presupuesto'),
                      ),
                      if (r.renunciaPresupuesto && _ordenes.isEmpty)
                        FilledButton.icon(
                          onPressed: () async {
                            final o = await ejecutar(
                              context,
                              () => widget.api.crearOrden(recepcionId: r.id),
                            );
                            if (o != null) await _verOrden(o.id);
                          },
                          icon: const Icon(Icons.build),
                          label: const Text('Abrir orden de reparación'),
                        ),
                      OutlinedButton.icon(
                        onPressed: () async {
                          if (await confirmar(
                            context,
                            '¿Devolver el vehículo sin reparar?',
                          )) {
                            await _accion(
                              () => widget.api.accionRecepcion(r.id, 'salida'),
                            );
                          }
                        },
                        icon: const Icon(Icons.logout),
                        label: const Text('Salida sin reparar'),
                      ),
                    ],
                  ),
                const Divider(height: 32),
                Text(
                  'Presupuestos',
                  style: Theme.of(context).textTheme.titleMedium,
                ),
                if (_presupuestos.isEmpty) const Text('Sin presupuestos'),
                for (final p in _presupuestos)
                  ListTile(
                    leading: Icon(
                      p.tipo == 'ampliacion'
                          ? Icons.add_alert
                          : Icons.request_quote,
                    ),
                    title: Text(
                      '${p.codigo}${p.tipo == 'ampliacion' ? ' (ampliación)' : ''}',
                    ),
                    subtitle: Text(
                      '${fecha(p.fecha)} · válido hasta ${fecha(p.validoHasta)}',
                    ),
                    trailing: Row(
                      mainAxisSize: MainAxisSize.min,
                      children: [
                        Text(euros(p.total)),
                        const SizedBox(width: 12),
                        EtiquetaEstado(p.estado, color: colorEstado(p.estado)),
                      ],
                    ),
                    onTap: () => _verPresupuesto(p.id),
                  ),
                const Divider(height: 32),
                Text(
                  'Órdenes de reparación',
                  style: Theme.of(context).textTheme.titleMedium,
                ),
                if (_ordenes.isEmpty) const Text('Sin órdenes'),
                for (final o in _ordenes)
                  ListTile(
                    leading: const Icon(Icons.build),
                    title: Text(o.codigo),
                    subtitle: Text(
                      'Apertura ${fechaHoraTexto(o.fechaApertura)}',
                    ),
                    trailing: EtiquetaEstado(
                      o.estadoTexto,
                      color: colorEstado(o.estado),
                    ),
                    onTap: () => _verOrden(o.id),
                  ),
              ],
            ),
    );
  }
}
