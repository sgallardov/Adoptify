"""add_admin_audit_deletions

Eliminar cuentas y fundaciones desde administración: cada eliminación queda en admin_audit_logs con
qué se borró (target_type "user" o "foundation" y su id) y el motivo que escribió el administrador.
No se guarda el correo ni el nombre: los datos de la cuenta eliminada no deben sobrevivir en otra tabla.

Revision ID: 0029
Revises: 0028
"""
from alembic import op
import sqlalchemy as sa

revision = "0029"
down_revision = "0028"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.add_column("admin_audit_logs", sa.Column("target_type", sa.String(20), nullable=True))
    op.add_column("admin_audit_logs", sa.Column("target_id", sa.Integer(), nullable=True))
    op.add_column("admin_audit_logs", sa.Column("reason", sa.Text(), nullable=True))


def downgrade() -> None:
    op.drop_column("admin_audit_logs", "reason")
    op.drop_column("admin_audit_logs", "target_id")
    op.drop_column("admin_audit_logs", "target_type")
