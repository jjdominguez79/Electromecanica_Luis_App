"""Ficha integral del cliente e historial de comunicaciones.

Revision ID: c8a7d1e4f2b9
Revises: b3e418f970a2
"""

from alembic import op
import sqlalchemy as sa

revision = "c8a7d1e4f2b9"
down_revision = "b3e418f970a2"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "cliente_comunicaciones",
        sa.Column("id", sa.Integer(), nullable=False),
        sa.Column("cliente_id", sa.Integer(), nullable=False),
        sa.Column("canal", sa.String(length=20), nullable=False),
        sa.Column("destinatario", sa.String(length=150), nullable=False),
        sa.Column("asunto", sa.String(length=200), nullable=True),
        sa.Column("mensaje", sa.Text(), nullable=True),
        sa.Column("estado", sa.String(length=20), server_default="iniciada", nullable=False),
        sa.Column("fecha", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.Column("usuario_id", sa.Integer(), nullable=True),
        sa.ForeignKeyConstraint(["cliente_id"], ["clientes.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["usuario_id"], ["usuarios.id"], ondelete="SET NULL"),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index("ix_cliente_comunicaciones_cliente_id", "cliente_comunicaciones", ["cliente_id"])


def downgrade() -> None:
    op.drop_index("ix_cliente_comunicaciones_cliente_id", table_name="cliente_comunicaciones")
    op.drop_table("cliente_comunicaciones")
