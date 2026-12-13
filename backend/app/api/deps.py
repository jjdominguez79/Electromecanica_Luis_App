import jwt
from fastapi import Depends, HTTPException, status
from fastapi.security import OAuth2PasswordBearer
from sqlalchemy.orm import Session

from app.core.security import leer_token
from app.db.session import get_db
from app.models import Usuario
from app.models.enums import Rol

oauth2 = OAuth2PasswordBearer(tokenUrl="/api/v1/auth/login")


def usuario_actual(token: str = Depends(oauth2), db: Session = Depends(get_db)) -> Usuario:
    no_autorizado = HTTPException(
        status.HTTP_401_UNAUTHORIZED,
        "Sesión no válida o caducada",
        headers={"WWW-Authenticate": "Bearer"},
    )
    try:
        payload = leer_token(token)
        usuario_id = int(payload["sub"])
    except (jwt.PyJWTError, KeyError, ValueError):
        raise no_autorizado
    usuario = db.get(Usuario, usuario_id)
    if usuario is None or not usuario.activo or usuario.rol not in (Rol.ADMIN, Rol.EMPLEADO):
        raise no_autorizado
    return usuario


def solo_admin(usuario: Usuario = Depends(usuario_actual)) -> Usuario:
    if usuario.rol != Rol.ADMIN:
        raise HTTPException(status.HTTP_403_FORBIDDEN, "Esta operación requiere un administrador")
    return usuario
