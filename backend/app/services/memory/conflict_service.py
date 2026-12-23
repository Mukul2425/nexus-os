from app.services.memory.conflict import MemoryConflictDetector
from app.services.memory.retriever import MemoryRetriever


class MemoryConflictService:
    def __init__(self, llm_provider, db):
        self.detector = MemoryConflictDetector(llm_provider)
        self.retriever = MemoryRetriever(db)

    def find_conflicts(self, content: str, top_k: int = 5) -> list[str]:
        return [
            item["memory_id"]
            for item in self.retriever.retrieve(content, top_k=top_k)
            if self.detector.is_conflict(existing_memory=item["content"], new_memory=content)
        ]
