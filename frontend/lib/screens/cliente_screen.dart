import 'package:material_ui/material_ui.dart';
import 'package:url_launcher/url_launcher.dart';

import '../api/api_client.dart';
import '../formato.dart';
import '../models/cliente.dart';
import '../models/factura.dart';
import '../models/vehiculo.dart';
import 'clientes_screen.dart';
import 'comun.dart';
import 'editor_lineas.dart';
import 'factura_screen.dart';
import 'presupuesto_screen.dart';

class ClienteScreen extends StatefulWidget {
  const ClienteScreen({super.key, required this.api, required this.id});

  final ApiClient api;
  final int id;

  @override
  State<ClienteScreen> createState() => _ClienteScreenState();
}

class _ClienteScreenState extends State<ClienteScreen> {
  FichaCliente? _ficha;

  @override
  void initState() {
    super.initState();
    _cargar();
  }

  Future<void> _cargar() async {
    final ficha = await ejecutar(
      context,
      () => widget.api.fichaCliente(widget.id),
    );
    if (ficha != null && mounted) setState(() => _ficha = ficha);
  }

  Future<bool> _confirmar(String titulo, String texto) async =>
      await showDialog<bool>(
        context: context,
        builder: (context) => AlertDialog(
          title: Text(titulo),
          content: Text(texto),
          actions: [
            TextButton(
              onPressed: () => Navigator.pop(context, false),
              child: const Text('Cancelar'),
            ),
            FilledButton(
              onPressed: () => Navigator.pop(context, true),
              child: const Text('Confirmar'),
            ),
          ],
        ),
      ) ??
      false;

  Future<void> _editar(Cliente c) async {
    final datos = await showDialog<ClienteNuevo>(
      context: context,
      builder: (_) => DialogoCliente(inicial: c),
    );
    if (datos == null) return;
    if (!mounted) return;
    final actualizado = await ejecutar(
      context,
      () => widget.api.actualizarCliente(c.id, datos),
    );
    if (actualizado != null) await _cargar();
  }

  Future<void> _cambiarEstado(Cliente c) async {
    if (c.activo) {
      if (!await _confirmar(
        'Dar de baja',
        'La ficha y todo su historial se conservarán. El cliente quedará marcado como inactivo.',
      )) {
        return;
      }
      if (!mounted) return;
      final ok = await ejecutar(context, () => widget.api.darBajaCliente(c.id));
      if (ok == true) await _cargar();
    } else {
      final actualizado = await ejecutar(
        context,
        () => widget.api.reactivarCliente(c.id),
      );
      if (actualizado != null) await _cargar();
    }
  }

  Future<void> _eliminar(Cliente c) async {
    if (!await _confirmar(
      'Eliminar definitivamente',
      'Solo será posible si nunca se ha generado una recepción, presupuesto, orden o factura. Los vehículos quedarán sin titular.',
    )) {
      return;
    }
    if (!mounted) return;
    final resultado = await ejecutar(
      context,
      () => widget.api.eliminarCliente(c.id),
    );
    if (resultado == true && mounted) Navigator.pop(context);
  }

  Future<_Mensaje?> _pedirMensaje(String canal) async {
    final asunto = TextEditingController(
      text: canal == 'email' ? 'Electromecánica Luis' : '',
    );
    final mensaje = TextEditingController();
    final r = await showDialog<_Mensaje>(
      context: context,
      builder: (context) => AlertDialog(
        title: Text(canal == 'email' ? 'Enviar email' : 'Enviar WhatsApp'),
        content: SizedBox(
          width: 500,
          child: Column(
            mainAxisSize: MainAxisSize.min,
            children: [
              if (canal == 'email')
                TextField(
                  controller: asunto,
                  decoration: const InputDecoration(labelText: 'Asunto'),
                ),
              TextField(
                controller: mensaje,
                minLines: 3,
                maxLines: 7,
                decoration: const InputDecoration(labelText: 'Mensaje'),
              ),
            ],
          ),
        ),
        actions: [
          TextButton(
            onPressed: () => Navigator.pop(context),
            child: const Text('Cancelar'),
          ),
          FilledButton.icon(
            onPressed: () => Navigator.pop(
              context,
              _Mensaje(asunto.text.trim(), mensaje.text.trim()),
            ),
            icon: const Icon(Icons.open_in_new),
            label: const Text('Abrir aplicación'),
          ),
        ],
      ),
    );
    asunto.dispose();
    mensaje.dispose();
    return r;
  }

