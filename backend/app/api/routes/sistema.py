"""Autenticación, usuarios, empleados y datos del taller."""

from datetime import date
from enum import Enum

from fastapi import APIRouter, Depends, HTTPException, status
from fastapi.security import OAuth2PasswordRequestForm
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.api.deps import solo_gerente, usuario_actual
from app.core.security import crear_token, hash_password, verify_password
from app.db.session import get_db
from app.models import ConfiguracionTaller, Empleado, RegistroFacturacion, Usuario
from app.schemas.sistema import (
    ConfiguracionRead,
    ConfiguracionUpdate,
    EmpleadoBase,
    EmpleadoRead,
    EmpleadoUpdate,
    Token,
    UsuarioCreate,
    UsuarioRead,
    UsuarioUpdate,
)
from app.models.enums import EstadoRegistro, FormaJuridica, RegimenIva, TributacionRenta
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


@auth_router.post("/login", response_model=Token)
def login(form: OAuth2PasswordRequestForm = Depends(), db: Session = Depends(get_db)):
    usuario = db.scalar(select(Usuario).where(Usuario.username == form.username.strip().lower()))
    if usuario is None or not usuario.activo or not verify_password(form.password, usuario.password_hash):
        raise HTTPException(status.HTTP_401_UNAUTHORIZED, "Usuario o contraseña incorrectos")
    return Token(access_token=crear_token(usuario.id, usuario.rol))


@auth_router.get("/me", response_model=UsuarioRead)
def yo(usuario: Usuario = Depends(usuario_actual)):
    return _usuario_read(usuario)


# --- Usuarios (solo gerente) ---


@router.get("/usuarios", response_model=list[UsuarioRead], dependencies=[Depends(solo_gerente)])
def listar_usuarios(db: Session = Depends(get_db)):
    return [_usuario_read(u) for u in db.scalars(select(Usuario).order_by(Usuario.username))]


@router.post("/usuarios", response_model=UsuarioRead, status_code=status.HTTP_201_CREATED)
def crear_usuario(
    datos: UsuarioCreate, db: Session = Depends(get_db), yo: Usuario = Depends(solo_gerente)
):
    usuario = Usuario(
        username=datos.username.strip().lower(),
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
    registrar(db, yo, "usuario", usuario.id, "alta", {"rol": usuario.rol})
    db.commit()
    return _usuario_read(usuario)


@router.patch("/usuarios/{usuario_id}", response_model=UsuarioRead)
def actualizar_usuario(
    usuario_id: int,
    datos: UsuarioUpdate,
    db: Session = Depends(get_db),
    yo: Usuario = Depends(solo_gerente),
):
    usuario = db.get(Usuario, usuario_id)
    if usuario is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Usuario no encontrado")
    cambios = datos.model_dump(exclude_unset=True)
    if "password" in cambios:
        usuario.password_hash = hash_password(cambios.pop("password"))
    for campo, valor in cambios.items():
        setattr(usuario, campo, valor.value if hasattr(valor, "value") else valor)
    registrar(db, yo, "usuario", usuario.id, "modificacion", {"campos": sorted(datos.model_fields_set)})
    db.commit()
    return _usuario_read(usuario)


# --- Empleados ---


@router.get("/empleados", response_model=list[EmpleadoRead], dependencies=[Depends(usuario_actual)])
def listar_empleados(solo_activos: bool = True, db: Session = Depends(get_db)):
    stmt = select(Empleado).order_by(Empleado.nombre)
    if solo_activos:
        stmt = stmt.where(Empleado.activo)
    return db.scalars(stmt).all()


@router.post(
    "/empleados",
    response_model=EmpleadoRead,
    status_code=status.HTTP_201_CREATED,
    dependencies=[Depends(solo_gerente)],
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


@router.patch("/empleados/{empleado_id}", response_model=EmpleadoRead, dependencies=[Depends(solo_gerente)])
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


@router.get("/configuracion", response_model=ConfiguracionRead, dependencies=[Depends(usuario_actual)])
def ver_configuracion(db: Session = Depends(get_db)):
    return obtener_configuracion(db)


@router.patch("/configuracion", response_model=ConfiguracionRead)
def actualizar_configuracion(
    datos: ConfiguracionUpdate, db: Session = Depends(get_db), yo: Usuario = Depends(solo_gerente)
):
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
    if conf.sif_productor_nif:
        conf.sif_productor_nif = nifs.normalizar(conf.sif_productor_nif)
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
        raise HTTPException(status.HTTP_422_UNPROCESSABLE_CONTENT, "; ".join(errores))
    registrar(db, yo, "configuracion", 1, "modificacion", {"campos": sorted(datos.model_fields_set)})
    db.commit()
    db.refresh(conf)
    return conf
