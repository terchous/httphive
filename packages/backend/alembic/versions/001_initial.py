"""Initial migration - create entries table

Revision ID: 001
Revises: 
Create Date: 2026-04-19

"""
from typing import Sequence, Union
from alembic import op
import sqlalchemy as sa

revision: str = '001'
down_revision: Union[str, None] = None
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.create_table(
        'entries',
        sa.Column('id', sa.String(36), primary_key=True),
        sa.Column('url', sa.String(2048), nullable=False),
        sa.Column('method', sa.String(10), server_default='GET'),
        sa.Column('headers', sa.JSON, nullable=True),
        sa.Column('query_params', sa.JSON, nullable=True),
        sa.Column('tags', sa.JSON, nullable=True),
        sa.Column('notes', sa.Text, nullable=True, server_default=''),
        sa.Column('request_body', sa.Text, nullable=True),
        sa.Column('response_status', sa.Integer, nullable=True),
        sa.Column('response_headers', sa.JSON, nullable=True),
        sa.Column('response_body', sa.Text, nullable=True),
        sa.Column('response_time_ms', sa.Float, nullable=True),
        sa.Column('created_at', sa.DateTime, server_default=sa.text('CURRENT_TIMESTAMP')),
        sa.Column('updated_at', sa.DateTime, server_default=sa.text('CURRENT_TIMESTAMP')),
        sa.Column('synced_at', sa.DateTime, nullable=True),
    )
    op.create_index('ix_entries_url', 'entries', ['url'])
    op.create_index('ix_entries_created_at', 'entries', ['created_at'])


def downgrade() -> None:
    op.drop_index('ix_entries_created_at', table_name='entries')
    op.drop_index('ix_entries_url', table_name='entries')
    op.drop_table('entries')