  Future<void> _comunicar(Cliente c, String canal) async {
    final destino = canal == 'email' ? c.email : c.telefono;
    if (destino == null || destino.trim().isEmpty) {
      ScaffoldMessenger.of(context).showSnackBar(
        SnackBar(
          content: Text(
            canal == 'email'
                ? 'Añade primero un email a la ficha.'
                : 'Añade primero un teléfono a la ficha.',
          ),
        ),
      );
      return;
    }
    final contenido = await _pedirMensaje(canal);
    if (contenido == null) return;
    final Uri uri;
    if (canal == 'email') {
      uri = Uri(
        scheme: 'mailto',
        path: destino,
        queryParameters: {
          if (contenido.asunto.isNotEmpty) 'subject': contenido.asunto,
          if (contenido.mensaje.isNotEmpty) 'body': contenido.mensaje,
        },
      );
    } else {
      final numero = destino.replaceAll(RegExp(r'[^0-9+]'), '');
      uri = Uri.https('wa.me', '/${numero.replaceFirst('+', '')}', {
        if (contenido.mensaje.isNotEmpty) 'text': contenido.mensaje,
      });
    }
    try {
      final abierto = await launchUrl(
        uri,
        mode: LaunchMode.externalApplication,
      );
      if (!abierto) throw Exception('No hay una aplicación disponible');
      await widget.api.registrarComunicacion(
        c.id,
        canal: canal,
        destinatario: destino,
        asunto: contenido.asunto.isEmpty ? null : contenido.asunto,
        mensaje: contenido.mensaje.isEmpty ? null : contenido.mensaje,
      );
      await _cargar();
    } catch (e) {
      if (!mounted) return;
      ScaffoldMessenger.of(context).showSnackBar(
        SnackBar(content: Text('No se pudo abrir la comunicación: $e')),
      );
    }
  }

  Future<void> _nuevoVehiculo(Cliente c) async {
    final datos = await showDialog<Map<String, dynamic>>(
      context: context,
      builder: (_) => _DialogoVehiculo(clienteId: c.id),
    );
    if (datos == null) return;
    if (!mounted) return;
    final creado = await ejecutar(
      context,
      () => widget.api.crearVehiculo(datos),
    );
    if (creado != null) await _cargar();
  }

  Future<Vehiculo?> _elegirVehiculo(List<Vehiculo> vehiculos) async {
    if (vehiculos.isEmpty) return null;
    if (vehiculos.length == 1) return vehiculos.first;
    return showDialog<Vehiculo>(
      context: context,
      builder: (context) => SimpleDialog(
        title: const Text('Vehículo del presupuesto'),
        children: [
          for (final v in vehiculos)
            SimpleDialogOption(
              onPressed: () => Navigator.pop(context, v),
              child: ListTile(
                leading: const Icon(Icons.directions_car),
                title: Text(v.matricula),
                subtitle: Text(v.descripcion),
              ),
            ),
        ],
      ),
    );
  }

  Future<void> _nuevoPresupuesto(
    FichaCliente ficha, [
    Vehiculo? inicial,
  ]) async {
    final vehiculo = inicial ?? await _elegirVehiculo(ficha.vehiculos);
    if (vehiculo == null) {
      if (ficha.vehiculos.isEmpty && mounted) {
        ScaffoldMessenger.of(context).showSnackBar(
          const SnackBar(content: Text('Vincula primero un vehículo.')),
        );
      }
      return;
    }
    if (!mounted) return;
    final lineas = await dialogoLineas(
      context,
      titulo: 'Nuevo presupuesto · ${vehiculo.matricula}',
    );
    if (lineas == null || lineas.isEmpty) return;
    if (!mounted) return;
    final presupuesto = await ejecutar(
      context,
      () => widget.api.crearPresupuesto(
        clienteId: ficha.cliente.id,
        vehiculoId: vehiculo.id,
        lineas: lineas,
      ),
    );
    if (presupuesto != null && mounted) {
      await Navigator.push(
        context,
        MaterialPageRoute<void>(
          builder: (_) =>
              PresupuestoScreen(api: widget.api, id: presupuesto.id),
        ),
      );
      await _cargar();
    }
  }

