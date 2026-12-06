"""add_conversation_reads

Contador de mensajes no leídos del chat: guarda hasta qué mensaje leyó cada participante de cada
conversación (el adoptante y cada socio de la fundación, por separado). Los chats que ya existían
parten leídos hasta su último mensaje, para que nadie vea de golpe todo el historial como nuevo.

Revision ID: 0025
Revises: 0024
"""
from alembic import op

revision = "0025"
down_revision = "0024"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.execute("""
        CREATE TABLE IF NOT EXISTS conversation_reads (
            conversation_id INTEGER NOT NULL REFERENCES conversations(id) ON DELETE CASCADE,
            user_id INTEGER NOT NULL REFERENCES users(id) ON DELETE CASCADE,
            last_read_message_id INTEGER NOT NULL,
            PRIMARY KEY (conversation_id, user_id)
        )
    """)
    # La API pública de Supabase no debe exponer qué leyó cada persona
    op.execute("ALTER TABLE conversation_reads ENABLE ROW LEVEL SECURITY")
    op.execute("""
        WITH last AS (SELECT conversation_id, max(id) AS message_id FROM messages GROUP BY conversation_id)
        INSERT INTO conversation_reads (conversation_id, user_id, last_read_message_id)
        SELECT c.id, c.user_id, last.message_id
        FROM conversations c JOIN last ON last.conversation_id = c.id
        UNION ALL
        SELECT c.id, u.id, last.message_id
        FROM conversations c
        JOIN last ON last.conversation_id = c.id
        JOIN users u ON u.foundation_id = c.foundation_id AND u.role <> 'adopter'
        ON CONFLICT DO NOTHING
    """)


def downgrade() -> None:
    op.execute("DROP TABLE IF EXISTS conversation_reads")
