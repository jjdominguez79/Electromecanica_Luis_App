import 'dart:async';

import 'package:material_ui/material_ui.dart';

import '../models/pagina.dart';

/// Pantalla genérica: campo de búsqueda + lista de resultados de la API.
class BuscadorLista<T> extends StatefulWidget {
  const BuscadorLista({
    super.key,
    required this.etiquetaBusqueda,
    required this.cargar,
    required this.itemBuilder,
    this.acciones = const [],
  });

  final String etiquetaBusqueda;
  final Future<Pagina<T>> Function(String texto) cargar;
  final Widget Function(BuildContext context, T item) itemBuilder;
  final List<Widget> acciones;

  @override
  State<BuscadorLista<T>> createState() => BuscadorListaState<T>();
}

class BuscadorListaState<T> extends State<BuscadorLista<T>> {
  final _controller = TextEditingController();
  Timer? _debounce;
  Pagina<T>? _pagina;
  Object? _error;
  bool _cargando = false;

  @override
  void initState() {
    super.initState();
    recargar();
  }

  @override
  void dispose() {
    _debounce?.cancel();
    _controller.dispose();
    super.dispose();
  }

  Future<void> recargar() async {
    setState(() {
      _cargando = true;
      _error = null;
    });
    try {
      final pagina = await widget.cargar(_controller.text.trim());
      if (mounted) setState(() => _pagina = pagina);
    } catch (e) {
      if (mounted) setState(() => _error = e);
    } finally {
      if (mounted) setState(() => _cargando = false);
    }
  }

  void _onChanged(String _) {
    _debounce?.cancel();
    _debounce = Timer(const Duration(milliseconds: 350), recargar);
  }

  @override
  Widget build(BuildContext context) {
    final pagina = _pagina;
    return Padding(
      padding: const EdgeInsets.all(16),
      child: Column(
        crossAxisAlignment: CrossAxisAlignment.stretch,
        children: [
          Row(
            children: [
              Expanded(
                child: TextField(
                  controller: _controller,
                  onChanged: _onChanged,
                  decoration: InputDecoration(
                    labelText: widget.etiquetaBusqueda,
                    prefixIcon: const Icon(Icons.search),
                    border: const OutlineInputBorder(),
                  ),
                ),
              ),
              ...widget.acciones.map(
                (a) =>
                    Padding(padding: const EdgeInsets.only(left: 12), child: a),
              ),
            ],
          ),
          const SizedBox(height: 8),
          if (_cargando) const LinearProgressIndicator(),
          if (_error != null)
            Padding(
              padding: const EdgeInsets.all(16),
              child: Text(
                'No se pudo conectar con la API: $_error',
                style: TextStyle(color: Theme.of(context).colorScheme.error),
              ),
            ),
          if (pagina != null) ...[
            Text(
              '${pagina.total} resultado(s)',
              style: Theme.of(context).textTheme.bodySmall,
            ),
            const SizedBox(height: 4),
            Expanded(
              child: ListView.separated(
                itemCount: pagina.items.length,
                separatorBuilder: (_, _) => const Divider(height: 1),
                itemBuilder: (context, i) =>
                    widget.itemBuilder(context, pagina.items[i]),
              ),
            ),
          ],
        ],
      ),
    );
  }
}
