import 'package:material_ui/material_ui.dart';

import '../api/api_client.dart';
import '../models/taller.dart';

class ConfiguracionInicialScreen extends StatefulWidget {
  const ConfiguracionInicialScreen({
    super.key,
    required this.api,
    required this.alCompletar,
  });

  final ApiClient api;
  final void Function(Usuario) alCompletar;

  @override
  State<ConfiguracionInicialScreen> createState() =>
      _ConfiguracionInicialScreenState();
}

class _ConfiguracionInicialScreenState
    extends State<ConfiguracionInicialScreen> {
  final _form = GlobalKey<FormState>();
  final _usuario = TextEditingController(text: 'Gestinem');
  final _nombre = TextEditingController(text: 'Gestinem');
  final _password = TextEditingController();
  final _repeticion = TextEditingController();
  bool _guardando = false;
  String? _error;

  @override
  void dispose() {
    _usuario.dispose();
    _nombre.dispose();
    _password.dispose();
    _repeticion.dispose();
    super.dispose();
  }

  Future<void> _crear() async {
    if (!_form.currentState!.validate()) return;
    setState(() {
      _guardando = true;
      _error = null;
    });
    try {
      final usuario = await widget.api.crearPrimerAdministrador(
        usuario: _usuario.text.trim(),
        nombre: _nombre.text.trim(),
        password: _password.text,
      );
      widget.alCompletar(usuario);
    } catch (e) {
      if (mounted) setState(() => _error = e.toString());
    } finally {
      if (mounted) setState(() => _guardando = false);
    }
  }

  @override
  Widget build(BuildContext context) => Scaffold(
    body: Center(
      child: SingleChildScrollView(
        padding: const EdgeInsets.all(16),
        child: ConstrainedBox(
          constraints: const BoxConstraints(maxWidth: 460),
          child: Card(
            child: Padding(
              padding: const EdgeInsets.all(28),
              child: Form(
                key: _form,
                child: AutofillGroup(
                  child: Column(
                    mainAxisSize: MainAxisSize.min,
                    crossAxisAlignment: CrossAxisAlignment.stretch,
                    children: [
                      Icon(
                        Icons.admin_panel_settings,
                        size: 52,
                        color: Theme.of(context).colorScheme.primary,
                      ),
                      const SizedBox(height: 12),
                      Text(
                        'Configuración inicial',
                        style: Theme.of(context).textTheme.headlineSmall,
                        textAlign: TextAlign.center,
                      ),
                      const SizedBox(height: 8),
                      const Text(
                        'Crea la cuenta administradora principal. Este asistente solo aparece una vez; después podrás crear el resto de usuarios desde la aplicación.',
                        textAlign: TextAlign.center,
                      ),
                      const SizedBox(height: 24),
                      TextFormField(
                        controller: _usuario,
                        enabled: !_guardando,
                        autofillHints: const [AutofillHints.newUsername],
                        decoration: const InputDecoration(
                          labelText: 'Usuario administrador',
                        ),
                        validator: (v) =>
                            v == null ||
                                v.trim().length < 3 ||
                                v.trim().length > 50
                            ? 'Escribe entre 3 y 50 caracteres'
                            : null,
                      ),
                      TextFormField(
                        controller: _nombre,
                        enabled: !_guardando,
                        decoration: const InputDecoration(
                          labelText: 'Nombre visible',
                        ),
                        validator: (v) =>
                            v == null ||
                                v.trim().isEmpty ||
                                v.trim().length > 120
                            ? 'Escribe entre 1 y 120 caracteres'
                            : null,
                      ),
                      TextFormField(
                        controller: _password,
                        enabled: !_guardando,
                        obscureText: true,
                        autofillHints: const [AutofillHints.newPassword],
                        decoration: const InputDecoration(
                          labelText: 'Contraseña',
                        ),
                        validator: (v) =>
                            v == null || v.length < 8 || v.length > 128
                            ? 'Escribe entre 8 y 128 caracteres'
                            : null,
                      ),
                      TextFormField(
                        controller: _repeticion,
                        enabled: !_guardando,
                        obscureText: true,
                        decoration: const InputDecoration(
                          labelText: 'Repite la contraseña',
                        ),
                        validator: (v) => v != _password.text
                            ? 'Las contraseñas no coinciden'
                            : null,
                        onFieldSubmitted: (_) => _crear(),
                      ),
                      if (_error != null) ...[
                        const SizedBox(height: 12),
                        Text(
                          _error!,
                          style: TextStyle(
                            color: Theme.of(context).colorScheme.error,
                          ),
                        ),
                      ],
                      const SizedBox(height: 24),
                      FilledButton.icon(
                        onPressed: _guardando ? null : _crear,
                        icon: const Icon(Icons.check),
                        label: Text(
                          _guardando
                              ? 'Creando administrador…'
                              : 'Crear administrador y entrar',
                        ),
                      ),
                    ],
                  ),
                ),
              ),
            ),
          ),
        ),
      ),
    ),
  );
}
