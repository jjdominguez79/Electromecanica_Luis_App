import 'package:file_picker/file_picker.dart';
import 'package:material_ui/material_ui.dart';

import '../api/api_client.dart';
import '../formato.dart';
import 'comun.dart';

/// Configuración de Verifactu (modalidad de remisión a la AEAT): certificado,
/// número de instalación, entorno, activación y estado de los envíos.
class VerifactuPanel extends StatefulWidget {
  const VerifactuPanel({super.key, required this.api});

  final ApiClient api;

  @override
  State<VerifactuPanel> createState() => _VerifactuPanelState();
}

class _VerifactuPanelState extends State<VerifactuPanel> {
  Map<String, dynamic>? _conf;
  Map<String, dynamic>? _estado;
  Map<String, dynamic>? _declaracion;
  final _instalacion = TextEditingController();

  @override
  void initState() {
    super.initState();
    _cargar();
  }

  @override
  void dispose() {
    _instalacion.dispose();
    super.dispose();
  }

  Future<void> _cargar() async {
    final r = await ejecutar(
      context,
      () async => (
        await widget.api.configuracion(),
        await widget.api.estadoVerifactu(),
        await widget.api.declaracionResponsable(),
      ),
    );
    if (r == null || !mounted) return;
    setState(() {
      _conf = r.$1;
      _estado = r.$2;
      _declaracion = r.$3;
      _instalacion.text = '${r.$1['sif_numero_instalacion'] ?? '1'}';
    });
  }

  String _productor() {
    final apartados = (_declaracion?['apartados'] as List?) ?? const [];
    for (final a in apartados) {
      if (a['titulo'] == 'Productor') return '${a['valor']}';
    }
    return '—';
  }

  void _verDeclaracion() {
    final d = _declaracion!;
    showDialog<void>(
      context: context,
      builder: (context) => AlertDialog(
        title: Text('${d['titulo']}'),
        content: SizedBox(
          width: 640,
          child: SingleChildScrollView(
            child: Column(
              crossAxisAlignment: CrossAxisAlignment.start,
              children: [
                for (final a in d['apartados'] as List)
                  Padding(
                    padding: const EdgeInsets.only(bottom: 10),
                    child: Text.rich(
                      TextSpan(
                        children: [
                          TextSpan(
                            text: '${a['titulo']}. ',
                            style: const TextStyle(fontWeight: FontWeight.bold),
                          ),
                          TextSpan(text: '${a['valor']}'),
                        ],
                      ),
                    ),
                  ),
              ],
            ),
          ),
        ),
        actions: [
          TextButton(
            onPressed: () => Navigator.pop(context),
            child: const Text('Cerrar'),
          ),
        ],
      ),
    );
  }

  Future<void> _patch(Map<String, dynamic> cambios, String ok) async {
    final r = await ejecutar(
      context,
      () => widget.api.actualizarConfiguracion(cambios),
    );
    if (r == null || !mounted) return;
    ScaffoldMessenger.of(context).showSnackBar(SnackBar(content: Text(ok)));
    await _cargar();
  }

  Future<void> _subirCertificado() async {
    final f = await FilePicker.pickFile(
      dialogTitle: 'Certificado electrónico (.p12 / .pfx)',
      type: FileType.custom,
      allowedExtensions: const ['p12', 'pfx'],
    );
    if (f == null || !mounted) return;
    final clave = TextEditingController();
    final ok = await showDialog<bool>(
      context: context,
      builder: (context) => AlertDialog(
        title: const Text('Contraseña del certificado'),
        content: TextField(
          controller: clave,
          obscureText: true,
          autofocus: true,
          decoration: const InputDecoration(labelText: 'Contraseña'),
        ),
        actions: [
          TextButton(
            onPressed: () => Navigator.pop(context, false),
            child: const Text('Cancelar'),
          ),
          FilledButton(
            onPressed: () => Navigator.pop(context, true),
            child: const Text('Subir'),
          ),
        ],
      ),
    );
    if (ok != true || !mounted) return;
    final bytes = await f.readAsBytes();
    if (!mounted) return;
    final r = await ejecutar(
      context,
      () => widget.api.subirCertificado(f.name, bytes, clave.text),
    );
    if (r != null) await _cargar();
  }

  Future<void> _activar(bool activar) async {
    final pregunta = activar
        ? 'Al activar Verifactu, cada factura que se emita se registrará y se '
              'enviará a la AEAT. Una vez enviada alguna, hay que mantenerlo al '
              'menos hasta el 31 de diciembre de ese año. ¿Activar?'
        : '¿Desactivar Verifactu? Si ya se ha enviado algo este año, la baja '
              'surtirá efecto el 31 de diciembre.';
    if (!await confirmar(context, pregunta)) return;
    await _patch({
      'verifactu_activo': activar,
    }, activar ? 'Verifactu activado' : 'Baja de Verifactu solicitada');
  }

