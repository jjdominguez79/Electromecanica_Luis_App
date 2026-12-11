import 'package:intl/intl.dart';

final _euros = NumberFormat.currency(locale: 'es_ES', symbol: '€');
final _fecha = DateFormat('dd/MM/yyyy');

String euros(double v) => _euros.format(v);
String fecha(DateTime d) => _fecha.format(d);

final _fechaHora = DateFormat('dd/MM/yyyy HH:mm');

String fechaHoraTexto(DateTime d) => _fechaHora.format(d);
String eurosOpc(double? v) => v == null ? '—' : euros(v);
String fechaOpc(DateTime? d) => d == null ? '—' : fecha(d);
