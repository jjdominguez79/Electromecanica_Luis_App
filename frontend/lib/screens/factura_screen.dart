import 'package:material_ui/material_ui.dart';

import '../api/api_client.dart';
import '../formato.dart';
import '../models/factura.dart';
import 'comun.dart';

Color colorCobro(String estado) => switch (estado) {
  'pendiente' => Colors.orange,
  'parcial' => Colors.amber.shade800,
  'cobrada' => Colors.green,
  _ => Colors.grey,
};

Color colorVerifactu(String? estado) => switch (estado) {
  'correcto' => Colors.green,
  'pendiente' => Colors.blueGrey,
  'aceptado_con_errores' => Colors.orange,
  'incorrecto' => Colors.red,
  _ => Colors.grey,
};

/// Ficha de una factura: líneas, cobros, rectificativas y estado en Verifactu.
class FacturaScreen extends StatefulWidget {
  const FacturaScreen({super.key, required this.api, required this.id});

  final ApiClient api;
  final int id;

  @override
  State<FacturaScreen> createState() => _FacturaScreenState();
}

class _FacturaScreenState extends State<FacturaScreen> {
  Factura? _f;

  @override
  void initState() {
    super.initState();
    _cargar();
  }

  Future<void> _cargar() async {
    final f = await ejecutar(context, () => widget.api.factura(widget.id));
    if (f != null && mounted) setState(() => _f = f);
  }

  Future<void> _hacer(Future<Object?> Function() accion) async {
    final r = await ejecutar(context, accion);
    if (!mounted) return;
    if (r is Factura && r.resumen.id == widget.id) {
      setState(() => _f = r);
    } else {
      await _cargar();
    }
  }

  Future<void> _cobrar(Factura f) async {
    final importe = TextEditingController(
      text: f.resumen.pendiente.toStringAsFixed(2),
    );
    final referencia = TextEditingController();
    var medio = f.formaPago != null && f.formaPago != 'compensacion'
        ? f.formaPago!
        : 'efectivo';
    final devolucion = f.resumen.pendiente < 0;
    final ok = await showDialog<bool>(
      context: context,
      builder: (context) => StatefulBuilder(
        builder: (context, setState) => AlertDialog(
          title: Text(devolucion ? 'Registrar devolución' : 'Registrar cobro'),
          content: Column(
            mainAxisSize: MainAxisSize.min,
            children: [
              TextField(
                controller: importe,
                keyboardType: const TextInputType.numberWithOptions(
                  decimal: true,
                  signed: true,
                ),
                decoration: const InputDecoration(labelText: 'Importe (€)'),
              ),
              DropdownButtonFormField<String>(
                initialValue: medio,
                decoration: const InputDecoration(labelText: 'Medio de pago'),
                items: [
                  for (final e in mediosPago.entries)
                    if (e.key != 'compensacion')
                      DropdownMenuItem(value: e.key, child: Text(e.value)),
                ],
                onChanged: (v) => setState(() => medio = v!),
              ),
              TextField(
                controller: referencia,
                decoration: const InputDecoration(
                  labelText: 'Referencia (nº de operación, TPV...)',
                ),
              ),
              if (medio == 'efectivo')
                const Padding(
                  padding: EdgeInsets.only(top: 8),
                  child: Text(
                    'Se anota en la caja abierta. En facturas de 1.000 € o más, '
                    'la parte en efectivo debe ser inferior a 1.000 € (Ley 7/2012).',
                    style: TextStyle(fontSize: 12),
                  ),
                ),
            ],
          ),
          actions: [
            TextButton(
              onPressed: () => Navigator.pop(context, false),
              child: const Text('Cancelar'),
            ),
            FilledButton(
              onPressed: () => Navigator.pop(context, true),
              child: const Text('Registrar'),
            ),
          ],
        ),
      ),
    );
    if (ok == true) {
      await _hacer(
        () => widget.api.cobrar(
          f.resumen.id,
          importe: importe.text.trim().replaceAll(',', '.'),
          medio: medio,
          referencia: referencia.text.trim().isEmpty
              ? null
              : referencia.text.trim(),
        ),
      );
    }
  }

