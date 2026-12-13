"""Unifica los roles de acceso en administrador y empleado."""

from alembic import op


revision = "b3e418f970a2"
down_revision = "077eb54163e9"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.execute("UPDATE usuarios SET rol = 'admin' WHERE rol = 'gerente'")
    op.execute("UPDATE usuarios SET rol = 'empleado' WHERE rol IN ('recepcion', 'jefe_taller', 'mecanico')")
    op.create_check_constraint("ck_usuarios_rol", "usuarios", "rol IN ('admin', 'empleado')")


def downgrade() -> None:
    op.drop_constraint("ck_usuarios_rol", "usuarios", type_="check")
    op.execute("UPDATE usuarios SET rol = 'gerente' WHERE rol = 'admin'")
    # El rol anterior concreto de un empleado deja de distinguirse al migrar.
    op.execute("UPDATE usuarios SET rol = 'mecanico' WHERE rol = 'empleado'")
