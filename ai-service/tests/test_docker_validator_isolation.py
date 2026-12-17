import pytest

from app import docker_validator


@pytest.fixture
def isolated_workspace(tmp_path, monkeypatch):
    workspace = tmp_path / "workspace"
    agent_root = workspace / "agent-workspaces"

    agent_root.mkdir(parents=True)

    monkeypatch.setattr(docker_validator, "WORKSPACE", workspace)
    monkeypatch.setattr(
        docker_validator,
        "AGENT_WORKSPACES_ROOT",
        agent_root.resolve(),
    )

    return workspace, agent_root


def test_rejects_original_repository_path(isolated_workspace, tmp_path):
    workspace, _ = isolated_workspace

    original_repo = tmp_path / "original-repository"
    original_repo.mkdir()

    with pytest.raises(ValueError, match="Invalid agent workspace path"):
        docker_validator.prepare_agent_validation_workspace(str(original_repo))


def test_rejects_agent_workspaces_root_itself(isolated_workspace):
    _, agent_root = isolated_workspace

    with pytest.raises(ValueError, match="Agent workspace not found"):
        docker_validator.prepare_agent_validation_workspace(str(agent_root))


def test_rejects_missing_agent_workspace(isolated_workspace):
    _, agent_root = isolated_workspace

    missing_workspace = agent_root / "missing"

    with pytest.raises(ValueError, match="Agent workspace not found"):
        docker_validator.prepare_agent_validation_workspace(str(missing_workspace))


def test_creates_separate_validation_copy_and_excludes_generated_files(
    isolated_workspace,
):
    _, agent_root = isolated_workspace

    source = agent_root / "serviceWatch"
    source.mkdir()

    (source / "IncidentController.java").write_text(
        "original agent workspace content",
        encoding="utf-8",
    )

    excluded_directories = [
        ".git",
        "target",
        "node_modules",
        ".venv",
        "__pycache__",
        "dist",
        "build",
    ]

    for directory in excluded_directories:
        folder = source / directory
        folder.mkdir()
        (folder / "generated.txt").write_text(
            "generated content",
            encoding="utf-8",
        )

    validation_copy = docker_validator.prepare_agent_validation_workspace(str(source))

    assert validation_copy != source
    assert validation_copy.is_dir()

    copied_file = validation_copy / "IncidentController.java"
    assert copied_file.read_text(encoding="utf-8") == (
        "original agent workspace content"
    )

    for directory in excluded_directories:
        assert not (validation_copy / directory).exists()

    # Changes to the validation copy must not affect the agent workspace.
    copied_file.write_text("modified during validation", encoding="utf-8")

    original_file = source / "IncidentController.java"
    assert original_file.read_text(encoding="utf-8") == (
        "original agent workspace content"
    )


def test_creates_unique_validation_workspace_for_each_run(
    isolated_workspace,
):
    _, agent_root = isolated_workspace

    source = agent_root / "serviceWatch"
    source.mkdir()

    first_run = docker_validator.prepare_agent_validation_workspace(str(source))
    second_run = docker_validator.prepare_agent_validation_workspace(str(source))

    assert first_run != second_run
    assert first_run.is_dir()
    assert second_run.is_dir()


def test_rejects_symbolic_links(isolated_workspace, tmp_path):
    _, agent_root = isolated_workspace

    source = agent_root / "serviceWatch"
    source.mkdir()

    outside_file = tmp_path / "outside.txt"
    outside_file.write_text("outside content", encoding="utf-8")

    symlink = source / "outside-link.txt"

    try:
        symlink.symlink_to(outside_file)
    except (OSError, NotImplementedError):
        pytest.skip("Symbolic link creation is unavailable on this system")

    with pytest.raises(ValueError, match="Symbolic links are not allowed"):
        docker_validator.prepare_agent_validation_workspace(str(source))

from pathlib import Path


@pytest.mark.parametrize(
    "path_type",
    ["original_repository", "agent_workspace", "arbitrary_directory"],
)
def test_docker_rejects_unapproved_workspace_paths(
    isolated_workspace, tmp_path, monkeypatch, path_type
):
    workspace, agent_root = isolated_workspace

    monkeypatch.setattr(
        docker_validator,
        "RUNS_ROOT",
        (workspace / "validation-runs").resolve(),
    )

    paths = {
        "original_repository": tmp_path / "original-repository",
        "agent_workspace": agent_root / "serviceWatch",
        "arbitrary_directory": tmp_path / "arbitrary",
    }

    unapproved_path = paths[path_type]
    unapproved_path.mkdir(parents=True)

    docker_called = False

    def fake_popen(*args, **kwargs):
        nonlocal docker_called
        docker_called = True
        raise AssertionError("Docker must not run for an unapproved path")

    monkeypatch.setattr(
        docker_validator.subprocess,
        "Popen",
        fake_popen,
    )

    with pytest.raises(ValueError, match="Invalid validation run workspace path"):
        docker_validator.execute_validation_container(unapproved_path)

    assert docker_called is False


@pytest.mark.parametrize(
    "validation_type",
    ["experiment", "agent"],
)
def test_docker_accepts_approved_validation_workspaces(
    isolated_workspace, monkeypatch, validation_type
):
    workspace, _ = isolated_workspace

    runs_root = (workspace / "validation-runs").resolve()
    agent_runs_root = (workspace / "agent-validation-runs").resolve()

    monkeypatch.setattr(docker_validator, "RUNS_ROOT", runs_root)

    if validation_type == "experiment":
        run_path = runs_root / "serviceWatch" / "experiment-1" / "run-1"
    else:
        run_path = agent_runs_root / "run-1"

    run_path.mkdir(parents=True)

    captured_command = []

    class FakeProcess:
        returncode = 0

        def communicate(self, timeout=None):
            return "Validation completed", None

    def fake_popen(command, **kwargs):
        captured_command.extend(command)
        return FakeProcess()

    monkeypatch.setattr(
        docker_validator.subprocess,
        "Popen",
        fake_popen,
    )

    result = docker_validator.execute_validation_container(run_path)

    assert result["exit_code"] == 0
    assert "--mount" in captured_command

    expected_mount = f"type=bind,source={run_path.resolve()},target=/workspace"
    assert expected_mount in captured_command
    assert str(workspace / "agent-workspaces") not in " ".join(captured_command)
