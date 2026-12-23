from sqlalchemy import func

from app.models.message import Message
from app.repositories.conversation_repository import ConversationRepository


class MessageRepository:

    def __init__(self, db):
        self.db = db

    def save(self, conversation_id, role, content, *, sources=None):

        conversation = ConversationRepository(self.db).require(conversation_id)
        conversation.updated_at = func.now()
        message = Message(
            conversation_id=conversation_id,
            role=role,
            content=content,
            sources=sources,
        )

        self.db.add(message)

        self.db.commit()

    def get_messages(self, conversation_id):

        ConversationRepository(self.db).require(conversation_id)
        return (
            self.db.query(Message)
            .filter(
                Message.conversation_id == conversation_id
            )
            .order_by(Message.created_at)
            .all()
        )