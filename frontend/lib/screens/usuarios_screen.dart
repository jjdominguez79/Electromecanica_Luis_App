import 'package:material_ui/material_ui.dart';

import '../api/api_client.dart';
import '../models/taller.dart';
import 'comun.dart';

class UsuariosScreen extends StatefulWidget {
  const UsuariosScreen({super.key, required this.api, required this.usuario});

  final ApiClient api;
  final Usuario usuario;

  @override
  State<UsuariosScreen> createState() => _UsuariosScreenState();
}

class _UsuariosScreenState extends State<UsuariosScreen> {
  late Future<List<Usuario>> _usuarios = widget.api.usuarios();

  void _recargar() => setState(() => _usuarios = widget.api.usuarios());

  Future<void> _editar([Usuario? usuario]) async {
    final empleados = await ejecutar(context, widget.api.empleados);
    if (!mounted || empleados == null) return;
    final guardado = await showDialog<bool>(
      context: context,
      builder: (context) => _EditorUsuario(
        api: widget.api,
        usuario: usuario,
        propiaCuenta: usuario?.id == widget.usuario.id,
        fichasLibres: empleados.where((e) => e.usuarioId == null).toList(),
      ),
    );
    if (guardado == true && mounted) _recargar();
  }

  @override
  Widget build(BuildContext context) => Column(
    children: [
      ListTile(
        title: const Text('Usuarios'),
        trailing: FilledButton.icon(
          onPressed: () => _editar(),
          icon: const Icon(Icons.person_add),
          label: const Text('Nuevo usuario'),
        ),
      ),
      Expanded(
        child: FutureBuilder<List<Usuario>>(
          future: _usuarios,
          builder: (context, snapshot) {
            if (snapshot.hasError) {
              return Center(
                child: TextButton(
                  onPressed: _recargar,
                  child: Text('${snapshot.error}. Reintentar'),
                ),
              );
            }
            if (!snapshot.hasData) {
              return const Center(child: CircularProgressIndicator());
            }
            return ListView(
              children: [
                for (final u in snapshot.data!)
                  ListTile(
                    title: Text(u.nombre),
                    subtitle: Text(
                      '${u.username} · ${u.esAdmin ? 'Administrador' : 'Empleado'}'
                      '${u.activo ? '' : ' · Inactivo'}',
                    ),
                    trailing: IconButton(
                      tooltip: 'Editar usuario',
                      onPressed: () => _editar(u),
                      icon: const Icon(Icons.edit),
                    ),
                  ),
              ],
            );
          },
        ),
      ),
    ],
  );
}

class _EditorUsuario extends StatefulWidget {
  const _EditorUsuario({
    required this.api,
    required this.usuario,
    required this.propiaCuenta,
    required this.fichasLibres,
  });

  final ApiClient api;
  final Usuario? usuario;
  final bool propiaCuenta;
  final List<Empleado> fichasLibres;

  @override
  State<_EditorUsuario> createState() => _EditorUsuarioState();
}

class _EditorUsuarioState extends State<_EditorUsuario> {
  final _form = GlobalKey<FormState>();
  late final _username = TextEditingController(text: widget.usuario?.username);
  late final _nombre = TextEditingController(text: widget.usuario?.nombre);
  final _password = TextEditingController();
  late var _rol = widget.usuario?.rol ?? 'empleado';
  late var _activo = widget.usuario?.activo ?? true;
  int? _empleadoId;
  String? _error;
  bool _guardando = false;

  @override
  void dispose() {
    _username.dispose();
    _nombre.dispose();
    _password.dispose();
    super.dispose();
  }

  Future<void> _guardar() async {
    if (!_form.currentState!.validate()) return;
    setState(() {
      _guardando = true;
      _error = null;
    });
    try {
      await widget.api.guardarUsuario({
        if (widget.usuario == null) 'username': _username.text.trim(),
        'nombre': _nombre.text.trim(),
        'rol': _rol,
        'activo': _activo,
        if (_password.text.isNotEmpty) 'password': _password.text,
        if (_empleadoId != null) 'empleado_id': _empleadoId,
      }, id: widget.usuario?.id);
      if (mounted) Navigator.of(context).pop(true);
    } catch (e) {
      if (mounted) {
        setState(() {
          _error = e.toString();
          _guardando = false;
        });
      }
    }
  }

  @override
  Widget build(BuildContext context) => AlertDialog(
    title: Text(widget.usuario == null ? 'Nuevo usuario' : 'Editar usuario'),
    content: SizedBox(
      width: 420,
      child: Form(
        key: _form,
        child: SingleChildScrollView(
          child: Column(
            mainAxisSize: MainAxisSize.min,
            children: [
              TextFormField(
                controller: _username,
                enabled: !_guardando && widget.usuario == null,
                decoration: const InputDecoration(labelText: 'Usuario'),
                validator: (v) => v!.trim().length < 3 || v.trim().length > 50
                    ? 'Escribe entre 3 y 50 caracteres'
                    : null,
              ),
              TextFormField(
                controller: _nombre,
                enabled: !_guardando,
                decoration: const InputDecoration(labelText: 'Nombre'),
                validator: (v) => v!.trim().isEmpty || v.trim().length > 120
                    ? 'Escribe entre 1 y 120 caracteres'
                    : null,
              ),
              TextFormField(
                controller: _password,
                enabled: !_guardando,
                obscureText: true,
                decoration: InputDecoration(
                  labelText: widget.usuario == null
                      ? 'Contraseña'
                      : 'Nueva contraseña (opcional)',
                ),
                validator: (v) {
                  if (widget.usuario != null && v!.isEmpty) return null;
                  return v!.length < 8 || v.length > 128
                      ? 'Escribe entre 8 y 128 caracteres'
                      : null;
                },
              ),
              DropdownButtonFormField<String>(
                initialValue: _rol,
                decoration: const InputDecoration(labelText: 'Rol'),
                items: const [
                  DropdownMenuItem(value: 'empleado', child: Text('Empleado')),
                  DropdownMenuItem(
                    value: 'admin',
                    child: Text('Administrador'),
                  ),
                ],
                onChanged: _guardando || widget.propiaCuenta
                    ? null
                    : (v) => setState(() => _rol = v!),
              ),
              if (_rol == 'empleado')
                DropdownButtonFormField<int>(
                  initialValue: _empleadoId,
                  isExpanded: true,
                  decoration: const InputDecoration(
                    labelText: 'Ficha de empleado',
                  ),
                  items: [
                    DropdownMenuItem(
                      child: Text(
                        widget.usuario?.empleadoId == null
                            ? 'Crear una ficha'
                            : 'Mantener la ficha actual',
                      ),
                    ),
                    for (final e in widget.fichasLibres)
                      DropdownMenuItem(value: e.id, child: Text(e.nombre)),
                  ],
                  onChanged: _guardando
                      ? null
                      : (v) => setState(() => _empleadoId = v),
                ),
              SwitchListTile(
                title: const Text('Activo'),
                value: _activo,
                onChanged: _guardando || widget.propiaCuenta
                    ? null
                    : (v) => setState(() => _activo = v),
              ),
              if (_error != null)
                Text(
                  _error!,
                  style: TextStyle(color: Theme.of(context).colorScheme.error),
                ),
            ],
          ),
        ),
      ),
    ),
    actions: [
      TextButton(
        onPressed: _guardando ? null : () => Navigator.pop(context),
        child: const Text('Cancelar'),
      ),
      FilledButton(
        onPressed: _guardando ? null : _guardar,
        child: const Text('Guardar'),
      ),
    ],
  );
}
