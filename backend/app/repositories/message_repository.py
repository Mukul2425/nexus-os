from app.models.message import Message
from app.repositories.conversation_repository import ConversationRepository


class MessageRepository:

    def __init__(self, db):
        self.db = db

    def save(self, conversation_id, role, content):

        conversation = ConversationRepository(self.db).require(conversation_id)
        from sqlalchemy import func
        conversation.updated_at = func.now()
        message = Message(
            conversation_id=conversation_id,
            role=role,
            content=content,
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