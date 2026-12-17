import json
from types import SimpleNamespace

from app import ai_service
from app import repository_inspector


def test_generate_corrections_allows_verified_dependency_file(monkeypatch):

    repository_file = "src/main/java/org/springframework/samples/petclinic/owner/PetTypeRepository.java"
    cache_file = "src/main/java/org/springframework/samples/petclinic/system/CacheConfiguration.java"
    test_file = "src/test/java/org/springframework/samples/petclinic/owner/PetTypeRepositoryTest.java"

    original_sources = [
        {"path": repository_file, "content": "original repository"},
        {"path": cache_file, "content": "original cache configuration"},
        {"path": test_file, "content": "repository mock contract"},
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

    captured_prompt = {}

    def fake_generate_content(**kwargs):
        captured_prompt["contents"] = kwargs.get("contents", "")
        return SimpleNamespace(text=json.dumps(gemini_response))

    fake_client = SimpleNamespace(
        models=SimpleNamespace(generate_content=fake_generate_content)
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
        allowed_files=[repository_file, cache_file, test_file],
    )

    assert len(result["changes"]) == 2

    corrected_cache = next(
        change for change in result["changes"] if change["file"] == cache_file
    )

    assert corrected_cache["new_content"] == "corrected cache configuration"
    assert corrected_cache["original_content"] == "original cache configuration"

    # Verify test context reached Gemini.
    assert "repository mock contract" in str(captured_prompt["contents"])

    # Verify the test file was not modified.
    assert test_file not in [change["file"] for change in result["changes"]]

    assert "repository interfaces and existing test mocks as contracts" in str(
        captured_prompt["contents"]
    )

    assert "Preserve existing business rules" in str(captured_prompt["contents"])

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


def test_patch_application_rejects_original_repository(tmp_path, monkeypatch):
    original_repo = tmp_path / "serviceWatch"
    original_repo.mkdir()

    monkeypatch.setattr(repository_inspector, "WORKSPACE", tmp_path)

    with pytest.raises(ValueError, match="Invalid agent workspace path"):
        repository_inspector.apply_agent_workspace_patches(
            str(original_repo),
            {
                "changes": [
                    {
                        "file": "Test.java",
                        "operation": "create",
                        "original_content": "",
                        "new_content": "test",
                    }
                ]
            },
        )


def test_patch_application_rejects_workspace_outside_agent_root(tmp_path, monkeypatch):
    outside_workspace = tmp_path / "outside"
    outside_workspace.mkdir()

    monkeypatch.setattr(repository_inspector, "WORKSPACE", tmp_path)

    with pytest.raises(ValueError, match="Invalid agent workspace path"):
        repository_inspector.apply_agent_workspace_patches(
            str(outside_workspace),
            {
                "changes": [
                    {
                        "file": "Test.java",
                        "operation": "create",
                        "original_content": "",
                        "new_content": "test",
                    }
                ]
            },
        )


def test_patch_application_rejects_path_traversal(tmp_path, monkeypatch):
    agent_root = tmp_path / "agent-workspaces"
    workspace = agent_root / "experiment-1"
    workspace.mkdir(parents=True)

    monkeypatch.setattr(repository_inspector, "WORKSPACE", tmp_path)

    with pytest.raises(ValueError, match="Unsafe patch path"):
        repository_inspector.apply_agent_workspace_patches(
            str(workspace),
            {
                "changes": [
                    {
                        "file": "../outside.java",
                        "operation": "create",
                        "original_content": "",
                        "new_content": "test",
                    }
                ]
            },
        )


def test_patch_application_rejects_symbolic_links(tmp_path, monkeypatch):
    agent_root = tmp_path / "agent-workspaces"
    workspace = agent_root / "experiment-1"
    workspace.mkdir(parents=True)

    outside_file = tmp_path / "outside.java"
    outside_file.write_text("original content", encoding="utf-8")

    symlink = workspace / "linked.java"

    try:
        symlink.symlink_to(outside_file)
    except (OSError, NotImplementedError) as error:
        pytest.skip(f"Symbolic links unavailable: {error}")

    monkeypatch.setattr(repository_inspector, "WORKSPACE", tmp_path)

    with pytest.raises(ValueError, match="Symbolic links are not allowed"):
        repository_inspector.apply_agent_workspace_patches(
            str(workspace),
            {
                "changes": [
                    {
                        "file": "linked.java",
                        "operation": "modify",
                        "original_content": "original content",
                        "new_content": "modified content",
                    }
                ]
            },
        )

    assert outside_file.read_text(encoding="utf-8") == "original content"


def test_create_agent_workspace_rejects_invalid_repository_name(tmp_path, monkeypatch):
    monkeypatch.setattr(repository_inspector, "WORKSPACE", tmp_path)

    with pytest.raises(ValueError, match="Invalid repository name"):
        repository_inspector.create_agent_workspace("../serviceWatch", 1)


def test_create_agent_workspace_rejects_symbolic_links(tmp_path, monkeypatch):
    monkeypatch.setattr(repository_inspector, "WORKSPACE", tmp_path)

    experiment_path = tmp_path / "experiments" / "serviceWatch" / "experiment-1"
    experiment_path.mkdir(parents=True)

    outside_file = tmp_path / "outside.java"
    outside_file.write_text("original content", encoding="utf-8")

    symlink = experiment_path / "linked.java"

    try:
        symlink.symlink_to(outside_file)
    except (OSError, NotImplementedError) as error:
        pytest.skip(f"Symbolic links unavailable: {error}")

    with pytest.raises(ValueError, match="Symbolic links are not allowed"):
        repository_inspector.create_agent_workspace("serviceWatch", 1)

    assert outside_file.read_text(encoding="utf-8") == "original content"
