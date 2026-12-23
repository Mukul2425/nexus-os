from sqlalchemy import select

from app.core.exceptions import ConversationNotFoundError
from app.models import Conversation


class ConversationRepository:
    def __init__(self, db):
        self.db = db
        self.project_id = db.info["project_id"]

    def create(self):
        conversation = Conversation(project_id=self.project_id)
        self.db.add(conversation)
        self.db.commit()
        self.db.refresh(conversation)
        return conversation

    def get(self, conversation_id):
        return self.db.scalar(select(Conversation).where(
            Conversation.project_id == self.project_id, Conversation.id == conversation_id
        ))

    def require(self, conversation_id):
        conversation = self.get(conversation_id)
        if conversation is None:
            raise ConversationNotFoundError()
        return conversation
