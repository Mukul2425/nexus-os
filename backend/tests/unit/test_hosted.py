import pytest
import hosted


def test_exclusive_maintenance_and_rotation(tmp_path):
    home = tmp_path / "preview"
    with hosted.exclusive(home):
        with pytest.raises(ValueError), hosted.exclusive(home):
            pass
        hosted.rotate(home)
        invite = home / "invite.txt"
        first = invite.read_text()
        assert len(first.strip()) >= 24 and invite.stat().st_mode & 0o077 == 0
        hosted.rotate(home)
        assert first != invite.read_text()
        with pytest.raises(ValueError):
            hosted.initialize(home)
        with pytest.raises(ValueError):
            hosted.checkpoint(home)


def test_beta_environment_is_independent(tmp_path, monkeypatch):
    monkeypatch.setenv("GEMINI_API_KEY", "personal")
    monkeypatch.setenv("DATABASE_URL", "personal")
    monkeypatch.setenv("GITHUB_TOKEN", "personal")
    env = hosted.api_env(tmp_path, "invitation")
    assert "personal" not in str(env)
    assert env["DEMO_ONLY"] == env["HOSTED_PREVIEW"] == "true"
    assert env["DATABASE_URL"].endswith(str(tmp_path / "nexus.db"))
