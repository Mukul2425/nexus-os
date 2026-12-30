from math import isfinite

from google import genai
from google.genai import types

from app.core.config import settings


client = genai.Client(
    api_key=settings.GEMINI_API_KEY,
    http_options=types.HttpOptions(
        timeout=int(settings.GEMINI_TIMEOUT_SECONDS * 1000),
        retry_options=types.HttpRetryOptions(attempts=settings.GEMINI_MAX_RETRIES),
    ),
)
EMBEDDING_MODEL = "gemini-embedding-001"
BATCH_SIZE = 16


def embed_text(text: str) -> list[float]:
    return embed_documents([text])[0]


def embed_documents(texts: list[str]) -> list[list[float]]:
    # Keep the cache local to this upload. Chunk positions still matter for citations.
    unique = list(dict.fromkeys(texts))
    vectors = {}
    dimensions = None
    for start in range(0, len(unique), BATCH_SIZE):
        batch = unique[start:start + BATCH_SIZE]
        response = client.models.embed_content(model=EMBEDDING_MODEL, contents=batch)
        if not response.embeddings or len(response.embeddings) != len(batch):
            raise ValueError("Incomplete embedding batch")
        for text, embedding in zip(batch, response.embeddings):
            values = embedding.values
            if not values or not all(map(isfinite, values)):
                raise ValueError("Invalid embedding")
            dimensions = dimensions or len(values)
            if len(values) != dimensions:
                raise ValueError("Inconsistent embedding dimensions")
            vectors[text] = values
    return [vectors[text] for text in texts]
