def test_create_conversation(client):

    response = client.post(
        "/conversations"
    )

    assert response.status_code == 200

    data = response.json()

    assert "conversation_id" in data
    assert data["conversation_id"]

def test_history_and_deletion(client, db):
    from app.repositories.message_repository import MessageRepository

    cid = client.post("/conversations").json()["conversation_id"]
    MessageRepository(db).save(cid, "user", "Test history")
    assert client.get("/conversations").json()[0]["id"] == cid
    assert client.get("/conversations").json()[0]["title"] == "Test history"
    url = "/conversations/" + cid
    assert client.get(url + "/messages").json()[0]["content"] == "Test history"
    assert client.delete(url).status_code == 204
    assert client.get(url + "/messages").status_code == 404
    assert client.get("/conversations").json() == []
