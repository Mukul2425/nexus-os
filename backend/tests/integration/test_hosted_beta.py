from unittest.mock import patch

from pydantic import SecretStr, ValidationError
import pytest

from app.core.config import Settings, settings


@pytest.fixture
def preview(client, monkeypatch):
    for key, value in dict(HOSTED_PREVIEW=True, DEMO_ONLY=True, ENVIRONMENT="beta",
                           BETA_INVITE_CODE=SecretStr("x"*32), BETA_ACCOUNTS=2,
                           HOURLY_OPERATIONS=2).items():
        monkeypatch.setattr(settings, key, value)
    return client


def test_preview_settings_fail_closed():
    values = dict(ENVIRONMENT="beta", HOSTED_PREVIEW=True, DEMO_ONLY=True,
                  BETA_INVITE_CODE="x"*32, GEMINI_API_KEY="disabled")
    assert Settings(**values).HOSTED_PREVIEW
    for bad in (dict(ENVIRONMENT="development"), dict(DEMO_ONLY=False),
                dict(BETA_INVITE_CODE="short"), dict(GEMINI_API_KEY="connected")):
        with pytest.raises(ValidationError):
            Settings(**{**values, **bad})


def test_capacity_and_ownership(preview):
    preview.base_url = "http://testserver/api/v1/"
    assert preview.get("auth/mode").json() == {"preview": True}
    creds = dict(username="participant", password="temporary long password")
    assert preview.post("auth/register", json=creds).status_code == 403
    assert preview.post("auth/register", json=dict(creds, invite="x"*32)).status_code == 201
    extra = dict(creds, username="next", invite="x"*32)
    assert preview.post("auth/register", json=extra).json()["error"]["code"] == "BETA_FULL"
    token = preview.post("auth/login", json=creds).json()["access_token"]
    preview.headers["Authorization"] = "Bearer " + token
    assert preview.get("projects/test-project").status_code == 404
    for i in range(5):
        assert preview.post("projects", json={"name": str(i)}).status_code == 201
    assert preview.post("projects", json={"name": "excess"}).status_code == 409
    assert preview.post("projects/demo").status_code == 200


def test_public_only_and_hourly_limit(preview):
    with patch("app.services.github.identify", return_value={
        "id": 7, "full_name": "team/demo", "default_branch": "main"
    }) as identify:
        assert preview.put("repository", json={"repository": "team/demo", "token": "private"}).status_code == 403
        identify.assert_not_called()
        assert preview.put("repository", json={"repository": "team/demo"}).status_code == 200
        assert preview.get("repository/branches").status_code == 429
        assert preview.delete("repository").status_code == 204
    for path in ("chat", "documents", "memories", "agent/run", "reviews/example/discussion"):
        assert preview.post(path).status_code == 403
    assert preview.post("reviews", json=dict(roadmap_id="doc", roadmap_version=1,
                        snapshot_id="code", snapshot_version=1, lines=[1])).status_code == 403
