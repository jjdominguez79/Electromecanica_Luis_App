import 'package:material_ui/material_ui.dart';

import '../api/api_client.dart';
import '../models/cliente.dart';
import 'buscador_lista.dart';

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
      builder: (_) => const _DialogoCliente(),
    );
    if (datos == null || !mounted) return;
    try {
      await widget.api.crearCliente(datos);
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
        leading: const Icon(Icons.person),
        title: Text(c.nombre),
        subtitle: Text(
          [c.nif, c.poblacion, c.telefono].whereType<String>().join(' · '),
        ),
        trailing: c.activo ? null : const Chip(label: Text('Baja')),
      ),
    );
  }
}

class _DialogoCliente extends StatefulWidget {
  const _DialogoCliente();

  @override
  State<_DialogoCliente> createState() => _DialogoClienteState();
}

class _DialogoClienteState extends State<_DialogoCliente> {
  final _form = GlobalKey<FormState>();
  final _nombre = TextEditingController();
  final _nif = TextEditingController();
  final _telefono = TextEditingController();
  final _poblacion = TextEditingController();

  String? _valor(TextEditingController c) =>
      c.text.trim().isEmpty ? null : c.text.trim();

  @override
  void dispose() {
    for (final c in [_nombre, _nif, _telefono, _poblacion]) {
      c.dispose();
    }
    super.dispose();
  }

  @override
  Widget build(BuildContext context) {
    return AlertDialog(
      title: const Text('Nuevo cliente'),
      content: Form(
        key: _form,
        child: SizedBox(
          width: 400,
          child: Column(
            mainAxisSize: MainAxisSize.min,
            children: [
              TextFormField(
                controller: _nombre,
                decoration: const InputDecoration(
                  labelText: 'Nombre o razón social *',
                ),
                validator: (v) =>
                    (v == null || v.trim().isEmpty) ? 'Obligatorio' : null,
              ),
              TextFormField(
                controller: _nif,
                decoration: const InputDecoration(labelText: 'NIF / CIF'),
              ),
              TextFormField(
                controller: _telefono,
                decoration: const InputDecoration(labelText: 'Teléfono'),
              ),
              TextFormField(
                controller: _poblacion,
                decoration: const InputDecoration(labelText: 'Población'),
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
            Navigator.pop(
              context,
              ClienteNuevo(
                nombre: _nombre.text.trim(),
                nif: _valor(_nif),
                telefono: _valor(_telefono),
                poblacion: _valor(_poblacion),
              ),
            );
          },
          child: const Text('Guardar'),
        ),
      ],
    );
  }
}
