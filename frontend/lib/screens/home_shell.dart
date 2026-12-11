import 'package:material_ui/material_ui.dart';

import '../api/api_client.dart';
import 'clientes_screen.dart';
import 'facturas_screen.dart';
import 'vehiculos_screen.dart';

/// Estructura principal: menú lateral con las secciones de la aplicación.
class HomeShell extends StatefulWidget {
  const HomeShell({super.key, required this.api});

  final ApiClient api;

  @override
  State<HomeShell> createState() => _HomeShellState();
}

class _HomeShellState extends State<HomeShell> {
  int _seccion = 0;

  @override
  Widget build(BuildContext context) {
    final pantallas = [
      ClientesScreen(api: widget.api),
      VehiculosScreen(api: widget.api),
      FacturasScreen(api: widget.api),
    ];
    return Scaffold(
      appBar: AppBar(title: const Text('Electromecánica Luis')),
      body: Row(
        children: [
          NavigationRail(
            selectedIndex: _seccion,
            onDestinationSelected: (i) => setState(() => _seccion = i),
            labelType: NavigationRailLabelType.all,
            destinations: const [
              NavigationRailDestination(
                icon: Icon(Icons.people),
                label: Text('Clientes'),
              ),
              NavigationRailDestination(
                icon: Icon(Icons.directions_car),
                label: Text('Vehículos'),
              ),
              NavigationRailDestination(
                icon: Icon(Icons.receipt_long),
                label: Text('Facturas'),
              ),
            ],
          ),
          const VerticalDivider(width: 1),
          Expanded(child: pantallas[_seccion]),
        ],
      ),
    );
  }
}
