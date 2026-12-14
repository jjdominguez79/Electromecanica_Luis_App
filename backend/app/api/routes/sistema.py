"""Autenticación, usuarios, empleados y datos del taller."""

from datetime import date
from enum import Enum

from fastapi import APIRouter, Depends, HTTPException, status
from fastapi.security import OAuth2PasswordRequestForm
from sqlalchemy import select, text
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.api.deps import solo_admin, usuario_actual
from app.core.config import settings
from app.core.security import crear_token, hash_password, verify_password
from app.db.session import get_db
from app.models import ConfiguracionTaller, Empleado, RegistroFacturacion, Usuario
from app.schemas.sistema import (
    ConfiguracionRead,
    ConfiguracionUpdate,
    ConfiguracionInicialEstado,
    EmpleadoBase,
    EmpleadoRead,
    EmpleadoUpdate,
    PrimerAdministradorCreate,
    Token,
    UsuarioCreate,
    UsuarioRead,
    UsuarioUpdate,
)
from app.models.enums import EstadoRegistro, FormaJuridica, RegimenIva, Rol, TributacionRenta
from app.services import nif as nifs
from app.services.auditoria import registrar
from app.verifactu import servicio as verifactu

auth_router = APIRouter(prefix="/auth", tags=["autenticación"])
router = APIRouter(tags=["sistema"])


def _usuario_read(u: Usuario) -> UsuarioRead:
    return UsuarioRead(
        id=u.id,
        username=u.username,
        nombre=u.nombre,
        rol=u.rol,
        activo=u.activo,
        empleado_id=u.empleado.id if u.empleado else None,
    )


@auth_router.get("/setup", response_model=ConfiguracionInicialEstado)
def estado_configuracion_inicial(db: Session = Depends(get_db)):
    """Indica si una instalación nueva necesita su primera cuenta."""
    existe = db.scalar(select(Usuario.id).limit(1))
    return ConfiguracionInicialEstado(requerida=existe is None)


@auth_router.post("/setup", response_model=Token, status_code=status.HTTP_201_CREATED)
def crear_primer_administrador(
    datos: PrimerAdministradorCreate, db: Session = Depends(get_db)
):
    """Crea una única cuenta administradora en una base completamente vacía.

    El bloqueo evita que dos asistentes abiertos al mismo tiempo puedan crear
    dos cuentas sin autenticar. Si ya hay cualquier usuario, la administración
    de cuentas debe hacerse desde una sesión de administrador o mediante la CLI
    de recuperación.
    """
    db.execute(text("LOCK TABLE usuarios IN EXCLUSIVE MODE"))
    if db.scalar(select(Usuario.id).limit(1)) is not None:
        raise HTTPException(
            status.HTTP_409_CONFLICT, "La configuración inicial ya se ha completado"
        )
    username = datos.username.strip().lower()
    nombre = datos.nombre.strip()
    if len(username) < 3 or not nombre:
        raise HTTPException(
            status.HTTP_422_UNPROCESSABLE_ENTITY,
            "El usuario debe tener al menos 3 caracteres y el nombre no puede estar vacío",
        )
    usuario = Usuario(
        username=username,
        nombre=nombre,
        rol=Rol.ADMIN.value,
        activo=True,
        password_hash=hash_password(datos.password),
    )
    db.add(usuario)
    db.flush()
    token = crear_token(usuario.id, usuario.rol)
    db.commit()
    return Token(access_token=token)


@auth_router.post("/login", response_model=Token)
def login(form: OAuth2PasswordRequestForm = Depends(), db: Session = Depends(get_db)):
    usuario = db.scalar(select(Usuario).where(Usuario.username == form.username.strip().lower()))
    if usuario is None or not usuario.activo or not verify_password(form.password, usuario.password_hash):
        raise HTTPException(status.HTTP_401_UNAUTHORIZED, "Usuario o contraseña incorrectos")
    return Token(access_token=crear_token(usuario.id, usuario.rol))


@auth_router.get("/me", response_model=UsuarioRead)
def yo(usuario: Usuario = Depends(usuario_actual)):
    return _usuario_read(usuario)


# --- Usuarios ---


def _vincular_empleado(db: Session, usuario: Usuario, empleado_id: int | None) -> None:
    if empleado_id is None:
        if usuario.rol == Rol.EMPLEADO and usuario.empleado is None:
            usuario.empleado = Empleado(nombre=usuario.nombre)
        return
    empleado = db.get(Empleado, empleado_id, with_for_update=True)
    if empleado is None or not empleado.activo:
        raise HTTPException(status.HTTP_422_UNPROCESSABLE_ENTITY, "La ficha de empleado no está activa o no existe")
    if empleado.usuario_id is not None and empleado.usuario_id != usuario.id:
        raise HTTPException(status.HTTP_409_CONFLICT, "La ficha ya está vinculada a otro usuario")
    if usuario.empleado is not None and usuario.empleado.id != empleado.id:
        usuario.empleado = None
        db.flush()
    usuario.empleado = empleado


