# Electromecánica Luis

Este repositorio contiene **dos aplicaciones diferentes**:

- **Nueva aplicación del taller (recomendada para desarrollo y pruebas):** API FastAPI + PostgreSQL en [`backend/`](backend/README.md) y cliente Flutter en [`frontend/`](frontend/README.md).
- **Aplicación de consulta antigua:** programa Windows en Python/Tkinter situado en la raíz, que consulta una base Microsoft Access. Se conserva para no romper la actualización de los equipos donde ya está instalada.

## Instalar la nueva aplicación en un ordenador Windows

El instalador x64 incluye el cliente Flutter, la API y PostgreSQL. El ordenador necesita
Docker Desktop con el motor de contenedores Linux y el runtime de Visual C++ x64.
Ejecuta `Electromecanica-Luis-Setup-1.0.0-x64.exe` y abre **Electromecánica Luis** desde
Inicio. En el primer arranque, la consola pide el usuario, el nombre y la contraseña del
administrador. Después abre la aplicación. La primera puesta en marcha puede tardar
mientras se cargan las imágenes incluidas.

El administrador da de alta cuentas en **Usuarios** y asigna tareas desde **Taller**.
Un empleado ve sus órdenes asignadas en **Mis trabajos** y puede actualizar sus tareas y
fichar sus horas. Al migrar una base existente, los gerentes pasan a administrador y los
demás usuarios a empleado. Se conservan las cuentas, contraseñas y fichas vinculadas.

La API instalada escucha en `127.0.0.1:8765`. PostgreSQL solo es accesible dentro de
la red de Docker. Respaldar la instalación requiere conservar el volumen
`electromecanica-luis-local_datos` y el fichero privado
`%LOCALAPPDATA%\ElectromecanicaLuis\Datos\.env`, que contiene las claves generadas en el
primer arranque. El acceso directo **Detener servicios del taller** y el desinstalador
detienen los contenedores y conservan ambos.

### Generar el instalador

En el equipo de compilación deben estar disponibles Flutter con Dart 3.14.3 o posterior,
Visual Studio con las herramientas de C++, Docker Desktop e Inno Setup 6. Desde la raíz:

```powershell
.\packaging\windows\build-installer.ps1
```

El archivo se genera en `dist\instalador-windows\`. Se puede elegir un SDK concreto con
`-Flutter C:\ruta\flutter\bin\flutter.bat` y otro compilador de Inno Setup con `-Iscc`.
La instalación utiliza una base nueva e independiente de la de desarrollo.

## Arranque rápido de la nueva aplicación en este equipo (Windows)

### Requisitos comprobados

| Requisito | Estado en este equipo |
|---|---|
| Docker Desktop | Instalado; hay que abrirlo y esperar a que indique **Engine running** |
| Docker Compose | Instalado |
| Flutter para Windows/web | Windows, Chrome y Visual Studio están disponibles |
| Dart requerido por el proyecto | `>= 3.14.3 < 4.0.0` |
| Android | SDK instalado, pero faltan licencias; no es necesario para probar en Windows o Chrome |

El Flutter instalado inicialmente en este equipo es 3.47.0 con Dart 3.13.0 y **no puede resolver este proyecto**. Antes de ejecutar el frontend, actualiza el canal estable. El propio resolvedor recomienda Flutter 3.50.3 o posterior:

```powershell
flutter channel stable
flutter upgrade
flutter --version
```

Comprueba que la salida muestra Dart 3.14.3 o posterior. Para Android, además, ejecuta `flutter doctor --android-licenses`; para Windows o web no hace falta.

### 1. Levantar PostgreSQL y la API

Abre Docker Desktop. Cuando aparezca **Engine running**, abre PowerShell en la raíz del repositorio:

```powershell
cd C:\Users\GestinemFiscal\Electromecanica_Luis_App
.\packaging\windows\crear-config.ps1
docker compose up -d --build
docker compose ps
```

La primera ejecución descarga PostgreSQL y construye la imagen de la API, por lo que tarda más. `docker compose ps` debe mostrar los servicios `db` y `api` activos, y `db` como `healthy`.

Comprueba la API:

```powershell
Invoke-RestMethod http://127.0.0.1:8000/health
```

La respuesta esperada es `status = ok` y `database = ok`. La documentación interactiva queda en [Swagger](http://127.0.0.1:8000/docs).

Si este volumen ya existía con la configuración anterior, aplica una vez la rotación
de contraseña antes de arrancar la API. Conserva la base y su contenido:

```powershell
.\packaging\windows\crear-config.ps1
docker compose stop api
docker compose up -d --wait db
Get-Content -Raw backend/docker/actualizar-clave.sql | docker compose exec -T db psql -X -v ON_ERROR_STOP=1 -U taller -d postgres
docker compose up -d --build api
```

Si la instalación anterior tenía un certificado Verifactu y se cambió su `SECRET_KEY`,
vuelve a subir el certificado para guardarlo con la nueva clave.

### 2. Cargar datos ficticios para probar

En una base recién creada:

```powershell
docker compose exec api python -m app.datos_ejemplo
```

Este comando carga clientes, vehículos, facturas y órdenes ficticias. No lo ejecutes sobre una base que quieras conservar. Para entrar en la aplicación puedes usar, por ejemplo:

- Usuario: `luis`
- Contraseña: `taller2026`
- Rol: administrador

También crea `marta`, `antonio`, `jose`, `david` y `raul` con rol empleado y la misma
contraseña de demostración. Si prefieres una base vacía, crea el primer administrador
con `docker compose exec api python -m app.cli crear-usuario admin "Nombre"`.

### 3. Ejecutar el frontend Flutter

En otra ventana de PowerShell:

```powershell
cd C:\Users\GestinemFiscal\Electromecanica_Luis_App\frontend
flutter pub get
flutter run -d windows
```

Para probarlo en el navegador:

```powershell
flutter run -d chrome --web-port=8080
```

La URL de desarrollo es `http://127.0.0.1:8000`. La API permite CORS para los
orígenes web locales del puerto 8080.

