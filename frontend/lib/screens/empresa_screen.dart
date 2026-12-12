import 'package:material_ui/material_ui.dart';

import '../api/api_client.dart';
import 'comun.dart';

const _comunidades = [
  'Andalucía',
  'Aragón',
  'Asturias',
  'Illes Balears',
  'Canarias',
  'Cantabria',
  'Castilla y León',
  'Castilla-La Mancha',
  'Cataluña',
  'Comunitat Valenciana',
  'Extremadura',
  'Galicia',
  'Comunidad de Madrid',
  'Región de Murcia',
  'Navarra',
  'País Vasco',
  'La Rioja',
  'Ceuta',
  'Melilla',
];

const _formas = {
  'autonomo': 'Autónomo (persona física)',
  'sociedad': 'Sociedad (SL, SA...)',
};
const _renta = {
  'irpf_directa': 'IRPF · estimación directa',
  'irpf_objetiva': 'IRPF · estimación objetiva (módulos)',
  'impuesto_sociedades': 'Impuesto sobre Sociedades',
};
const _iva = {
  'general': 'Régimen general',
  'simplificado': 'Régimen simplificado',
};
const _contables = {
  'a3': 'a3 (Wolters Kluwer)',
  'contasol': 'Contasol',
  'otro': 'Otro',
  'ninguno': 'Ninguno',
};

/// Datos del titular del taller y de sus documentos (solo gerente). Nada viene
/// predeterminado: cada instalación configura su empresa.
class EmpresaScreen extends StatefulWidget {
  const EmpresaScreen({super.key, required this.api});

  final ApiClient api;

  @override
  State<EmpresaScreen> createState() => _EmpresaScreenState();
}

class _EmpresaScreenState extends State<EmpresaScreen> {
  static const _textos = {
    'razon_social': 'Razón social o nombre y apellidos *',
    'nombre_comercial': 'Nombre comercial',
    'nif': 'NIF *',
    'direccion': 'Dirección',
    'codigo_postal': 'Código postal',
    'poblacion': 'Población',
    'provincia': 'Provincia',
    'telefono': 'Teléfono',
    'email': 'Correo electrónico',
    'registro_industrial': 'Nº de registro industrial del taller',
    'especialidades': 'Especialidades (mecánica, electricidad...)',
    'precio_hora': 'Precio hora de mano de obra (€)',
    'tipo_iva': 'Tipo de IVA por defecto (%)',
    'validez_presupuesto_dias':
        'Validez de presupuestos (días hábiles, mín. 12)',
    'garantia_meses': 'Garantía (meses, mín. 3)',
    'garantia_km': 'Garantía (km, mín. 2.000)',
    'pie_documentos': 'Pie de los documentos',
    'texto_rgpd': 'Cláusula de protección de datos',
  };
  static const _enteros = {
    'validez_presupuesto_dias',
    'garantia_meses',
    'garantia_km',
  };
  static const _largos = {'pie_documentos', 'texto_rgpd'};
  static const _decimales = {'precio_hora', 'tipo_iva'};
  static const _obligatorios = {'razon_social', 'nif'};

  final _c = {for (final k in _textos.keys) k: TextEditingController()};
  Map<String, dynamic>? _datos;
  String? _error;
  bool _guardando = false;

  @override
  void initState() {
    super.initState();
    _cargar();
  }

  @override
  void dispose() {
    for (final c in _c.values) {
      c.dispose();
    }
    super.dispose();
  }

  Future<void> _cargar() async {
    try {
      final d = await widget.api.configuracion();
      for (final e in _c.entries) {
        e.value.text = d[e.key] == null ? '' : '${d[e.key]}';
      }
      setState(() => _datos = d);
    } catch (e) {
      setState(() => _error = '$e');
    }
  }

  void _set(String campo, Object? valor) => setState(() {
    _datos![campo] = valor;
    if (campo == 'forma_juridica') {
      _datos!['tributacion_renta'] = valor == 'sociedad'
          ? 'impuesto_sociedades'
          : 'irpf_directa';
      if (valor == 'sociedad') _datos!['regimen_iva'] = 'general';
    }
  });

  Future<void> _guardar() async {
    final d = _datos!;
    String texto(String k) => _c[k]!.text.trim();
    final cambios =
        <String, dynamic>{
          for (final k in _c.keys)
            if (_enteros.contains(k))
              k: int.tryParse(texto(k))
            else if (_decimales.contains(k))
              k: texto(k).isEmpty ? null : texto(k).replaceAll(',', '.')
            else
              k: texto(k).isEmpty && !_obligatorios.contains(k)
                  ? null
                  : texto(k),
          for (final k in const [
            'forma_juridica',
            'tributacion_renta',
            'regimen_iva',
            'comunidad_autonoma',
            'programa_contable',
            'verifactu_activo',
          ])
            k: d[k],
        }..removeWhere(
          (k, v) =>
              v == null && (_enteros.contains(k) || _decimales.contains(k)),
        );
    setState(() => _guardando = true);
    final r = await ejecutar(
      context,
      () => widget.api.actualizarConfiguracion(cambios),
    );
    if (!mounted) return;
    setState(() => _guardando = false);
    if (r != null) {
      setState(() => _datos = r);
      _c['nif']!.text = '${r['nif']}';
      ScaffoldMessenger.of(context).showSnackBar(
        const SnackBar(content: Text('Datos de la empresa guardados')),
      );
    }
  }

