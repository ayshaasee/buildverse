import json
from types import SimpleNamespace

from app import ai_service


def test_generate_corrections_allows_verified_dependency_file(monkeypatch):

    repository_file = "src/main/java/org/springframework/samples/petclinic/owner/PetTypeRepository.java"
    cache_file = "src/main/java/org/springframework/samples/petclinic/system/CacheConfiguration.java"

    original_sources = [
        {"path": repository_file, "content": "original repository"},
        {"path": cache_file, "content": "original cache configuration"},
    ]

    monkeypatch.setattr(
        ai_service,
        "read_agent_workspace_source_files",
        lambda workspace, files: [
            item for item in original_sources if item["path"] in files
        ],
    )

    gemini_response = {
        "changes": [
            {
                "file": repository_file,
                "operation": "modify",
                "summary": "Update pet type caching",
                "new_content": "corrected repository",
            },
            {
                "file": cache_file,
                "operation": "modify",
                "summary": "Add petTypes cache",
                "new_content": "corrected cache configuration",
            },
        ],
        "notes": ["Added the required dependency cache configuration."],
    }

    fake_client = SimpleNamespace(
        models=SimpleNamespace(
            generate_content=lambda **kwargs: SimpleNamespace(
                text=json.dumps(gemini_response)
            )
        )
    )

    monkeypatch.setattr(ai_service, "client", fake_client)
    monkeypatch.setattr(ai_service, "MODELS", ["test-model"])
    monkeypatch.setattr(ai_service, "MAX_RETRIES", 1)

    result = ai_service.generate_agent_corrections(
        workspace_path="fake-workspace",
        diagnosis={
            "retry_recommended": True,
            "recommended_fixes": [
                {"file": repository_file},
                {"file": cache_file},
            ],
        },
        allowed_files=[repository_file, cache_file],
    )

    assert len(result["changes"]) == 2

    corrected_cache = next(
        change for change in result["changes"] if change["file"] == cache_file
    )

    assert corrected_cache["new_content"] == "corrected cache configuration"
    assert corrected_cache["original_content"] == "original cache configuration"

import pytest


def test_generate_corrections_rejects_unauthorized_file():

    with pytest.raises(ValueError, match="outside the verified dependency allowlist"):
        ai_service.generate_agent_corrections(
            workspace_path="fake-workspace",
            diagnosis={
                "retry_recommended": True,
                "recommended_fixes": [{"file": "Unauthorized.java"}],
            },
            allowed_files=["PetTypeRepository.java"],
        )
