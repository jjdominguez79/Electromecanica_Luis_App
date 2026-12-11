import 'package:intl/date_symbol_data_local.dart';
import 'package:material_ui/material_ui.dart';

import 'api/api_client.dart';
import 'models/taller.dart';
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

  @override
  void initState() {
    super.initState();
    widget.api.alCaducarSesion = _salir;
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
      home: u == null
          ? LoginScreen(
              api: widget.api,
              alEntrar: (u) => setState(() => _usuario = u),
            )
          : HomeShell(
              key: ValueKey(u.id),
              api: widget.api,
              usuario: u,
              alSalir: _salir,
            ),
    );
  }
}
