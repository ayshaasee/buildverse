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
