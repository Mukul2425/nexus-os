from unittest.mock import MagicMock, patch
from app.schemas.llm import LLMResponse

def test_chat(client):

    conversation_response = client.post(
        "/conversations"
    )

    assert conversation_response.status_code == 200

    conversation_id = (
        conversation_response
        .json()["conversation_id"]
    )

    mock_provider = MagicMock()

    mock_provider.generate_with_tools.return_value = (
        LLMResponse(
            text="Hello Mukul!"
        )
    )


    with patch(
        "app.api.chat.create_llm_provider",
        return_value=mock_provider,
    ):

        response = client.post(
            "/chat",
            json={
                "conversation_id": conversation_id,
                "message": "Hello",
            },
        )

    assert response.status_code == 200

    assert response.json() == {
    "response": "Hello Mukul!",
    "sources": [],
    }

    mock_provider.generate_with_tools.assert_called_once()




def test_chat_returns_rag_sources(client):

    conversation_response = client.post(
        "/conversations"
    )

    assert conversation_response.status_code == 200

    conversation_id = (
        conversation_response
        .json()["conversation_id"]
    )

    mock_provider = MagicMock()

    mock_provider.generate_with_tools.return_value = (
    LLMResponse(
        text="Gemini is used by Nexus."
        )
    )

    fake_retrieved_results = [
        {
            "content": "Nexus uses Gemini.",
            "document": "nexus.txt", "version": 1,
            "document_id": "doc-123",
            "chunk_id": 0,
            "distance": 0.12,
        },
        {
            "content": "Some unrelated information.",
            "document": "other.txt",
            "document_id": "doc-456",
            "chunk_id": 3,
            "distance": 0.81,
        },
    ]

    with patch(
        "app.services.rag.context.retrieve",
        return_value=fake_retrieved_results,
    ):

        with patch(
            "app.api.chat.create_llm_provider",
            return_value=mock_provider,
        ):

            response = client.post(
                "/chat",
                json={
                    "conversation_id": conversation_id,
                    "message": "Which LLM does Nexus use?",
                },
            )

    assert response.status_code == 200

    assert response.json() == {
        "response": "Gemini is used by Nexus.",
        "sources": [
            {
                "document": "nexus.txt", "version": 1,
                "document_id": "doc-123",
                "chunk_id": 0,
                "distance": 0.12,
            }
        ],
    }

def test_saved_stream_sources_reopen_original_version(client):
    async def stream(messages):
        yield "SQLite"

    doc = client.post("/documents", files={"document": ("plan.md", b"SQLite")}).json()
    thread = client.post("/conversations").json()["conversation_id"]
    provider = MagicMock()
    provider.stream = stream
    provider.generate.return_value = '{"memories":[]}'
    with patch("app.api.chat.create_llm_provider", return_value=provider):
        result = client.post("/chat/stream", json={"message": "Which DB?", "conversation_id": thread})
    assert result.text == "SQLite"
    url = "/documents/" + doc["document_id"]
    assert client.put(url + "?expected_version=1", files={"document": ("plan.md", b"Postgres")}).status_code == 200
    message = client.get(f"/conversations/{thread}/messages").json()[-1]
    source = message["sources"][0]
    assert source["document_id"] == doc["document_id"] and source["version"] == 1
    assert client.get(url + "/versions/1/chunks/0").json()["content"] == "SQLite"
    assert client.get(url + "/versions/1/chunks/-1").status_code == 404
