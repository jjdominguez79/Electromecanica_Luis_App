# taller_app (Flutter)

Cliente de escritorio/web/Android de la nueva aplicación del taller. Consume la API de `../backend`.

## Ejecutar

```bash
flutter pub get
# Escritorio Windows
flutter run -d windows
# Navegador
flutter run -d chrome
# Otra URL de API (por defecto http://localhost:8000)
flutter run -d windows --dart-define=API_BASE_URL=http://192.168.1.10:8000
```

## Estructura

```
lib/
├── main.dart              → arranque y tema
├── config.dart            → URL de la API (--dart-define=API_BASE_URL)
├── formato.dart           → formato de euros y fechas (es_ES)
├── api/api_client.dart    → llamadas HTTP a /api/v1
├── models/                → Cliente, Vehiculo, Factura, Pagina
└── screens/               → menú lateral, clientes, vehículos, facturas
```

Los importes llegan de la API como texto (`"121.00"`) para no perder precisión;
en Flutter solo se usan para mostrar. Los cálculos fiscales se hacen en el backend.

## Calidad

```bash
flutter analyze
flutter test
```