  Widget _desplegable(
    String campo,
    String etiqueta,
    Map<String, String> opciones,
  ) => SizedBox(
    width: 360,
    child: DropdownButtonFormField<String>(
      key: ValueKey('$campo-${_datos![campo]}'),
      initialValue: _datos![campo] as String?,
      isExpanded: true,
      decoration: InputDecoration(labelText: etiqueta),
      items: [
        for (final e in opciones.entries)
          DropdownMenuItem(value: e.key, child: Text(e.value)),
      ],
      onChanged: (v) => _set(campo, v),
    ),
  );

  Widget _texto(String campo) => SizedBox(
    width: _largos.contains(campo) ? 740 : 360,
    child: TextField(
      controller: _c[campo],
      maxLines: _largos.contains(campo) ? 3 : 1,
      keyboardType:
          _enteros.contains(campo) ||
              campo == 'precio_hora' ||
              campo == 'tipo_iva'
          ? TextInputType.number
          : null,
      decoration: InputDecoration(labelText: _textos[campo]),
    ),
  );

  Widget _bloque(String titulo, List<Widget> hijos) => Card(
    child: Padding(
      padding: const EdgeInsets.all(16),
      child: Column(
        crossAxisAlignment: CrossAxisAlignment.start,
        children: [
          Text(titulo, style: Theme.of(context).textTheme.titleMedium),
          const SizedBox(height: 8),
          Wrap(spacing: 20, runSpacing: 8, children: hijos),
        ],
      ),
    ),
  );

  @override
  Widget build(BuildContext context) {
    if (_error != null) return Center(child: Text(_error!));
    final d = _datos;
    if (d == null) return const Center(child: CircularProgressIndicator());
    return ListView(
      padding: const EdgeInsets.all(16),
      children: [
        Row(
          children: [
            Expanded(
              child: Text(
                'Datos de la empresa',
                style: Theme.of(context).textTheme.headlineSmall,
              ),
            ),
            FilledButton.icon(
              onPressed: _guardando ? null : _guardar,
              icon: const Icon(Icons.save),
              label: const Text('Guardar'),
            ),
          ],
        ),
        const Text(
          'Aparecen en resguardos, presupuestos, órdenes y facturas. Si cambia el '
          'titular (por ejemplo, de autónomo a sociedad), actualízalos aquí: los '
          'documentos ya emitidos conservan los datos de entonces.',
        ),
        const SizedBox(height: 12),
        _bloque('Titular', [
          _desplegable('forma_juridica', 'Forma jurídica', _formas),
          _texto('razon_social'),
          _texto('nif'),
          _texto('nombre_comercial'),
        ]),
        _bloque('Fiscalidad', [
          _desplegable(
            'tributacion_renta',
            'Impuesto sobre la renta',
            d['forma_juridica'] == 'sociedad'
                ? {'impuesto_sociedades': _renta['impuesto_sociedades']!}
                : {
                    for (final e in _renta.entries)
                      if (e.key != 'impuesto_sociedades') e.key: e.value,
                  },
          ),
          _desplegable('regimen_iva', 'Régimen de IVA', _iva),
          _texto('tipo_iva'),
          _desplegable('programa_contable', 'Programa contable', _contables),
          SizedBox(
            width: 740,
            child: SwitchListTile(
              contentPadding: EdgeInsets.zero,
              title: const Text(
                'Verifactu: enviar los registros de facturación a la AEAT',
              ),
              subtitle: const Text(
                'Desactivado hasta configurar el certificado del titular o de su representante.',
              ),
              value: d['verifactu_activo'] == true,
              onChanged: (v) => _set('verifactu_activo', v),
            ),
          ),
        ]),
        _bloque('Domicilio y contacto', [
          _texto('direccion'),
          _texto('codigo_postal'),
          _texto('poblacion'),
          _texto('provincia'),
          _desplegable('comunidad_autonoma', 'Comunidad autónoma', {
            for (final c in _comunidades) c: c,
          }),
          _texto('telefono'),
          _texto('email'),
        ]),
        _bloque('Taller y documentos', [
          _texto('registro_industrial'),
          _texto('especialidades'),
          _texto('precio_hora'),
          _texto('validez_presupuesto_dias'),
          _texto('garantia_meses'),
          _texto('garantia_km'),
          _texto('pie_documentos'),
          _texto('texto_rgpd'),
        ]),
      ],
    );
  }
}
