import 'package:material_ui/material_ui.dart';

import '../api/api_client.dart';
import '../models/cliente.dart';
import 'buscador_lista.dart';
import 'cliente_screen.dart';

class ClientesScreen extends StatefulWidget {
  const ClientesScreen({super.key, required this.api});
  final ApiClient api;

  @override
  State<ClientesScreen> createState() => _ClientesScreenState();
}

class _ClientesScreenState extends State<ClientesScreen> {
  final _lista = GlobalKey<BuscadorListaState<Cliente>>();

  Future<void> _nuevoCliente() async {
    final datos = await showDialog<ClienteNuevo>(
      context: context,
      builder: (_) => const DialogoCliente(),
    );
    if (datos == null || !mounted) return;
    try {
      final cliente = await widget.api.crearCliente(datos);
      await _lista.currentState?.recargar();
      if (!mounted) return;
      await Navigator.push(
        context,
        MaterialPageRoute<void>(
          builder: (_) => ClienteScreen(api: widget.api, id: cliente.id),
        ),
      );
      await _lista.currentState?.recargar();
    } catch (e) {
      if (!mounted) return;
      ScaffoldMessenger.of(context).showSnackBar(SnackBar(content: Text('$e')));
    }
  }

  @override
  Widget build(BuildContext context) {
    return BuscadorLista<Cliente>(
      key: _lista,
      etiquetaBusqueda: 'Buscar por nombre o NIF',
      cargar: (texto) => widget.api.clientes(q: texto),
      acciones: [
        FilledButton.icon(
          onPressed: _nuevoCliente,
          icon: const Icon(Icons.person_add),
          label: const Text('Nuevo cliente'),
        ),
      ],
      itemBuilder: (context, c) => ListTile(
        leading: CircleAvatar(
          child: Text(c.nombre.isEmpty ? '?' : c.nombre[0].toUpperCase()),
        ),
        title: Text(c.nombre),
        subtitle: Text(
          [
            c.nif,
            c.poblacion,
            c.telefono,
            c.email,
          ].whereType<String>().where((s) => s.isNotEmpty).join(' · '),
        ),
        trailing: c.activo
            ? const Icon(Icons.chevron_right)
            : const Chip(label: Text('Baja')),
        onTap: () async {
          await Navigator.push(
            context,
            MaterialPageRoute<void>(
              builder: (_) => ClienteScreen(api: widget.api, id: c.id),
            ),
          );
          await _lista.currentState?.recargar();
        },
      ),
    );
  }
}

class DialogoCliente extends StatefulWidget {
  const DialogoCliente({super.key, this.inicial});
  final Cliente? inicial;

  @override
  State<DialogoCliente> createState() => _DialogoClienteState();
}

class _DialogoClienteState extends State<DialogoCliente> {
  final _form = GlobalKey<FormState>();
  late final Map<String, TextEditingController> _c;
  late String _tipo;

  @override
  void initState() {
    super.initState();
    final c = widget.inicial;
    _tipo = c?.tipo ?? 'particular';
    _c = {
      'nombre': TextEditingController(text: c?.nombre),
      'nif': TextEditingController(text: c?.nif),
      'direccion': TextEditingController(text: c?.direccion),
      'cp': TextEditingController(text: c?.codigoPostal),
      'poblacion': TextEditingController(text: c?.poblacion),
      'provincia': TextEditingController(text: c?.provincia),
      'telefono': TextEditingController(text: c?.telefono),
      'email': TextEditingController(text: c?.email),
      'forma_pago': TextEditingController(text: c?.formaPago),
      'dias_pago': TextEditingController(text: '${c?.diasPago ?? 0}'),
      'notas': TextEditingController(text: c?.notas),
    };
  }

  String? _valor(String clave) {
    final texto = _c[clave]!.text.trim();
    return texto.isEmpty ? null : texto;
  }

  @override
  void dispose() {
    for (final c in _c.values) {
      c.dispose();
    }
    super.dispose();
  }