  Future<void> _cobrar(FacturaResumen f) async {
    final importe = TextEditingController(text: f.pendiente.toStringAsFixed(2));
    final referencia = TextEditingController();
    var medio = 'efectivo';
    final ok = await showDialog<bool>(
      context: context,
      builder: (context) => StatefulBuilder(
        builder: (context, setState) => AlertDialog(
          title: Text('Registrar cobro · ${f.codigo}'),
          content: Column(
            mainAxisSize: MainAxisSize.min,
            children: [
              TextField(
                controller: importe,
                keyboardType: const TextInputType.numberWithOptions(
                  decimal: true,
                ),
                decoration: const InputDecoration(labelText: 'Importe (€)'),
              ),
              DropdownButtonFormField<String>(
                initialValue: medio,
                decoration: const InputDecoration(labelText: 'Medio'),
                items: [
                  for (final e in mediosPago.entries)
                    if (e.key != 'compensacion')
                      DropdownMenuItem(value: e.key, child: Text(e.value)),
                ],
                onChanged: (v) => setState(() => medio = v!),
              ),
              TextField(
                controller: referencia,
                decoration: const InputDecoration(labelText: 'Referencia'),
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
              child: const Text('Registrar'),
            ),
          ],
        ),
      ),
    );
    if (ok == true) {
      if (!mounted) return;
      final cobrado = await ejecutar(
        context,
        () => widget.api.cobrar(
          f.id,
          importe: importe.text.replaceAll(',', '.'),
          medio: medio,
          referencia: referencia.text.trim().isEmpty
              ? null
              : referencia.text.trim(),
        ),
      );
      if (cobrado != null) await _cargar();
    }
    importe.dispose();
    referencia.dispose();
  }

  @override
  Widget build(BuildContext context) {
    final ficha = _ficha;
    if (ficha == null) {
      return const Scaffold(body: Center(child: CircularProgressIndicator()));
    }
    final c = ficha.cliente;
    return DefaultTabController(
      length: 5,
      child: Scaffold(
        appBar: AppBar(
          title: Text(c.nombre),
          actions: [
            IconButton(
              tooltip: 'Email',
              onPressed: () => _comunicar(c, 'email'),
              icon: const Icon(Icons.email_outlined),
            ),
            IconButton(
              tooltip: 'WhatsApp',
              onPressed: () => _comunicar(c, 'whatsapp'),
              icon: const Icon(Icons.chat_outlined),
            ),
            IconButton(
              tooltip: 'Editar',
              onPressed: () => _editar(c),
              icon: const Icon(Icons.edit),
            ),
            PopupMenuButton<String>(
              onSelected: (v) {
                if (v == 'estado') _cambiarEstado(c);
                if (v == 'eliminar') _eliminar(c);
              },
              itemBuilder: (_) => [
                PopupMenuItem(
                  value: 'estado',
                  child: Text(c.activo ? 'Dar de baja' : 'Reactivar'),
                ),
                const PopupMenuItem(
                  value: 'eliminar',
                  child: Text('Eliminar definitivamente'),
                ),
              ],
            ),
          ],
          bottom: const TabBar(
            isScrollable: true,
            tabs: [
              Tab(icon: Icon(Icons.person_outline), text: 'Ficha'),
              Tab(icon: Icon(Icons.directions_car), text: 'Vehículos'),
              Tab(
                icon: Icon(Icons.request_quote_outlined),
                text: 'Presupuestos',
              ),
              Tab(icon: Icon(Icons.receipt_long), text: 'Facturas y cobros'),
              Tab(icon: Icon(Icons.forum_outlined), text: 'Comunicaciones'),
            ],
          ),
        ),
        body: TabBarView(
          children: [
            _resumen(ficha),
            _vehiculos(ficha),
            _presupuestos(ficha),
            _facturas(ficha),
            _comunicaciones(ficha),
          ],
        ),
      ),
    );
  }

  Widget _resumen(FichaCliente f) {
    final c = f.cliente;
    return ListView(
      padding: const EdgeInsets.all(20),
      children: [
        if (!c.activo)
          Card(
            color: Theme.of(context).colorScheme.errorContainer,
            child: const ListTile(
              leading: Icon(Icons.person_off),
              title: Text('Cliente dado de baja'),
              subtitle: Text('El historial se conserva y puede reactivarse.'),
            ),
          ),
        Wrap(
          spacing: 16,
          runSpacing: 16,
          children: [
            _dato(Icons.badge_outlined, 'NIF / CIF', c.nif ?? 'Sin informar'),
            _dato(
              Icons.home_outlined,
              'Domicilio',
              c.domicilio.isEmpty ? 'Sin informar' : c.domicilio,
            ),
            _dato(
              Icons.phone_outlined,
              'Teléfono',
              c.telefono ?? 'Sin informar',
            ),
            _dato(Icons.email_outlined, 'Email', c.email ?? 'Sin informar'),
            _dato(
              Icons.payments_outlined,
              'Pago habitual',
              c.formaPago ?? 'Sin informar',
            ),
          ],
        ),
        const SizedBox(height: 20),
        Wrap(
          spacing: 12,
          runSpacing: 12,
          children: [
            _contador('Vehículos', f.vehiculos.length, Icons.directions_car),
            _contador(
              'Presupuestos',
              f.presupuestos.length,
              Icons.request_quote,
            ),
            _contador('Facturas', f.facturas.length, Icons.receipt_long),
            _contador('Comunicaciones', f.comunicaciones.length, Icons.forum),
          ],
        ),
        if (c.notas != null && c.notas!.isNotEmpty) ...[
          const SizedBox(height: 20),
          Card(
            child: ListTile(
              leading: const Icon(Icons.notes),
              title: const Text('Notas internas'),
              subtitle: Text(c.notas!),
            ),
          ),
        ],
      ],
    );
  }

  Widget _dato(IconData icono, String titulo, String valor) => SizedBox(
    width: 310,
    child: Card(
      child: ListTile(
        leading: Icon(icono),
        title: Text(titulo),
        subtitle: Text(valor),
      ),
    ),
  );

  Widget _contador(String texto, int cantidad, IconData icono) =>
      Chip(avatar: Icon(icono, size: 18), label: Text('$cantidad $texto'));

  Widget _vehiculos(FichaCliente f) => Column(
    children: [
      Padding(
        padding: const EdgeInsets.all(12),
        child: Align(
          alignment: Alignment.centerRight,
          child: FilledButton.icon(
            onPressed: () => _nuevoVehiculo(f.cliente),
            icon: const Icon(Icons.add),
            label: const Text('Vincular vehículo'),
          ),
        ),
      ),
      Expanded(
        child: f.vehiculos.isEmpty
            ? const Center(child: Text('No hay vehículos vinculados.'))
            : ListView.builder(
                itemCount: f.vehiculos.length,
                itemBuilder: (_, i) {
                  final v = f.vehiculos[i];
                  return ListTile(
                    leading: const Icon(Icons.directions_car),
                    title: Text(v.matricula),
                    subtitle: Text(
                      v.descripcion.isEmpty
                          ? 'Sin marca ni modelo'
                          : v.descripcion,
                    ),
                    trailing: FilledButton.tonalIcon(
                      onPressed: () => _nuevoPresupuesto(f, v),
                      icon: const Icon(Icons.request_quote_outlined),
                      label: const Text('Presupuesto'),
                    ),
                  );
                },
              ),
      ),
    ],
  );

  Widget _presupuestos(FichaCliente f) => Column(
    children: [
      Padding(
        padding: const EdgeInsets.all(12),
        child: Align(
          alignment: Alignment.centerRight,
          child: FilledButton.icon(
            onPressed: () => _nuevoPresupuesto(f),
            icon: const Icon(Icons.add),
            label: const Text('Nuevo presupuesto'),
          ),
        ),
      ),
      Expanded(
        child: f.presupuestos.isEmpty
            ? const Center(child: Text('No hay presupuestos.'))
            : ListView.builder(
                itemCount: f.presupuestos.length,
                itemBuilder: (_, i) {
                  final p = f.presupuestos[i];
                  return ListTile(
                    leading: const Icon(Icons.request_quote_outlined),
                    title: Text('${p.codigo} · ${p.matricula}'),
                    subtitle: Text('${fecha(p.fecha)} · ${p.estado}'),
                    trailing: Text(euros(p.total)),
                    onTap: () async {
                      await Navigator.push(
                        context,
                        MaterialPageRoute<void>(
                          builder: (_) =>
                              PresupuestoScreen(api: widget.api, id: p.id),
                        ),
                      );
                      await _cargar();
                    },
                  );
                },
              ),
      ),
    ],
  );

  Widget _facturas(FichaCliente f) => f.facturas.isEmpty
      ? const Center(child: Text('No hay facturas.'))
      : ListView.builder(
          itemCount: f.facturas.length,
          itemBuilder: (_, i) {
            final factura = f.facturas[i];
            return ListTile(
              leading: const Icon(Icons.receipt_long),
              title: Text('${factura.codigo} · ${euros(factura.total)}'),
              subtitle: Text(
                [
                  fecha(factura.fecha),
                  factura.matricula,
                  estadosCobro[factura.estadoCobro],
                ].whereType<String>().join(' · '),
              ),
              trailing: factura.pendiente != 0 && !factura.historica
                  ? FilledButton.tonal(
                      onPressed: () => _cobrar(factura),
                      child: Text('Cobrar ${euros(factura.pendiente)}'),
                    )
                  : const Icon(Icons.chevron_right),
              onTap: () async {
                await Navigator.push(
                  context,
                  MaterialPageRoute<void>(
                    builder: (_) =>
                        FacturaScreen(api: widget.api, id: factura.id),
                  ),
                );
                await _cargar();
              },
            );
          },
        );

  Widget _comunicaciones(FichaCliente f) => Column(
    children: [
      Padding(
        padding: const EdgeInsets.all(12),
        child: Wrap(
          spacing: 8,
          children: [
            FilledButton.icon(
              onPressed: () => _comunicar(f.cliente, 'email'),
              icon: const Icon(Icons.email_outlined),
              label: const Text('Email'),
            ),
            FilledButton.tonalIcon(
              onPressed: () => _comunicar(f.cliente, 'whatsapp'),
              icon: const Icon(Icons.chat_outlined),
              label: const Text('WhatsApp'),
            ),
          ],
        ),
      ),
      Expanded(
        child: f.comunicaciones.isEmpty
            ? const Center(child: Text('No hay comunicaciones registradas.'))
            : ListView.builder(
                itemCount: f.comunicaciones.length,
                itemBuilder: (_, i) {
                  final c = f.comunicaciones[i];
                  return ListTile(
                    leading: Icon(
                      c.canal == 'email'
                          ? Icons.email_outlined
                          : Icons.chat_outlined,
                    ),
                    title: Text(
                      c.asunto?.isNotEmpty == true
                          ? c.asunto!
                          : '${c.canal} · ${c.destinatario}',
                    ),
                    subtitle: Text(
                      [
                        fecha(c.fecha),
                        c.mensaje,
                      ].whereType<String>().join(' · '),
                    ),
                    trailing: const Chip(label: Text('Iniciada')),
                  );
                },
              ),
      ),
    ],
  );
}

class _Mensaje {
  const _Mensaje(this.asunto, this.mensaje);
  final String asunto;
  final String mensaje;
}

class _DialogoVehiculo extends StatefulWidget {
  const _DialogoVehiculo({required this.clienteId});
  final int clienteId;

