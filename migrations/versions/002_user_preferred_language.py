"""add preferred_language to users

Revision ID: 002_user_preferred_language
Revises: 001_baseline
Create Date: 2027-01-02

"""
from alembic import op
import sqlalchemy as sa


# revision identifiers, used by Alembic.
revision = '002_user_preferred_language'
down_revision = '001_baseline'
branch_labels = None
depends_on = None


def upgrade():
    with op.batch_alter_table('users') as batch_op:
        batch_op.add_column(
            sa.Column('preferred_language', sa.String(length=5), nullable=False, server_default='en')
        )


def downgrade():
    with op.batch_alter_table('users') as batch_op:
        batch_op.drop_column('preferred_language')
