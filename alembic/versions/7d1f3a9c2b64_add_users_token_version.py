"""add users.token_version

Revision ID: 7d1f3a9c2b64
Revises: 38484a58a149
Create Date: 2026-12-17 22:00:00.000000

Access tokens carry the token_version of their user. A password reset
raises it, which cancels every access token issued before the reset.
"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


# revision identifiers, used by Alembic.
revision: str = '7d1f3a9c2b64'
down_revision: Union[str, Sequence[str], None] = '38484a58a149'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    """Upgrade schema."""
    op.add_column(
        'users',
        sa.Column(
            'token_version',
            sa.Integer(),
            server_default=sa.text('0'),
            nullable=False,
        ),
    )


def downgrade() -> None:
    """Downgrade schema."""
    op.drop_column('users', 'token_version')
