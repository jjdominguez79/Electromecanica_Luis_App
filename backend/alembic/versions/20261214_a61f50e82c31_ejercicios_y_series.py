"""Gestión explícita de ejercicios y series.

Revision ID: a61f50e82c31
Revises: c8a7d1e4f2b9
"""

from alembic import op
import sqlalchemy as sa

revision = "a61f50e82c31"
down_revision = "c8a7d1e4f2b9"
branch_labels = None
depends_on = None


PROTEGER_CON_EJERCICIO = """
CREATE OR REPLACE FUNCTION proteger_factura() RETURNS trigger LANGUAGE plpgsql AS $$
BEGIN
    IF TG_OP = 'DELETE' THEN
        IF OLD.origen = 'app' AND OLD.estado <> 'borrador' THEN
            RAISE EXCEPTION 'Una factura emitida no se puede borrar: se corrige con una rectificativa';
        END IF;
        RETURN OLD;
    END IF;
    IF OLD.origen = 'app' AND OLD.estado <> 'borrador' AND (
        NEW.serie, NEW.numero, NEW.fecha, NEW.ejercicio, NEW.nombre_cliente, NEW.nif_cliente,
        NEW.direccion_cliente, NEW.base_imponible, NEW.cuota_iva, NEW.total, NEW.tipo,
        NEW.origen, NEW.factura_rectificada_id, NEW.causa_rectificacion, NEW.fecha_operacion
    ) IS DISTINCT FROM (
        OLD.serie, OLD.numero, OLD.fecha, OLD.ejercicio, OLD.nombre_cliente, OLD.nif_cliente,
        OLD.direccion_cliente, OLD.base_imponible, OLD.cuota_iva, OLD.total, OLD.tipo,
        OLD.origen, OLD.factura_rectificada_id, OLD.causa_rectificacion, OLD.fecha_operacion
    ) THEN
        RAISE EXCEPTION 'Los datos fiscales de una factura emitida no se pueden modificar';
    END IF;
    RETURN NEW;
END $$;
"""

PROTEGER_SIN_EJERCICIO = PROTEGER_CON_EJERCICIO.replace(
    "NEW.fecha, NEW.ejercicio,", "NEW.fecha,"
).replace("OLD.fecha, OLD.ejercicio,", "OLD.fecha,")


def upgrade() -> None:
    op.create_table(
        "ejercicios",
        sa.Column("anio", sa.SmallInteger(), nullable=False),
        sa.Column("estado", sa.String(length=10), server_default="abierto", nullable=False),
        sa.Column("abierto_en", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.Column("abierto_por_id", sa.Integer(), nullable=True),
        sa.Column("cerrado_en", sa.DateTime(timezone=True), nullable=True),
        sa.Column("cerrado_por_id", sa.Integer(), nullable=True),
        sa.CheckConstraint("estado IN ('abierto', 'cerrado')", name="ck_ejercicios_estado"),
        sa.ForeignKeyConstraint(["abierto_por_id"], ["usuarios.id"], ondelete="SET NULL"),
        sa.ForeignKeyConstraint(["cerrado_por_id"], ["usuarios.id"], ondelete="SET NULL"),
        sa.PrimaryKeyConstraint("anio"),
    )
    op.add_column("series", sa.Column("activa", sa.Boolean(), server_default=sa.true(), nullable=False))

    # Conserva instalaciones ya en producción: los ejercicios históricos quedan
    # cerrados y el del año actual continúa abierto. En una instalación vacía el
    # primer ejercicio sí tendrá que abrirse desde la aplicación.
    op.execute("""
        INSERT INTO ejercicios (anio, estado, cerrado_en)
        SELECT anio,
               CASE WHEN anio = EXTRACT(YEAR FROM CURRENT_DATE)::int THEN 'abierto' ELSE 'cerrado' END,
               CASE WHEN anio = EXTRACT(YEAR FROM CURRENT_DATE)::int THEN NULL ELSE now() END
        FROM (
            SELECT ejercicio AS anio FROM series
            UNION
            SELECT EXTRACT(YEAR FROM fecha)::int FROM facturas WHERE origen = 'app'
        ) existentes
        WHERE anio BETWEEN 2000 AND 2200
        ON CONFLICT (anio) DO NOTHING
    """)
    op.execute("""
        INSERT INTO series (tipo_documento, codigo, ejercicio, ultimo_numero, descripcion, activa)
        SELECT valores.tipo, valores.codigo, e.anio, 0, valores.descripcion, true
        FROM ejercicios e
        CROSS JOIN (VALUES
            ('resguardo', 'RD', 'Resguardos de depósito'),
            ('presupuesto', 'P', 'Presupuestos'),
            ('orden', 'OR', 'Órdenes de reparación'),
            ('factura', 'F', 'Facturas ordinarias'),
            ('factura_simplificada', 'FS', 'Facturas simplificadas'),
            ('factura_rectificativa', 'R', 'Facturas rectificativas')
        ) AS valores(tipo, codigo, descripcion)
        WHERE e.estado = 'abierto'
        ON CONFLICT ON CONSTRAINT uq_series_tipo_codigo_ejercicio DO NOTHING
    """)

    op.alter_column("facturas", "serie", existing_type=sa.String(length=10), type_=sa.String(length=15))
    op.add_column("facturas", sa.Column("ejercicio", sa.SmallInteger(), nullable=True))
    op.execute("UPDATE facturas SET ejercicio = EXTRACT(YEAR FROM fecha)::int WHERE origen = 'app'")
    op.create_foreign_key(
        "fk_facturas_ejercicio_ejercicios", "facturas", "ejercicios", ["ejercicio"], ["anio"], ondelete="RESTRICT"
    )
    op.create_index("ix_facturas_ejercicio", "facturas", ["ejercicio"])
    op.create_check_constraint(
        "ck_facturas_fecha_ejercicio",
        "facturas",
        "ejercicio IS NULL OR ejercicio = EXTRACT(YEAR FROM fecha)::int",
    )
    op.execute(PROTEGER_CON_EJERCICIO)


def downgrade() -> None:
    op.execute(PROTEGER_SIN_EJERCICIO)
    op.drop_constraint("ck_facturas_fecha_ejercicio", "facturas", type_="check")
    op.drop_index("ix_facturas_ejercicio", table_name="facturas")
    op.drop_constraint("fk_facturas_ejercicio_ejercicios", "facturas", type_="foreignkey")
    op.drop_column("facturas", "ejercicio")
    op.alter_column("facturas", "serie", existing_type=sa.String(length=15), type_=sa.String(length=10))
    op.drop_column("series", "activa")
    op.drop_table("ejercicios")