Flutter permite recarga en caliente mientras `flutter run` está activo. La API de Docker no monta el código como volumen ni usa `--reload`; después de modificar el backend hay que reconstruirlo:

```powershell
docker compose up -d --build api
```

### 4. Parar o reiniciar el entorno

Parar los contenedores conservando la base de datos:

```powershell
docker compose down
```

Volver a arrancar:

```powershell
docker compose up -d
```

Para ver errores:

```powershell
docker compose logs -f api
docker compose logs -f db
```

Solo si quieres **borrar toda la base local** y empezar de cero:

```powershell
docker compose down -v
```

`-v` elimina el volumen de PostgreSQL y sus datos; no se puede deshacer.

## Comprobaciones de calidad

### Backend

La imagen normal excluye `tests/`, por lo que `docker compose exec api pytest` no encuentra pruebas. Desde la raíz, esta orden monta el código y ejecuta la suite contra la base aislada `taller_test`:

```powershell
docker compose run --rm --build -v "${PWD}\backend:/app:ro" api sh scripts/test-docker.sh
```

### Frontend

Después de actualizar Flutter y ejecutar `flutter pub get`:

```powershell
cd frontend
flutter analyze
flutter test
```

## Advertencias del entorno de desarrollo

Docker Compose usa las claves generadas en el `.env` de la raíz, ignorado por Git.
PostgreSQL queda en la red privada de Docker. La API solo se publica en
`127.0.0.1:8000`. La base de ejemplo se reserva para pruebas con datos ficticios.

## Aplicación antigua de consulta (Tkinter + Access)

Esta aplicación solo es necesaria si quieres probar el programa legacy de la raíz. Requiere Windows, Python 3.10+ y el controlador ODBC **Microsoft Access Driver (`*.mdb`, `*.accdb`)** de la misma arquitectura que Python.

En este equipo el antiguo directorio `venv` referencia una instalación de Python 3.13 que ya no existe, y no se ha detectado el controlador de Access. Crea un entorno nuevo en vez de reutilizarlo:

```powershell
cd C:\Users\GestinemFiscal\Electromecanica_Luis_App
python -m venv .venv-legacy
.\.venv-legacy\Scripts\Activate.ps1
python -m pip install --upgrade pip
pip install pyodbc reportlab ttkbootstrap pillow pyinstaller
python app.py
```

Ejecuta siempre `python app.py` desde la raíz: `config.json` se lee y se escribe respecto al directorio actual. Al abrir la interfaz, selecciona una base `.mdb` o `.accdb`.

Para generar el ejecutable usa la especificación incluida, que ya incorpora el recurso correcto `logo.png`:

```powershell
pyinstaller "Electromecanica Luis.spec"
```

El resultado queda en `dist\Electromecanica Luis\Electromecanica Luis.exe`.

## Estructura principal

```text
backend/             API FastAPI, modelos, migraciones y tests
frontend/            Aplicación Flutter para Windows, web y Android
docs/                Documentación funcional de Verifactu
docker-compose.yml   PostgreSQL y API para desarrollo
app.py, db.py, ui/   Aplicación antigua de consulta de Access
```

## Licencia y autoría

Software propiedad de Electromecánica Luis, con implementación técnica de Asesoría Gestinem SL (Santander, Cantabria; CIF B16916967). No está permitido su uso, distribución o edición sin autorización expresa.
