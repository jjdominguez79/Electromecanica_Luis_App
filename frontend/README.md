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

La aplicación pide usuario y contraseña (el primer gerente se crea en el backend con
`python -m app.cli crear-usuario`). El menú depende del rol: el mecánico solo ve
«Mis trabajos», sin precios, y puede fichar el tiempo de sus tareas.

## Flujo de trabajo

1. **Recepción → Nueva entrada**: cliente, vehículo, km, combustible, trabajo solicitado,
   daños, finalidad (presupuesto o reparación) y renuncias. Imprime el resguardo de depósito.
2. **Nuevo presupuesto** desde la recepción: líneas de mano de obra (a tarifa del taller si no
   se pone precio), recambios y otros. Se registra la comunicación y la aceptación o el rechazo.
3. **Abrir orden de reparación** con el presupuesto aceptado (o con la renuncia del cliente).
4. **Taller**: asignar mecánicos a las tareas, fichar, añadir recambios, registrar averías
   ocultas (ampliación que el cliente debe aceptar), terminar, avisar y entregar.

Los PDF (resguardo, presupuesto, hoja de trabajo) se abren en la vista de impresión
(paquete `printing`).

## Estructura

```
lib/
├── main.dart              → arranque, tema y sesión
├── config.dart            → URL de la API (--dart-define=API_BASE_URL)
├── formato.dart           → formato de euros y fechas (es_ES)
├── api/api_client.dart    → llamadas HTTP a /api/v1 con token
├── models/                → Cliente, Vehiculo, Factura, Pagina y taller (recepción, presupuesto, orden)
└── screens/               → login, menú, recepción, presupuesto, orden, taller, clientes, vehículos, facturas
```

Los importes llegan de la API como texto (`"121.00"`) para no perder precisión;
en Flutter solo se usan para mostrar. Los cálculos fiscales se hacen en el backend.

## Calidad

```bash
flutter analyze
flutter test
```
