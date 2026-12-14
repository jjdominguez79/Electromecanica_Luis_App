import 'package:material_ui/material_ui.dart';

import '../api/api_client.dart';
import '../models/taller.dart';
import 'caja_screen.dart';
import 'clientes_screen.dart';
import 'empresa_screen.dart';
import 'ejercicios_screen.dart';
import 'facturas_screen.dart';
import 'importacion_screen.dart';
import 'recepciones_screen.dart';
import 'taller_screen.dart';
import 'usuarios_screen.dart';
import 'vehiculos_screen.dart';

class _Seccion {
  const _Seccion(this.icono, this.titulo, this.pantalla);

  final IconData icono;
  final String titulo;
  final Widget pantalla;
}

/// Estructura principal: menú lateral con las secciones que permite el rol.
class HomeShell extends StatefulWidget {
  const HomeShell({
    super.key,
    required this.api,
    required this.usuario,
    required this.alSalir,
  });

  final ApiClient api;
  final Usuario usuario;
  final VoidCallback alSalir;

  @override
  State<HomeShell> createState() => _HomeShellState();
}

class _HomeShellState extends State<HomeShell> {
  int _seccion = 0;

  List<_Seccion> get _secciones {
    final api = widget.api;
    final u = widget.usuario;
    return [
      if (u.esAdmin)
        _Seccion(Icons.login, 'Recepción', RecepcionesScreen(api: api)),
      _Seccion(
        Icons.build,
        u.esEmpleado ? 'Mis trabajos' : 'Taller',
        TallerScreen(api: api, usuario: u),
      ),
      if (u.esAdmin) ...[
        _Seccion(Icons.people, 'Clientes', ClientesScreen(api: api)),
        _Seccion(Icons.directions_car, 'Vehículos', VehiculosScreen(api: api)),
      ],
      if (u.esAdmin)
        _Seccion(Icons.receipt_long, 'Facturas', FacturasScreen(api: api)),
      if (u.esAdmin)
        _Seccion(Icons.event_note, 'Ejercicios', EjerciciosScreen(api: api)),
      if (u.esAdmin)
        _Seccion(Icons.point_of_sale, 'Caja', CajaScreen(api: api)),
      if (u.esAdmin) _Seccion(Icons.store, 'Empresa', EmpresaScreen(api: api)),
      if (u.esAdmin)
        _Seccion(
          Icons.manage_accounts,
          'Usuarios',
          UsuariosScreen(api: api, usuario: u),
        ),
      if (u.esAdmin)
        _Seccion(
          Icons.drive_folder_upload,
          'Importar datos',
          ImportacionScreen(api: api),
        ),
    ];
  }

  @override
  Widget build(BuildContext context) {
    final secciones = _secciones;
    final actual = _seccion.clamp(0, secciones.length - 1);
    return Scaffold(
      appBar: AppBar(
        title: Text(
          widget.usuario.esEmpleado ? 'Mis trabajos' : 'Electromecánica Luis',
        ),
        actions: [
          Center(child: Text(widget.usuario.nombre)),
          IconButton(
            tooltip: 'Cerrar sesión',
            icon: const Icon(Icons.logout),
            onPressed: widget.alSalir,
          ),
        ],
      ),
      body: Row(
        children: [
          if (secciones.length > 1)
            NavigationRail(
              selectedIndex: actual,
              onDestinationSelected: (i) => setState(() => _seccion = i),
              labelType: NavigationRailLabelType.all,
              destinations: [
                for (final s in secciones)
                  NavigationRailDestination(
                    icon: Icon(s.icono),
                    label: Text(s.titulo),
                  ),
              ],
            ),
          if (secciones.length > 1) const VerticalDivider(width: 1),
          Expanded(child: secciones[actual].pantalla),
        ],
      ),
    );
  }
}
