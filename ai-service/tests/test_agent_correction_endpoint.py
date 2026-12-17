from fastapi.testclient import TestClient
from app.main import app
from app import main

def test_generate_corrections_endpoint(monkeypatch):

    fake_corrections = {
        "changes": [
            {
                "file": "CacheConfiguration.java",
                "operation": "modify",
                "summary": "Add missing petTypes cache",
                "original_content": "old content",
                "new_content": "updated content",
            }
        ],
        "notes": ["Added missing cache configuration"],
    }

    def fake_generate(*args, **kwargs):
        return fake_corrections

    monkeypatch.setattr(main, "generate_agent_corrections", fake_generate)

    client = TestClient(app)

    response = client.post(
        "/agent-workspaces/generate-corrections",
        json={
            "workspace_path": "test-workspace",
            "diagnosis": {"retry_recommended": True},
            "allowed_files": ["CacheConfiguration.java"],
        },
    )

    assert response.status_code == 200

    data = response.json()

    assert "corrections" in data
    assert data["corrections"]["changes"][0]["file"] == "CacheConfiguration.java"


def test_generate_corrections_returns_429_on_quota_error(monkeypatch):

    class FakeQuotaError(Exception):
        code = 429

    def fake_generate(*args, **kwargs):
        raise FakeQuotaError("RESOURCE_EXHAUSTED")

    monkeypatch.setattr(
        main,
        "generate_agent_corrections",
        fake_generate,
    )

    client = TestClient(app)

    response = client.post(
        "/agent-workspaces/generate-corrections",
        json={
            "workspace_path": "test-workspace",
            "diagnosis": {"retry_recommended": True},
            "allowed_files": ["CacheConfiguration.java"],
        },
    )

    assert response.status_code == 429

    detail = response.json()["detail"]

    assert detail["error"] == "AI_QUOTA_EXCEEDED"
    assert "quota" in detail["message"].lower()
