import io
import logging
from unittest.mock import patch

from app.api.auth import token_digest
from app.logging.logger import logger
from app.models import LoginSession, Review, User
from app.models.workspace import ReviewTurn


def test_clear_saved_reviews_only(client, db):
    client.base_url = "http://testserver/api/v1/"
    demo = client.post("projects/demo").json()
    root = "projects/" + demo["id"]
    review_id = client.get(root + "/reviews").json()[0]["id"]
    db.add(Review(id="other", project_id="test-project", report={}, title="Unrelated"))
    db.flush()
    for key in (review_id, "other"):
        db.add(ReviewTurn(review_id=key, question="Why?", answer="Sample", lines=[1]))
    db.commit()
    path = root + "/clear-reviews"
    assert client.post(path, json={"name": "Wrong"}).status_code == 409
    assert len(client.get(root + "/reviews").json()) == 2
    assert client.post(path, json={"name": demo["name"]}).status_code == 204
    assert client.get(root + "/reviews").json() == []
    assert client.get(root + "/reviews/progress").json() is None
    assert db.query(ReviewTurn).one().review_id == "other"
    assert db.get(Review, "other")


def test_revoke_sessions_for_one_account(client, db):
    client.base_url = "http://testserver/api/v1/"
    db.add(User(id="visitor", username="visitor", password_hash="test"))
    db.flush()
    for token, user in [("other", "test-user"), ("visitor", "visitor")]:
        db.add(LoginSession(digest=token_digest(token), user_id=user, expires_at=4102444800))
    db.commit()
    with patch("app.services.github.forget") as forget:
        assert client.post("auth/logout-all").status_code == 204
        assert {c.args[0] for c in forget.call_args_list} == {
            token_digest("test-token"), token_digest("other")}
    for token, expected in [("test-token", 401), ("other", 401), ("visitor", 200)]:
        assert client.get("auth/me", headers={"Authorization": "Bearer " + token}).status_code == expected


def test_provider_tracebacks_are_omitted():
    stream = io.StringIO()
    handler = logging.StreamHandler(stream)
    logger.addHandler(handler)
    try:
        raise RuntimeError("private prompt or token")
    except RuntimeError:
        logger.exception("provider_failure request_id=example")
    finally:
        logger.removeHandler(handler)
    assert stream.getvalue().strip() == "provider_failure request_id=example"