  @override
  Widget build(BuildContext context) {
    final c = _conf;
    final e = _estado;
    if (c == null || e == null) {
      return const Padding(
        padding: EdgeInsets.all(16),
        child: LinearProgressIndicator(),
      );
    }
    final tema = Theme.of(context).textTheme;
    final pendientesReq = (e['requisitos_pendientes'] as List).cast<String>();
    final ultimo = e['ultimo_envio'] as Map<String, dynamic>?;
    final oblig = e['obligacion'] as Map<String, dynamic>;
    return Card(
      child: Padding(
        padding: const EdgeInsets.all(16),
        child: Column(
          crossAxisAlignment: CrossAxisAlignment.start,
          children: [
            Row(
              children: [
                Expanded(child: Text('Verifactu', style: tema.titleMedium)),
                EtiquetaEstado(
                  e['vigente'] == true
                      ? 'Activo (${e['entorno']})'
                      : 'Desactivado',
                  color: e['vigente'] == true ? Colors.green : Colors.grey,
                ),
              ],
            ),
            const SizedBox(height: 4),
            Text(
              'Modalidad VERI*FACTU: cada factura genera un registro encadenado '
              'que se envía a la AEAT y la factura lleva el código QR. '
              'Obligatorio desde el ${oblig['sociedades']} según el '
              '${oblig['norma']}.',
              style: tema.bodySmall,
            ),
            if (e['fin'] != null)
              Padding(
                padding: const EdgeInsets.only(top: 8),
                child: Text(
                  'Baja solicitada: dejará de aplicarse después del ${e['fin']}.',
                  style: const TextStyle(color: Colors.orange),
                ),
              ),
            const Divider(height: 24),
            Text('Certificado electrónico', style: tema.titleSmall),
            if (c['verifactu_tiene_certificado'] == true) ...[
              Dato('Titular', '${e['certificado_titular']}'),
              Dato('NIF', '${e['certificado_nif']}'),
              Dato('Caduca', '${e['certificado_caduca']}'),
              if (e['actua_como_representante'] == true)
                const Text(
                  'El certificado no es del titular: se enviará como representante. '
                  'Debe constar el apoderamiento en la AEAT (o ser colaborador social).',
                  style: TextStyle(fontSize: 12, color: Colors.orange),
                ),
            ] else
              const Text('Sin certificado.'),
            const SizedBox(height: 8),
            Wrap(
              spacing: 8,
              children: [
                OutlinedButton.icon(
                  onPressed: _subirCertificado,
                  icon: const Icon(Icons.upload_file),
                  label: Text(
                    c['verifactu_tiene_certificado'] == true
                        ? 'Cambiar certificado'
                        : 'Subir certificado',
                  ),
                ),
              ],
            ),
            const Divider(height: 24),
            Text('Sistema informático', style: tema.titleSmall),
            Wrap(
              spacing: 12,
              crossAxisAlignment: WrapCrossAlignment.center,
              children: [
                Text('Productor: ${_productor()}'),
                TextButton.icon(
                  onPressed: _declaracion == null ? null : _verDeclaracion,
                  icon: const Icon(Icons.description_outlined),
                  label: const Text('Declaración responsable'),
                ),
              ],
            ),
            Wrap(
              spacing: 20,
              children: [
                SizedBox(
                  width: 160,
                  child: TextField(
                    controller: _instalacion,
                    decoration: const InputDecoration(
                      labelText: 'Nº de instalación',
                    ),
                  ),
                ),
                SizedBox(
                  width: 200,
                  child: DropdownButtonFormField<String>(
                    key: ValueKey(c['verifactu_entorno']),
                    initialValue: c['verifactu_entorno'] as String,
                    decoration: const InputDecoration(
                      labelText: 'Entorno AEAT',
                    ),
                    items: const [
                      DropdownMenuItem(
                        value: 'pruebas',
                        child: Text('Pruebas'),
                      ),
                      DropdownMenuItem(
                        value: 'produccion',
                        child: Text('Producción'),
                      ),
                    ],
                    onChanged: (v) => _patch({
                      'verifactu_entorno': v,
                    }, 'Entorno cambiado a $v'),
                  ),
                ),
              ],
            ),
            const SizedBox(height: 8),
            OutlinedButton.icon(
              onPressed: () => _patch({
                'sif_numero_instalacion': _instalacion.text.trim(),
              }, 'Datos del sistema guardados'),
              icon: const Icon(Icons.save),
              label: const Text('Guardar datos del sistema'),
            ),
            const Divider(height: 24),
            if (pendientesReq.isNotEmpty && c['verifactu_activo'] != true)
              for (final p in pendientesReq)
                Text('• $p', style: const TextStyle(color: Colors.orange)),
            Wrap(
              spacing: 8,
              runSpacing: 8,
              crossAxisAlignment: WrapCrossAlignment.center,
              children: [
                if (c['verifactu_activo'] == true && e['fin'] == null)
                  OutlinedButton(
                    onPressed: () => _activar(false),
                    child: const Text('Desactivar Verifactu'),
                  )
                else
                  FilledButton(
                    onPressed: pendientesReq.isEmpty
                        ? () => _activar(true)
                        : null,
                    child: const Text('Activar Verifactu'),
                  ),
                Text(
                  'Pendientes: ${e['pendientes']} · Rechazados: ${e['incorrectos']} · '
                  'Con errores: ${e['aceptados_con_errores']}',
                ),
                if ((e['pendientes'] as int) > 0)
                  TextButton.icon(
                    onPressed: () async {
                      final r = await ejecutar(
                        context,
                        () => widget.api.enviarVerifactu(),
                      );
                      if (r != null && mounted) setState(() => _estado = r);
                    },
                    icon: const Icon(Icons.send),
                    label: Text(
                      (e['segundos_para_envio'] as int) > 0
                          ? 'Enviar (espera ${e['segundos_para_envio']} s)'
                          : 'Enviar ahora',
                    ),
                  ),
              ],
            ),
            if (ultimo != null)
              Padding(
                padding: const EdgeInsets.only(top: 8),
                child: Text(
                  'Último envío: ${fechaHoraTexto(DateTime.parse(ultimo['fecha'] as String).toLocal())} · '
                  '${ultimo['estado']}'
                  '${ultimo['csv'] != null ? ' · CSV ${ultimo['csv']}' : ''}'
                  '${ultimo['error'] != null ? ' · ${ultimo['error']}' : ''}',
                  style: tema.bodySmall,
                ),
              ),
          ],
        ),
      ),
    );
  }
}
