import 'package:intl/intl.dart';

final _euros = NumberFormat.currency(locale: 'es_ES', symbol: '€');
final _fecha = DateFormat('dd/MM/yyyy');

String euros(double v) => _euros.format(v);
String fecha(DateTime d) => _fecha.format(d);