  @override
  State<_DialogoVehiculo> createState() => _DialogoVehiculoState();
}

class _DialogoVehiculoState extends State<_DialogoVehiculo> {
  final _form = GlobalKey<FormState>();
  final _matricula = TextEditingController();
  final _marca = TextEditingController();
  final _modelo = TextEditingController();
  final _bastidor = TextEditingController();
  final _anio = TextEditingController();

  String? _valor(TextEditingController c) =>
      c.text.trim().isEmpty ? null : c.text.trim();

  @override
  void dispose() {
    for (final c in [_matricula, _marca, _modelo, _bastidor, _anio]) {
      c.dispose();
    }
    super.dispose();
  }

  @override
  Widget build(BuildContext context) => AlertDialog(
    title: const Text('Vincular vehículo'),
    content: Form(
      key: _form,
      child: SizedBox(
        width: 450,
        child: Column(
          mainAxisSize: MainAxisSize.min,
          children: [
            TextFormField(
              controller: _matricula,
              textCapitalization: TextCapitalization.characters,
              decoration: const InputDecoration(labelText: 'Matrícula *'),
              validator: (v) =>
                  v == null || v.trim().isEmpty ? 'Obligatorio' : null,
            ),
            Row(
              children: [
                Expanded(
                  child: TextField(
                    controller: _marca,
                    decoration: const InputDecoration(labelText: 'Marca'),
                  ),
                ),
                const SizedBox(width: 12),
                Expanded(
                  child: TextField(
                    controller: _modelo,
                    decoration: const InputDecoration(labelText: 'Modelo'),
                  ),
                ),
              ],
            ),
            TextField(
              controller: _bastidor,
              decoration: const InputDecoration(labelText: 'Bastidor'),
            ),
            TextField(
              controller: _anio,
              keyboardType: TextInputType.number,
              decoration: const InputDecoration(labelText: 'Año'),
            ),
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
          if (!_form.currentState!.validate()) return;
          Navigator.pop(context, {
            'cliente_id': widget.clienteId,
            'matricula': _matricula.text.trim(),
            'marca': _valor(_marca),
            'modelo': _valor(_modelo),
            'bastidor': _valor(_bastidor),
            'anio': int.tryParse(_anio.text),
          });
        },
        child: const Text('Guardar'),
      ),
    ],
  );
}