  Future<void> _rectificar(Factura f) async {
    final motivo = TextEditingController();
    final base = TextEditingController();
    final tipoIva = TextEditingController(
      text: f.lineas.isEmpty ? '21' : f.lineas.first.tipoIva.toStringAsFixed(0),
    );
    var causa = 'R1';
    var total = true;
    final simplificada = f.resumen.tipo == 'simplificada';
    final ok = await showDialog<bool>(
      context: context,
      builder: (context) => StatefulBuilder(
        builder: (context, setState) => AlertDialog(
          title: Text('Rectificar la factura ${f.resumen.codigo}'),
          content: SizedBox(
            width: 520,
            child: Column(
              mainAxisSize: MainAxisSize.min,
              crossAxisAlignment: CrossAxisAlignment.start,
              children: [
                TextField(
                  controller: motivo,
                  decoration: const InputDecoration(
                    labelText: 'Motivo de la rectificación *',
                  ),
                ),
                if (simplificada)
                  const Padding(
                    padding: EdgeInsets.only(top: 8),
                    child: Text('Rectificativa de simplificada (R5).'),
                  )
                else
                  DropdownButtonFormField<String>(
                    initialValue: causa,
                    isExpanded: true,
                    decoration: const InputDecoration(labelText: 'Causa'),
                    items: [
                      for (final e in causasRectificacion.entries)
                        DropdownMenuItem(
                          value: e.key,
                          child: Text(e.value, overflow: TextOverflow.ellipsis),
                        ),
                    ],
                    onChanged: (v) => setState(() => causa = v!),
                  ),
                RadioGroup<bool>(
                  groupValue: total,
                  onChanged: (v) => setState(() => total = v!),
                  child: const Column(
                    children: [
                      RadioListTile(
                        value: true,
                        title: Text('Anular la factura por el total'),
                      ),
                      RadioListTile(
                        value: false,
                        title: Text('Rectificar un importe (diferencia)'),
                      ),
                    ],
                  ),
                ),
                if (!total)
                  Row(
                    children: [
                      Expanded(
                        child: TextField(
                          controller: base,
                          keyboardType: const TextInputType.numberWithOptions(
                            decimal: true,
                            signed: true,
                          ),
                          decoration: const InputDecoration(
                            labelText:
                                'Base a rectificar (negativa para minorar)',
                          ),
                        ),
                      ),
                      const SizedBox(width: 12),
                      SizedBox(
                        width: 90,
                        child: TextField(
                          controller: tipoIva,
                          keyboardType: TextInputType.number,
                          decoration: const InputDecoration(labelText: 'IVA %'),
                        ),
                      ),
                    ],
                  ),
                const SizedBox(height: 8),
                const Text(
                  'Se emite una factura rectificativa por diferencias en la serie R. '
                  'La factura original no se modifica.',
                  style: TextStyle(fontSize: 12),
                ),
              ],
            ),
          ),
          actions: [
            TextButton(
              onPressed: () => Navigator.pop(context, false),
              child: const Text('Cancelar'),
            ),
            FilledButton(
              onPressed: () => Navigator.pop(context, true),
              child: const Text('Emitir rectificativa'),
            ),
          ],
        ),
      ),
    );
    if (ok != true || !mounted) return;
    final r = await ejecutar(
      context,
      () => widget.api.rectificar(
        f.resumen.id,
        motivo: motivo.text.trim(),
        causa: causa,
        lineas: total
            ? null
            : [
                {
                  'descripcion': motivo.text.trim().isEmpty
                      ? 'Rectificación'
                      : motivo.text.trim(),
                  'cantidad': '1',
                  'precio_unitario': base.text.trim().replaceAll(',', '.'),
                  'tipo_iva': tipoIva.text.trim().replaceAll(',', '.'),
                },
              ],
      ),
    );
    if (r == null || !mounted) return;
    await Navigator.pushReplacement(
      context,
      MaterialPageRoute<void>(
        builder: (_) => FacturaScreen(api: widget.api, id: r.resumen.id),
      ),
    );
  }