@router.get("/usuarios", response_model=list[UsuarioRead], dependencies=[Depends(solo_admin)])
def listar_usuarios(db: Session = Depends(get_db)):
    return [_usuario_read(u) for u in db.scalars(select(Usuario).order_by(Usuario.username))]


@router.post("/usuarios", response_model=UsuarioRead, status_code=status.HTTP_201_CREATED)
def crear_usuario(
    datos: UsuarioCreate, db: Session = Depends(get_db), yo: Usuario = Depends(solo_admin)
):
    username = datos.username.strip().lower()
    if len(username) < 3:
        raise HTTPException(status.HTTP_422_UNPROCESSABLE_ENTITY, "El usuario debe tener al menos 3 caracteres")
    usuario = Usuario(
        username=username,
        nombre=datos.nombre,
        rol=datos.rol.value,
        activo=datos.activo,
        password_hash=hash_password(datos.password),
    )
    db.add(usuario)
    try:
        db.flush()
    except IntegrityError:
        db.rollback()
        raise HTTPException(status.HTTP_409_CONFLICT, "Ya existe ese nombre de usuario")
    _vincular_empleado(db, usuario, datos.empleado_id)
    registrar(db, yo, "usuario", usuario.id, "alta", {"rol": usuario.rol})
    db.commit()
    return _usuario_read(usuario)


@router.patch("/usuarios/{usuario_id}", response_model=UsuarioRead)
def actualizar_usuario(
    usuario_id: int,
    datos: UsuarioUpdate,
    db: Session = Depends(get_db),
    yo: Usuario = Depends(solo_admin),
):
    # Serializa cambios de permisos entre administradores y vuelve a comprobar al actor.
    admins = db.scalars(
        select(Usuario).where(Usuario.rol == Rol.ADMIN, Usuario.activo)
        .order_by(Usuario.id).with_for_update().execution_options(populate_existing=True)
    ).all()
    if not any(admin.id == yo.id for admin in admins):
        raise HTTPException(status.HTTP_403_FORBIDDEN, "Se requiere un administrador activo")
    usuario = db.get(Usuario, usuario_id)
    if usuario is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Usuario no encontrado")
    cambios = datos.model_dump(exclude_none=True)
    if usuario.id == yo.id and (cambios.get("activo") is False or cambios.get("rol", Rol.ADMIN) != Rol.ADMIN):
        raise HTTPException(status.HTTP_409_CONFLICT, "No puedes desactivar ni retirar tu propio acceso de administrador")
    password = cambios.pop("password", None)
    if password is not None:
        usuario.password_hash = hash_password(password)
    empleado_id = cambios.pop("empleado_id", None)
    for campo, valor in cambios.items():
        setattr(usuario, campo, valor.value if hasattr(valor, "value") else valor)
    _vincular_empleado(db, usuario, empleado_id)
    registrar(db, yo, "usuario", usuario.id, "modificacion", {"campos": sorted(datos.model_fields_set)})
    db.commit()
    return _usuario_read(usuario)


# --- Empleados ---


@router.get("/empleados", response_model=list[EmpleadoRead], dependencies=[Depends(solo_admin)])
def listar_empleados(solo_activos: bool = True, db: Session = Depends(get_db)):
    stmt = select(Empleado).order_by(Empleado.nombre)
    if solo_activos:
        stmt = stmt.where(Empleado.activo)
    return db.scalars(stmt).all()


@router.post(
    "/empleados",
    response_model=EmpleadoRead,
    status_code=status.HTTP_201_CREATED,
    dependencies=[Depends(solo_admin)],
)
def crear_empleado(datos: EmpleadoBase, db: Session = Depends(get_db)):
    empleado = Empleado(**datos.model_dump())
    db.add(empleado)
    try:
        db.commit()
    except IntegrityError:
        db.rollback()
        raise HTTPException(status.HTTP_409_CONFLICT, "Ese usuario ya está asociado a otro empleado")
    return empleado


