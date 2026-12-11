"""Utilidades de administración.

    python -m app.cli crear-usuario <usuario> "<Nombre>" [--rol gerente]

La contraseña se pide por teclado. Sirve sobre todo para crear el primer
gerente tras instalar; el resto de usuarios se crean desde la aplicación.
"""

import argparse
import getpass
import sys

from sqlalchemy import select

from app.core.security import hash_password
from app.db.session import SessionLocal
from app.models import Usuario
from app.models.enums import Rol


def crear_usuario(username: str, nombre: str, rol: str, password: str) -> None:
    with SessionLocal() as db:
        if db.scalar(select(Usuario).where(Usuario.username == username.lower())):
            sys.exit(f"El usuario '{username}' ya existe")
        db.add(Usuario(username=username.lower(), nombre=nombre, rol=rol, password_hash=hash_password(password)))
        db.commit()
    print(f"Usuario '{username}' creado con rol {rol}")


def main() -> None:
    parser = argparse.ArgumentParser(prog="python -m app.cli")
    sub = parser.add_subparsers(dest="orden", required=True)
    p = sub.add_parser("crear-usuario")
    p.add_argument("username")
    p.add_argument("nombre")
    p.add_argument("--rol", choices=[r.value for r in Rol], default=Rol.GERENTE.value)
    args = parser.parse_args()
    if args.orden == "crear-usuario":
        password = getpass.getpass("Contraseña: ")
        if len(password) < 8:
            sys.exit("La contraseña debe tener al menos 8 caracteres")
        if password != getpass.getpass("Repite la contraseña: "):
            sys.exit("Las contraseñas no coinciden")
        crear_usuario(args.username, args.nombre, args.rol, password)


if __name__ == "__main__":
    main()