  @override
  Widget build(BuildContext context) {
    final f = _f;
    final r = f?.resumen;
    final tema = Theme.of(context).textTheme;
    return Scaffold(
      appBar: AppBar(
        title: Text(
          r == null ? 'Factura' : '${tiposFactura[r.tipo]} ${r.codigo}',
        ),
        actions: [
          if (r != null)
            IconButton(
              tooltip: 'Imprimir / PDF',
              icon: const Icon(Icons.print),
              onPressed: () => mostrarPdf(
                context,
                'factura-${r.codigo}',
                () => widget.api.pdf('/facturas/${r.id}/pdf'),
              ),
            ),
        ],
      ),
      body: f == null || r == null
          ? const Center(child: CircularProgressIndicator())
          : ListView(
              padding: const EdgeInsets.all(16),
              children: [
                Wrap(
                  spacing: 8,
                  runSpacing: 4,
                  children: [
                    if (r.estado != 'emitida')
                      EtiquetaEstado(r.estado, color: colorEstado(r.estado)),
                    EtiquetaEstado(
                      estadosCobro[r.estadoCobro] ?? r.estadoCobro,
                      color: colorCobro(r.estadoCobro),
                    ),
                    if (r.estadoVerifactu != null)
                      EtiquetaEstado(
                        estadosVerifactu[r.estadoVerifactu] ??
                            r.estadoVerifactu!,
                        color: colorVerifactu(r.estadoVerifactu),
                      ),
                  ],
                ),
                const SizedBox(height: 12),
                Dato('Fecha', fecha(r.fecha)),
                Dato('Cliente', r.nombreCliente),
                Dato('NIF', r.nifCliente),
                Dato('Domicilio', f.direccionCliente),
                Dato('Matrícula', r.matricula),
                if (f.formaPago != null)
                  Dato('Forma de pago', mediosPago[f.formaPago]),
                if (f.motivoRectificacion != null)
                  Dato('Motivo', f.motivoRectificacion),
                const SizedBox(height: 12),
                Wrap(
                  spacing: 8,
                  runSpacing: 8,
                  children: [
                    if (!r.historica && r.pendiente != 0)
                      FilledButton.icon(
                        onPressed: () => _cobrar(f),
                        icon: const Icon(Icons.payments),
                        label: Text(
                          r.pendiente < 0 ? 'Registrar devolución' : 'Cobrar',
                        ),
                      ),
                    if (r.rectificable)
                      OutlinedButton.icon(
                        onPressed: () => _rectificar(f),
                        icon: const Icon(Icons.edit_note),
                        label: const Text('Rectificar'),
                      ),
                  ],
                ),
                const Divider(height: 32),
                DataTable(
                  columns: const [
                    DataColumn(label: Text('Concepto')),
                    DataColumn(label: Text('Cant.'), numeric: true),
                    DataColumn(label: Text('Precio'), numeric: true),
                    DataColumn(label: Text('IVA'), numeric: true),
                    DataColumn(label: Text('Importe'), numeric: true),
                  ],
                  rows: [
                    for (final l in f.lineas)
                      DataRow(
                        cells: [
                          DataCell(Text(l.descripcion)),
                          DataCell(Text(l.cantidad.toString())),
                          DataCell(Text(euros(l.precioUnitario))),
                          DataCell(Text('${l.tipoIva.toStringAsFixed(0)} %')),
                          DataCell(Text(euros(l.importe))),
                        ],
                      ),
                  ],
                ),
                Align(
                  alignment: Alignment.centerRight,
                  child: Text(
                    'Base ${euros(r.baseImponible)}   IVA ${euros(r.cuotaIva)}   '
                    'Total ${euros(r.total)}',
                    style: tema.titleMedium,
                  ),
                ),
                if (!r.historica)
                  Align(
                    alignment: Alignment.centerRight,
                    child: Text(
                      'Cobrado ${euros(r.importeCobrado)}   Pendiente ${euros(r.pendiente)}',
                    ),
                  ),
                if (f.cobros.isNotEmpty) ...[
                  const Divider(height: 32),
                  Text('Cobros', style: tema.titleMedium),
                  for (final c in f.cobros)
                    ListTile(
                      dense: true,
                      leading: Icon(
                        c.anulado ? Icons.block : Icons.payments_outlined,
                      ),
                      title: Text(
                        '${euros(c.importe)} · ${mediosPago[c.medio] ?? c.medio}',
                        style: c.anulado
                            ? const TextStyle(
                                decoration: TextDecoration.lineThrough,
                              )
                            : null,
                      ),
                      subtitle: Text(
                        [
                          fecha(c.fecha),
                          c.referencia,
                          if (c.anulado) 'anulado',
                        ].whereType<String>().join(' · '),
                      ),
                      trailing: c.anulado || c.medio == 'compensacion'
                          ? null
                          : IconButton(
                              tooltip: 'Anular cobro',
                              icon: const Icon(Icons.undo),
                              onPressed: () async {
                                if (await confirmar(
                                  context,
                                  '¿Anular este cobro de ${euros(c.importe)}?',
                                )) {
                                  await _hacer(
                                    () => widget.api.anularCobro(c.id),
                                  );
                                }
                              },
                            ),
                    ),
                ],
                if (f.rectificativas.isNotEmpty) ...[
                  const Divider(height: 32),
                  Text('Rectificativas', style: tema.titleMedium),
                  for (final x in f.rectificativas)
                    ListTile(
                      dense: true,
                      leading: const Icon(Icons.edit_note),
                      title: Text(x.codigo),
                      subtitle: Text(fecha(x.fecha)),
                      trailing: Text(euros(x.total)),
                      onTap: () => Navigator.push(
                        context,
                        MaterialPageRoute<void>(
                          builder: (_) =>
                              FacturaScreen(api: widget.api, id: x.id),
                        ),
                      ),
                    ),
                ],
                if (f.registros.isNotEmpty) ...[
                  const Divider(height: 32),
                  Text('Registros Verifactu', style: tema.titleMedium),
                  for (final reg in f.registros)
                    ListTile(
                      dense: true,
                      leading: Icon(
                        Icons.verified,
                        color: colorVerifactu(reg.estado),
                      ),
                      title: Text(
                        '${reg.tipoFactura}${reg.subsanacion ? ' · subsanación' : ''} · '
                        '${estadosVerifactu[reg.estado] ?? reg.estado}',
                      ),
                      subtitle: Text(
                        [
                          'Huella ${reg.huella.substring(0, 16)}…',
                          if (reg.codigoError != null)
                            'Error ${reg.codigoError}: ${reg.descripcionError ?? ''}',
                        ].join('\n'),
                      ),
                      trailing: reg.subsanable
                          ? TextButton(
                              onPressed: () => _hacer(
                                () => widget.api.subsanarRegistro(reg.id),
                              ),
                              child: const Text('Subsanar'),
                            )
                          : null,
                    ),
                ],
              ],
            ),
    );
  }
}
