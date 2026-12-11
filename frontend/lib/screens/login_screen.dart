import 'package:material_ui/material_ui.dart';

import '../api/api_client.dart';
import '../models/taller.dart';

class LoginScreen extends StatefulWidget {
  const LoginScreen({super.key, required this.api, required this.alEntrar});

  final ApiClient api;
  final void Function(Usuario) alEntrar;

  @override
  State<LoginScreen> createState() => _LoginScreenState();
}

class _LoginScreenState extends State<LoginScreen> {
  final _usuario = TextEditingController();
  final _password = TextEditingController();
  String? _error;
  bool _entrando = false;

  Future<void> _entrar() async {
    if (_usuario.text.trim().isEmpty || _password.text.isEmpty) {
      setState(() => _error = 'Escribe el usuario y la contraseña');
      return;
    }
    setState(() {
      _entrando = true;
      _error = null;
    });
    try {
      final u = await widget.api.login(_usuario.text.trim(), _password.text);
      widget.alEntrar(u);
    } catch (e) {
      setState(() => _error = '$e');
    } finally {
      if (mounted) setState(() => _entrando = false);
    }
  }

  @override
  Widget build(BuildContext context) {
    return Scaffold(
      body: Center(
        child: SingleChildScrollView(
          padding: const EdgeInsets.all(16),
          child: ConstrainedBox(
            constraints: const BoxConstraints(maxWidth: 360),
            child: Card(
              child: Padding(
                padding: const EdgeInsets.all(24),
                child: AutofillGroup(
                  child: Column(
                    mainAxisSize: MainAxisSize.min,
                    crossAxisAlignment: CrossAxisAlignment.stretch,
                    children: [
                      Text(
                        'Electromecánica Luis',
                        style: Theme.of(context).textTheme.headlineSmall,
                        textAlign: TextAlign.center,
                      ),
                      const SizedBox(height: 24),
                      TextField(
                        controller: _usuario,
                        autofillHints: const [AutofillHints.username],
                        decoration: const InputDecoration(labelText: 'Usuario'),
                      ),
                      TextField(
                        controller: _password,
                        obscureText: true,
                        autofillHints: const [AutofillHints.password],
                        decoration: const InputDecoration(
                          labelText: 'Contraseña',
                        ),
                        onSubmitted: (_) => _entrar(),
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
                      FilledButton(
                        onPressed: _entrando ? null : _entrar,
                        child: const Text('Entrar'),
                      ),
                    ],
                  ),
                ),
              ),
            ),
          ),
        ),
      ),
    );
  }
}
