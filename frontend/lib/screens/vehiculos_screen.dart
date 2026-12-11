import 'package:material_ui/material_ui.dart';

import '../api/api_client.dart';
import '../models/vehiculo.dart';
import 'buscador_lista.dart';

class VehiculosScreen extends StatelessWidget {
  const VehiculosScreen({super.key, required this.api});

  final ApiClient api;

  @override
  Widget build(BuildContext context) {
    return BuscadorLista<Vehiculo>(
      etiquetaBusqueda: 'Buscar por matrícula',
      cargar: (texto) => api.vehiculos(matricula: texto),
      itemBuilder: (context, v) => ListTile(
        leading: const Icon(Icons.directions_car),
        title: Text(v.matricula),
        subtitle: Text(
          v.descripcion.isEmpty ? 'Sin marca ni modelo' : v.descripcion,
        ),
        trailing: v.anio != null ? Text('${v.anio}') : null,
      ),
    );
  }
}
