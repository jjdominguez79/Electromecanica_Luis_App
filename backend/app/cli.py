"""Utilidades de administración.

    python -m app.cli crear-usuario <usuario> "<Nombre>" [--rol admin]

La contraseña se pide por teclado. Sirve sobre todo para crear el primer
administrador tras instalar; el resto de usuarios se crean desde la aplicación.
"""

import argparse
import getpass
import sys

from sqlalchemy import select

from app.core.security import hash_password
from app.db.session import SessionLocal
from app.models import Empleado, Usuario
from app.models.enums import Rol


def crear_usuario(username: str, nombre: str, rol: str, password: str) -> None:
    username = username.strip().lower()
    nombre = nombre.strip()
    if not 3 <= len(username) <= 50 or not 1 <= len(nombre) <= 120:
        sys.exit("El usuario debe tener de 3 a 50 caracteres y el nombre de 1 a 120")
    with SessionLocal() as db:
        if db.scalar(select(Usuario).where(Usuario.username == username)):
            sys.exit(f"El usuario '{username}' ya existe")
        usuario = Usuario(username=username, nombre=nombre, rol=rol, password_hash=hash_password(password))
        if rol == Rol.EMPLEADO:
            usuario.empleado = Empleado(nombre=nombre)
        db.add(usuario)
        db.commit()
    print(f"Usuario '{username}' creado con rol {rol}")


def main() -> None:
    parser = argparse.ArgumentParser(prog="python -m app.cli")
    sub = parser.add_subparsers(dest="orden", required=True)
    p = sub.add_parser("crear-usuario")
    p.add_argument("username")
    p.add_argument("nombre")
    p.add_argument("--rol", choices=[r.value for r in Rol], default=Rol.ADMIN.value)
    p.add_argument("--password-stdin", action="store_true", help="Lee la contraseña por entrada estándar")
    sub.add_parser("hay-admin")
    args = parser.parse_args()
    if args.orden == "crear-usuario":
        password = sys.stdin.readline().rstrip("\r\n") if args.password_stdin else getpass.getpass("Contraseña: ")
        if not 8 <= len(password) <= 128:
            sys.exit("La contraseña debe tener entre 8 y 128 caracteres")
        if not args.password_stdin and password != getpass.getpass("Repite la contraseña: "):
            sys.exit("Las contraseñas no coinciden")
        crear_usuario(args.username, args.nombre, args.rol, password)
    elif args.orden == "hay-admin":
        with SessionLocal() as db:
            existe = db.scalar(select(Usuario.id).where(Usuario.rol == Rol.ADMIN, Usuario.activo).limit(1))
        sys.exit(0 if existe is not None else 3)


if __name__ == "__main__":
    main()
