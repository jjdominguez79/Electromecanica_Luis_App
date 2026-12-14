import 'package:intl/date_symbol_data_local.dart';
import 'package:material_ui/material_ui.dart';

import 'api/api_client.dart';
import 'models/taller.dart';
import 'screens/configuracion_inicial_screen.dart';
import 'screens/home_shell.dart';
import 'screens/login_screen.dart';

Future<void> main() async {
  WidgetsFlutterBinding.ensureInitialized();
  await initializeDateFormatting('es_ES');
  runApp(TallerApp(api: ApiClient()));
}

class TallerApp extends StatefulWidget {
  const TallerApp({super.key, required this.api});

  final ApiClient api;

  @override
  State<TallerApp> createState() => _TallerAppState();
}

class _TallerAppState extends State<TallerApp> {
  Usuario? _usuario;
  bool? _requiereConfiguracion;
  Object? _errorInicio;

  @override
  void initState() {
    super.initState();
    widget.api.alCaducarSesion = _salir;
    _comprobarConfiguracion();
  }

  Future<void> _comprobarConfiguracion() async {
    setState(() {
      _requiereConfiguracion = null;
      _errorInicio = null;
    });
    try {
      final requerida = await widget.api.requiereConfiguracionInicial();
      if (mounted) setState(() => _requiereConfiguracion = requerida);
    } catch (e) {
      if (mounted) setState(() => _errorInicio = e);
    }
  }

  void _salir() {
    widget.api.cerrarSesion();
    setState(() => _usuario = null);
  }

  @override
  Widget build(BuildContext context) {
    final u = _usuario;
    return MaterialApp(
      title: 'Electromecánica Luis',
      debugShowCheckedModeBanner: false,
      locale: const Locale('es', 'ES'),
      supportedLocales: const [Locale('es', 'ES')],
      localizationsDelegates: GlobalMaterialLocalizations.delegates,
      theme: ThemeData(
        colorScheme: ColorScheme.fromSeed(seedColor: const Color(0xFF1F4E79)),
      ),
      home: u != null
          ? HomeShell(
              key: ValueKey(u.id),
              api: widget.api,
              usuario: u,
              alSalir: _salir,
            )
          : _pantallaSinSesion(),
    );
  }

  Widget _pantallaSinSesion() {
    if (_errorInicio != null) {
      return Scaffold(
        body: Center(
          child: Column(
            mainAxisSize: MainAxisSize.min,
            children: [
              Text('No se pudo conectar con el taller: $_errorInicio'),
              const SizedBox(height: 16),
              FilledButton(
                onPressed: _comprobarConfiguracion,
                child: const Text('Reintentar'),
              ),
            ],
          ),
        ),
      );
    }
    final requerida = _requiereConfiguracion;
    if (requerida == null) {
      return const Scaffold(body: Center(child: CircularProgressIndicator()));
    }
    if (requerida) {
      return ConfiguracionInicialScreen(
        api: widget.api,
        alCompletar: (u) => setState(() {
          _requiereConfiguracion = false;
          _usuario = u;
        }),
      );
    }
    return LoginScreen(
      api: widget.api,
      alEntrar: (u) => setState(() => _usuario = u),
    );
  }
}
