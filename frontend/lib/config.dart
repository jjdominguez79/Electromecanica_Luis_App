/// URL base de la API. Se puede cambiar al compilar:
///   flutter build windows --dart-define=API_BASE_URL=http://127.0.0.1:8765
const String apiBaseUrl = String.fromEnvironment(
  'API_BASE_URL',
  defaultValue: 'http://127.0.0.1:8000',
);