@router.patch("/empleados/{empleado_id}", response_model=EmpleadoRead, dependencies=[Depends(solo_admin)])
def actualizar_empleado(empleado_id: int, datos: EmpleadoUpdate, db: Session = Depends(get_db)):
    empleado = db.get(Empleado, empleado_id)
    if empleado is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Empleado no encontrado")
    for campo, valor in datos.model_dump(exclude_unset=True).items():
        setattr(empleado, campo, valor)
    try:
        db.commit()
    except IntegrityError:
        db.rollback()
        raise HTTPException(status.HTTP_409_CONFLICT, "Ese usuario ya está asociado a otro empleado")
    return empleado


# --- Datos del taller ---


def validar_fiscalidad(conf: ConfiguracionTaller) -> list[str]:
    """Coherencia entre forma jurídica, tributación, régimen de IVA, NIF y Verifactu."""
    errores = []
    sociedad = conf.forma_juridica == FormaJuridica.SOCIEDAD
    if sociedad and conf.tributacion_renta != TributacionRenta.IS:
        errores.append("Una sociedad tributa por el Impuesto sobre Sociedades")
    if not sociedad and conf.tributacion_renta == TributacionRenta.IS:
        errores.append("Un autónomo tributa por IRPF, no por el Impuesto sobre Sociedades")
    if conf.regimen_iva == RegimenIva.SIMPLIFICADO and conf.tributacion_renta != TributacionRenta.IRPF_OBJETIVA:
        errores.append("El régimen simplificado de IVA solo es posible con IRPF en estimación objetiva (módulos)")
    nif = nifs.normalizar(conf.nif)
    if nif:
        if not nifs.es_valido(nif):
            errores.append("El NIF del titular no es válido")
        elif sociedad and nif[0].isdigit():
            errores.append("Una sociedad tiene NIF de persona jurídica (empieza por letra)")
        elif not sociedad and nif[0] not in "0123456789XYZKLM":
            errores.append("Un autónomo tiene NIF de persona física (DNI o NIE)")
    if conf.verifactu_activo and not (nif and conf.razon_social and nifs.es_valido(nif)):
        errores.append("Para activar Verifactu hacen falta la razón social y el NIF del titular")
    return errores


def obtener_configuracion(db: Session) -> ConfiguracionTaller:
    conf = db.get(ConfiguracionTaller, 1)
    if conf is None:  # la migración la crea; esto cubre bases restauradas a mano
        conf = ConfiguracionTaller(id=1, razon_social="", nif="")
        db.add(conf)
        db.flush()
    return conf


@router.get("/configuracion", response_model=ConfiguracionRead, dependencies=[Depends(solo_admin)])
def ver_configuracion(db: Session = Depends(get_db)):
    return obtener_configuracion(db)


@router.patch("/configuracion", response_model=ConfiguracionRead)
def actualizar_configuracion(
    datos: ConfiguracionUpdate, db: Session = Depends(get_db), yo: Usuario = Depends(solo_admin)
):
    if settings.modo_local_sin_red and datos.verifactu_activo is True:
        raise HTTPException(status.HTTP_403_FORBIDDEN, "VERI*FACTU requiere remisión a la AEAT")
    conf = obtener_configuracion(db)
    cambios = datos.model_dump(exclude_unset=True)
    estaba_activo = conf.verifactu_activo
    if "verifactu_entorno" in cambios and cambios["verifactu_entorno"] != conf.verifactu_entorno and db.scalar(
        select(RegistroFacturacion.id).where(RegistroFacturacion.estado == EstadoRegistro.PENDIENTE).limit(1)
    ):
        raise HTTPException(status.HTTP_409_CONFLICT, "Hay registros Verifactu pendientes de enviar: espera a que se envíen")
    for campo, valor in cambios.items():
        setattr(conf, campo, valor.value if isinstance(valor, Enum) else valor)
    if conf.nif:
        conf.nif = nifs.normalizar(conf.nif) or ""
    errores = validar_fiscalidad(conf)
    if cambios.get("verifactu_activo") is True:
        errores += [e for e in verifactu.requisitos_activacion(conf) if e not in errores]
        conf.verifactu_fin = None
    elif cambios.get("verifactu_activo") is False and estaba_activo:
        hoy = date.today()
        if verifactu.enviado_en_el_anio(db, hoy.year):
            # Quien remite voluntariamente debe seguir hasta el final del año natural
            conf.verifactu_activo = True
            conf.verifactu_fin = date(hoy.year, 12, 31)
    if errores:
        db.rollback()
        raise HTTPException(status.HTTP_422_UNPROCESSABLE_ENTITY, "; ".join(errores))
    registrar(db, yo, "configuracion", 1, "modificacion", {"campos": sorted(datos.model_fields_set)})
    db.commit()
    db.refresh(conf)
    return conf