  @override
  Widget build(BuildContext context) {
    InputDecoration decoracion(String texto) =>
        InputDecoration(labelText: texto);
    return AlertDialog(
      title: Text(widget.inicial == null ? 'Nuevo cliente' : 'Editar cliente'),
      content: Form(
        key: _form,
        child: SizedBox(
          width: 650,
          child: SingleChildScrollView(
            child: Column(
              mainAxisSize: MainAxisSize.min,
              children: [
                TextFormField(
                  controller: _c['nombre'],
                  decoration: decoracion('Nombre o razón social *'),
                  validator: (v) =>
                      (v == null || v.trim().isEmpty) ? 'Obligatorio' : null,
                ),
                Row(
                  children: [
                    Expanded(
                      child: TextFormField(
                        controller: _c['nif'],
                        decoration: decoracion('NIF / CIF'),
                      ),
                    ),
                    const SizedBox(width: 12),
                    Expanded(
                      child: DropdownButtonFormField<String>(
                        initialValue: _tipo,
                        decoration: decoracion('Tipo'),
                        items: const [
                          DropdownMenuItem(
                            value: 'particular',
                            child: Text('Particular'),
                          ),
                          DropdownMenuItem(
                            value: 'empresa',
                            child: Text('Empresa'),
                          ),
                        ],
                        onChanged: (v) => _tipo = v!,
                      ),
                    ),
                  ],
                ),
                TextFormField(
                  controller: _c['direccion'],
                  decoration: decoracion('Dirección'),
                ),
                Row(
                  children: [
                    SizedBox(
                      width: 130,
                      child: TextFormField(
                        controller: _c['cp'],
                        decoration: decoracion('Código postal'),
                      ),
                    ),
                    const SizedBox(width: 12),
                    Expanded(
                      child: TextFormField(
                        controller: _c['poblacion'],
                        decoration: decoracion('Población'),
                      ),
                    ),
                    const SizedBox(width: 12),
                    Expanded(
                      child: TextFormField(
                        controller: _c['provincia'],
                        decoration: decoracion('Provincia'),
                      ),
                    ),
                  ],
                ),
                Row(
                  children: [
                    Expanded(
                      child: TextFormField(
                        controller: _c['telefono'],
                        decoration: decoracion('Teléfono'),
                      ),
                    ),
                    const SizedBox(width: 12),
                    Expanded(
                      child: TextFormField(
                        controller: _c['email'],
                        keyboardType: TextInputType.emailAddress,
                        decoration: decoracion('Email'),
                        validator: (v) =>
                            v != null && v.trim().isNotEmpty && !v.contains('@')
                            ? 'Email no válido'
                            : null,
                      ),
                    ),
                  ],
                ),
                Row(
                  children: [
                    Expanded(
                      child: TextFormField(
                        controller: _c['forma_pago'],
                        decoration: decoracion('Forma de pago habitual'),
                      ),
                    ),
                    const SizedBox(width: 12),
                    SizedBox(
                      width: 150,
                      child: TextFormField(
                        controller: _c['dias_pago'],
                        keyboardType: TextInputType.number,
                        decoration: decoracion('Días de pago'),
                      ),
                    ),
                  ],
                ),
                TextFormField(
                  controller: _c['notas'],
                  maxLines: 3,
                  decoration: decoracion('Notas internas'),
                ),
              ],
            ),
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
            Navigator.pop(
              context,
              ClienteNuevo(
                nombre: _c['nombre']!.text.trim(),
                nif: _valor('nif'),
                tipo: _tipo,
                direccion: _valor('direccion'),
                codigoPostal: _valor('cp'),
                poblacion: _valor('poblacion'),
                provincia: _valor('provincia'),
                telefono: _valor('telefono'),
                email: _valor('email'),
                formaPago: _valor('forma_pago'),
                diasPago: int.tryParse(_c['dias_pago']!.text) ?? 0,
                notas: _valor('notas'),
              ),
            );
          },
          child: const Text('Guardar'),
        ),
      ],
    );
  }
}
