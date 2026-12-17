import re
from pathlib import Path
from git import Repo
from git.exc import GitCommandError
import json
import xml.etree.ElementTree as ET

import shutil
import uuid

import os
import tempfile

import subprocess

WORKSPACE = Path("workspace").resolve()


def validate_github_url(url: str) -> str:
    """Validate and normalize a public GitHub repository URL."""

    pattern = r"^https://github\.com/([A-Za-z0-9_.-]+)/([A-Za-z0-9_.-]+)/?$"

    match = re.match(pattern, url.strip())

    if not match:
        raise ValueError("Please provide a valid GitHub repository URL.")

    owner, repo = match.groups()
    repo = repo.removesuffix(".git")

    return f"https://github.com/{owner}/{repo}.git"


def clone_repository(url: str) -> dict:
    """Clone a public repository into the Buildverse workspace."""

    clone_url = validate_github_url(url)

    WORKSPACE.mkdir(parents=True, exist_ok=True)

    repo_name = clone_url.rstrip("/").split("/")[-1].removesuffix(".git")
    repo_path = (WORKSPACE / repo_name).resolve()

    if WORKSPACE not in repo_path.parents:
        raise ValueError("Invalid repository destination.")

    if repo_path.exists():
        raise ValueError("This repository has already been cloned.")

    try:
        Repo.clone_from(
            clone_url,
            repo_path,
            depth=1,
            multi_options=["--no-tags"],
        )

        return {
            "message": "Repository cloned successfully.",
            "repository": repo_name,
            "status": "success",
        }

    except GitCommandError as error:
        raise RuntimeError("Unable to clone the repository.") from error


def create_experiment_workspace(repo_name: str, experiment_id: int) -> dict:
    """Create an isolated Git worktree for an experiment."""

    source_path = (WORKSPACE / repo_name).resolve()

    if not source_path.is_relative_to(WORKSPACE):
        raise ValueError("Invalid repository name.")

    if not source_path.is_dir() or not (source_path / ".git").exists():
        raise ValueError("Source repository not found.")

    source_repo = Repo(source_path)

    if source_repo.bare:
        raise ValueError("Invalid source repository.")

    experiments_root = WORKSPACE / "experiments" / repo_name
    experiments_root.mkdir(parents=True, exist_ok=True)

    workspace_path = (experiments_root / f"experiment-{experiment_id}").resolve()

    if not workspace_path.is_relative_to(experiments_root.resolve()):
        raise ValueError("Invalid experiment workspace.")

    if workspace_path.exists():
        raise ValueError("Experiment workspace already exists.")

    branch_name = f"buildverse/experiment-{experiment_id}"

    try:
        existing_branches = [branch.name for branch in source_repo.branches]

        if branch_name in existing_branches:
            raise ValueError("Experiment branch already exists.")

        source_repo.git.worktree("add", "-b", branch_name, str(workspace_path), "HEAD")

        return {
            "experiment_id": experiment_id,
            "repository": repo_name,
            "branch": branch_name,
            "workspace_path": str(workspace_path),
            "status": "READY",
        }

    except Exception:
        if workspace_path.exists():
            try:
                source_repo.git.worktree("remove", "--force", str(workspace_path))
            except Exception:
                pass

        raise


def reset_experiment_workspace(repo_name: str, experiment_id: int) -> dict:
    """Discard uncommitted changes in an isolated experiment workspace."""

    experiments_root = (WORKSPACE / "experiments" / repo_name).resolve()

    workspace_path = (experiments_root / f"experiment-{experiment_id}").resolve()

    if not experiments_root.is_relative_to(WORKSPACE):
        raise ValueError("Invalid repository name.")

    if not workspace_path.is_relative_to(experiments_root):
        raise ValueError("Invalid experiment workspace.")

    if not workspace_path.is_dir():
        raise ValueError("Experiment workspace not found.")

    experiment_repo = Repo(workspace_path)

    expected_branch = f"buildverse/experiment-{experiment_id}"

    if experiment_repo.active_branch.name != expected_branch:
        raise ValueError("Experiment is not on its expected branch.")

    try:
        experiment_repo.git.reset("--hard", "HEAD")
        experiment_repo.git.clean("-fd")

        return {
            "experiment_id": experiment_id,
            "repository": repo_name,
            "branch": expected_branch,
            "status": "RESET",
            "message": "Uncommitted experiment changes discarded successfully.",
        }

    except Exception as error:
        raise RuntimeError(f"Unable to reset experiment: {str(error)}")


def apply_experiment_patches(repo_name: str, experiment_id: int, patches: dict) -> dict:
    """Apply approved AI-generated patches to an isolated experiment."""

    workspace_path = (
        WORKSPACE / "experiments" / repo_name / f"experiment-{experiment_id}"
    ).resolve()

    experiments_root = (WORKSPACE / "experiments").resolve()

    if not workspace_path.is_relative_to(experiments_root):
        raise ValueError("Invalid experiment workspace.")

    if not workspace_path.is_dir():
        raise ValueError("Experiment workspace not found.")

    repo = Repo(workspace_path)

    expected_branch = f"buildverse/experiment-{experiment_id}"

    if repo.active_branch.name != expected_branch:
        raise ValueError("Experiment is not on its expected Git branch.")

    changes = patches.get("changes", [])

    if not isinstance(changes, list) or not changes:
        raise ValueError("No patches were provided.")

    if len(changes) > 15:
        raise ValueError("A maximum of 15 patches can be applied at once.")

    sensitive_names = {
        ".env",
        ".env.local",
        ".env.production",
        "id_rsa",
        "id_ed25519",
        "credentials",
        "secrets.yml",
        "secrets.yaml",
    }

    ignored_directories = {
        ".git",
        "node_modules",
        "__pycache__",
        ".venv",
        "venv",
        "target",
        "dist",
        "build",
    }

    allowed_extensions = {
        ".java",
        ".py",
        ".js",
        ".jsx",
        ".ts",
        ".tsx",
        ".html",
        ".css",
        ".scss",
        ".sql",
        ".xml",
        ".yml",
        ".yaml",
        ".properties",
    }

    validated_changes = []
    seen_paths = set()

    # Validate every patch before writing anything.
    for change in changes:

        if not isinstance(change, dict):
            raise ValueError("Invalid patch entry.")

        relative_path = Path(change.get("file", ""))

        if (
            not change.get("file")
            or relative_path.is_absolute()
            or ".." in relative_path.parts
            or not relative_path.parts
        ):
            raise ValueError("Invalid patch file path.")

        if relative_path.as_posix() in seen_paths:
            raise ValueError("Duplicate patch file path.")

        seen_paths.add(relative_path.as_posix())

        if (
            relative_path.name.lower() in sensitive_names
            or any(part.lower() in ignored_directories for part in relative_path.parts)
            or relative_path.suffix.lower() not in allowed_extensions
        ):
            raise ValueError(f"File is not allowed: {relative_path}")

        target_path = (workspace_path / relative_path).resolve()

        if not target_path.is_relative_to(workspace_path):
            raise ValueError("Patch targets a path outside the experiment.")

        operation = change.get("operation")
        new_content = change.get("new_content")

        if not isinstance(new_content, str):
            raise ValueError("Patch content must be a string.")

        if len(new_content) > 50000:
            raise ValueError("Patch content exceeds the 50,000 character limit.")

        if operation == "modify":
            if not target_path.is_file():
                raise ValueError(f"File to modify does not exist: {relative_path}")

        elif operation == "create":
            if target_path.exists():
                raise ValueError(f"File already exists: {relative_path}")

        else:
            raise ValueError("Unsupported patch operation.")

        validated_changes.append(
            {
                "path": target_path,
                "relative_path": relative_path.as_posix(),
                "operation": operation,
                "content": new_content,
            }
        )

    # Apply patches only after all entries pass validation.
    applied_files = []

    for change in validated_changes:

        target_path = change["path"]
        target_path.parent.mkdir(parents=True, exist_ok=True)

        if not target_path.parent.resolve().is_relative_to(workspace_path):
            raise ValueError("Invalid experiment directory.")

        target_path.write_text(change["content"], encoding="utf-8")

        applied_files.append(
            {
                "file": change["relative_path"],
                "operation": change["operation"],
            }
        )

    return {
        "experiment_id": experiment_id,
        "branch": expected_branch,
        "applied_files": applied_files,
        "total_files": len(applied_files),
        "status": "APPLIED",
    }


def apply_agent_generated_patches(
    repo_name: str, experiment_id: int, agent_run_id: int, patch_id: int, patches: dict
) -> dict:
    """
    Apply AI-generated patches to an isolated experiment.

    Requires:
    - Correct experiment branch.
    - Safe handling of existing experiment changes.
    - Exact original-content matches.
    - Safe relative paths.
    - All patches passing validation before writing.
    - Rollback if a write fails.
    """

    source_path = (WORKSPACE / repo_name).resolve()

    experiments_root = (WORKSPACE / "experiments").resolve()

    workspace_path = (
        experiments_root / repo_name / f"experiment-{experiment_id}"
    ).resolve()

    # 1. Validate repository and experiment locations.

    if not source_path.is_relative_to(WORKSPACE):
        raise ValueError("Invalid source repository.")

    if not source_path.is_dir():
        raise ValueError("Source repository not found.")

    if not (source_path / ".git").exists():
        raise ValueError("Source repository is not a Git repository.")

    if not workspace_path.is_relative_to(experiments_root):
        raise ValueError("Invalid experiment workspace.")

    if workspace_path == source_path:
        raise ValueError("Original repository cannot be modified.")

    if not workspace_path.is_dir():
        raise ValueError("Experiment workspace not found.")

    # 2. Verify Git worktree and branch.

    repo = Repo(workspace_path)
    source_repo = Repo(source_path)

    actual_root = Path(repo.git.rev_parse("--show-toplevel")).resolve()

    if actual_root != workspace_path:
        raise ValueError("Git workspace root mismatch.")

    expected_branch = f"buildverse/experiment-{experiment_id}"

    if repo.active_branch.name != expected_branch:
        raise ValueError("Incorrect experiment branch.")

    if not repo.git.rev_parse("--is-inside-work-tree") == "true":
        raise ValueError("Invalid Git worktree.")

    # 3. Reject unexpected existing modifications.

    original_status = source_repo.git.status("--porcelain=v1", "-z")

    # 4. Validate patch metadata.

    changes = patches.get("changes")

    if not isinstance(changes, list) or not changes:
        raise ValueError("No patches supplied.")

    if len(changes) > 15:
        raise ValueError("Maximum 15 patches allowed.")
    already_applied = []
    validated = []
    seen_paths = set()

    sensitive_names = {
        ".env",
        ".env.local",
        ".env.production",
        "id_rsa",
        "id_ed25519",
        "credentials",
        "secrets.yml",
        "secrets.yaml",
    }

    allowed_extensions = {
        ".java",
        ".py",
        ".js",
        ".jsx",
        ".ts",
        ".tsx",
        ".html",
        ".css",
        ".scss",
        ".sql",
        ".xml",
        ".yml",
        ".yaml",
        ".properties",
    }

    ignored_directories = {
        ".git",
        "node_modules",
        "__pycache__",
        ".venv",
        "venv",
        "target",
        "dist",
        "build",
    }

    # 5. Validate every patch before modifying anything.

    for change in changes:

        if not isinstance(change, dict):
            raise ValueError("Invalid patch entry.")

        raw_path = change.get("file")

        if (
            not isinstance(raw_path, str)
            or not raw_path
            or "\\" in raw_path
            or ":" in raw_path
            or "\x00" in raw_path
        ):
            raise ValueError("Invalid patch path.")

        relative_path = Path(raw_path)

        if (
            relative_path.is_absolute()
            or ".." in relative_path.parts
            or "." in relative_path.parts
            or not relative_path.parts
        ):
            raise ValueError("Unsafe patch path.")

        normalized = relative_path.as_posix()

        if normalized in seen_paths:
            raise ValueError("Duplicate patch path.")

        seen_paths.add(normalized)

        if (
            relative_path.name.lower() in sensitive_names
            or any(part.lower() in ignored_directories for part in relative_path.parts)
            or relative_path.suffix.lower() not in allowed_extensions
        ):
            raise ValueError(f"Restricted file: {normalized}")

        candidate = workspace_path / relative_path

        current = workspace_path

        for part in relative_path.parts:
            current = current / part

            if current.is_symlink():
                raise ValueError(f"Symbolic links are not allowed: {normalized}")

        target = candidate.resolve()

        if not target.is_relative_to(workspace_path):
            raise ValueError("Patch targets outside experiment.")

        operation = change.get("operation")
        new_content = change.get("new_content")
        original_content = change.get("original_content")

        if not isinstance(new_content, str):
            raise ValueError("Invalid new file content.")

        if len(new_content) > 50000:
            raise ValueError("Patch exceeds content limit.")

        if operation == "modify":

            if not isinstance(original_content, str):
                raise ValueError("Original baseline is missing.")

            if not target.is_file():
                raise ValueError(f"File to modify does not exist: {normalized}")

            current_content = target.read_text(encoding="utf-8")

            if current_content == new_content:
                already_applied.append(normalized)
                continue

            if current_content != original_content:
                raise ValueError(
                    f"BASELINE_CONFLICT: {normalized} "
                    "has changed since patch generation."
                )

            previous_content = target.read_bytes()

        elif operation == "create":

            if original_content != "":
                raise ValueError("Invalid create-file baseline.")

            if target.is_file():
                existing_content = target.read_text(encoding="utf-8")

                if existing_content == new_content:
                    already_applied.append(normalized)
                    continue

            raise ValueError(f"File already exists: {normalized}")

            previous_content = None

        else:
            raise ValueError("Unsupported patch operation.")

        validated.append(
            {
                "path": target,
                "relative_path": normalized,
                "operation": operation,
                "content": new_content.encode("utf-8"),
                "previous_content": previous_content,
            }
        )

    # 6. Apply atomically and maintain rollback information.

    applied = []

    try:

        for change in validated:

            target = change["path"]

            target.parent.mkdir(parents=True, exist_ok=True)

            if not target.parent.resolve().is_relative_to(workspace_path):
                raise ValueError("Invalid target directory.")

            temp_path = None

            try:

                with tempfile.NamedTemporaryFile(
                    mode="wb", dir=target.parent, delete=False
                ) as temp_file:

                    temp_path = Path(temp_file.name)

                    temp_file.write(change["content"])
                    temp_file.flush()
                    os.fsync(temp_file.fileno())

                os.replace(temp_path, target)

                applied.append(change)

            finally:

                if temp_path and temp_path.exists():
                    temp_path.unlink()

        # 7. Verify the original repository was untouched.

        current_original_status = source_repo.git.status("--porcelain=v1", "-z")

        # Record existing experiment changes so unrelated work is preserved.
        original_experiment_files = set(
            repo.git.diff("HEAD", "--name-only").splitlines()
        )
        original_experiment_files.update(repo.untracked_files)

        if current_original_status != original_status:
            raise RuntimeError("Original repository status changed during application.")

        # 8. Verify exactly the intended files changed.

        changed_files = set(repo.git.diff("HEAD", "--name-only").splitlines())
        changed_files.update(repo.untracked_files)

        expected_files = original_experiment_files | {
            item["relative_path"] for item in applied
        }

        if changed_files != expected_files:
            raise RuntimeError("Experiment diff contains unexpected file changes.")

        return {
            "agent_run_id": agent_run_id,
            "patch_id": patch_id,
            "experiment_id": experiment_id,
            "branch": expected_branch,
            "applied_files": [
                {"file": item["relative_path"], "operation": item["operation"]}
                for item in applied
            ],
            "already_applied_files": already_applied,
            "total_files": len(applied),
            "total_already_applied": len(already_applied),

            "total_files": len(applied),
            "status": "APPLIED",
        }

    except Exception as error:

        rollback_errors = []

        for change in reversed(applied):

            try:

                target = change["path"]
                previous = change["previous_content"]

                if previous is None:

                    target.unlink(missing_ok=True)

                else:

                    temp_path = None

                    try:

                        with tempfile.NamedTemporaryFile(
                            mode="wb", dir=target.parent, delete=False
                        ) as temp_file:

                            temp_path = Path(temp_file.name)
                            temp_file.write(previous)
                            temp_file.flush()
                            os.fsync(temp_file.fileno())

                        os.replace(temp_path, target)

                    finally:

                        if temp_path and temp_path.exists():
                            temp_path.unlink()

            except Exception as rollback_error:

                rollback_errors.append(str(rollback_error))

        if rollback_errors:
            raise RuntimeError(
                f"Patch application failed: {error}. "
                f"Rollback also encountered errors: {rollback_errors}"
            ) from error

        raise RuntimeError(
            f"Patch application failed. Changes were rolled back: {error}"
        ) from error


from collections import Counter

IMPORTANT_FILES = [
    "pom.xml",
    "build.gradle",
    "package.json",
    "requirements.txt",
    "pyproject.toml",
    "Dockerfile",
    "docker-compose.yml",
    "README.md",
    "tsconfig.json",
]


def build_template_dependency_graph(
    repo_name, source_file_index, java_analysis, dependency_graph
):
    class_map = {
        item["name"].lower(): item
        for item in java_analysis
        if item.get("name") and not item.get("is_test", False)
    }

    relationships = {}

    for item in java_analysis:
        class_id = f"{item.get('package')}.{item.get('name')}"

        for relation in item.get("field_relationships", []):
            relationships.setdefault(class_id, {})[relation["field"]] = relation[
                "package"
            ]

    for file in source_file_index:
        path = file["path"]

        if not path.endswith(".html"):
            continue

        content = read_repository_source_file_exact(repo_name, path)

        if not content:
            continue

        expressions = re.findall(r"\$\{([^}]+)\}", content)
        connected_classes = set()

        for expression in expressions:
            parts = re.findall(r"[a-zA-Z_]\w*", expression)

            if not parts:
                continue

            current = class_map.get(parts[0].lower())

            if not current:
                continue

            class_id = f"{current['package']}.{current['name']}"
            connected_classes.add(class_id)

            for field in parts[1:]:
                target_id = relationships.get(class_id, {}).get(field)

                if not target_id:
                    break

                connected_classes.add(target_id)
                class_id = target_id

        if not connected_classes:
            continue

        dependency_graph["nodes"].append(
            {
                "id": path,
                "name": path.split("/")[-1],
                "file": path,
                "type": "template",
                "spring_roles": [],
                "endpoints": [],
            }
        )

        for target_id in connected_classes:
            dependency_graph["edges"].append(
                {
                    "source": path,
                    "target": target_id,
                    "injection_types": [],
                    "relationship_types": ["template_reference"],
                }
            )

    return dependency_graph


def inspect_repository(repo_name: str) -> dict:
    """Inspect a cloned repository without executing its code."""

    repo_path = (WORKSPACE / repo_name).resolve()

    if WORKSPACE not in repo_path.parents:
        raise ValueError("Invalid repository name.")

    if not repo_path.is_dir() or not (repo_path / ".git").is_dir():
        raise ValueError("Repository not found in workspace.")

    file_types = Counter()
    important_files = []
    directories = []

    ignored_directories = {
        ".git",
        "node_modules",
        "__pycache__",
        ".venv",
        "venv",
        "target",
        "dist",
        "build",
    }

    for path in repo_path.rglob("*"):
        relative_path = path.relative_to(repo_path)

        if any(part in ignored_directories for part in relative_path.parts):
            continue

        if path.is_dir():
            if len(relative_path.parts) <= 2:
                directories.append(relative_path.as_posix())

        elif path.is_file():
            file_types[path.suffix.lower() or "no extension"] += 1

            if path.name in IMPORTANT_FILES:
                important_files.append(relative_path.as_posix())
    java_analysis = analyze_java_files(repo_path)
    dependency_graph = build_dependency_graph(java_analysis)
    source_file_index = list_source_files(repo_path)

    dependency_graph = build_template_dependency_graph(
        repo_name,
        source_file_index,
        java_analysis,
        dependency_graph,
    )
    return {
        "repository": repo_name,
        "total_files": sum(file_types.values()),
        "file_types": dict(file_types.most_common()),
        "important_files": sorted(important_files),
        "directories": sorted(directories),
        "source_file_index": source_file_index,
        "technologies": detect_technologies(repo_path),
        "java_analysis": java_analysis,
        "dependency_graph": dependency_graph,
    }


def detect_technologies(repo_path: Path) -> list[str]:
    """Detect technologies from source files and project manifests."""

    technologies = set()

    # Detect technologies from file extensions
    if any(repo_path.rglob("*.java")):
        technologies.add("Java")

    if any(repo_path.rglob("*.py")):
        technologies.add("Python")

    # Detect Docker
    if any(repo_path.rglob("Dockerfile")):
        technologies.add("Docker")

    if any(repo_path.rglob("docker-compose.yml")):
        technologies.add("Docker Compose")

    # Inspect Maven configuration files
    for pom_file in repo_path.rglob("pom.xml"):
        try:
            root = ET.parse(pom_file).getroot()

            artifact_ids = {
                element.text.strip()
                for element in root.iter()
                if element.tag.endswith("artifactId") and element.text
            }

            if "spring-boot-starter-parent" in artifact_ids or any(
                item.startswith("spring-boot-starter") for item in artifact_ids
            ):
                technologies.add("Spring Boot")

            if "postgresql" in artifact_ids:
                technologies.add("PostgreSQL")

            if "spring-boot-starter-data-redis" in artifact_ids:
                technologies.add("Redis")

            if "spring-kafka" in artifact_ids:
                technologies.add("Apache Kafka")

            technologies.add("Maven")

        except ET.ParseError:
            continue

    # Inspect Node.js configuration
    for package_file in repo_path.rglob("package.json"):
        try:
            package_data = json.loads(package_file.read_text(encoding="utf-8"))

            dependencies = {
                **package_data.get("dependencies", {}),
                **package_data.get("devDependencies", {}),
            }

            if "react" in dependencies:
                technologies.add("React")

            if "vite" in dependencies:
                technologies.add("Vite")

            if "typescript" in dependencies:
                technologies.add("TypeScript")

            technologies.add("Node.js")

        except (json.JSONDecodeError, OSError):
            continue

    return sorted(technologies)


def analyze_java_files(repo_path: Path) -> list[dict]:
    """Extract structural information from Java files."""

    java_files = []

    ignored_directories = {
        ".git", "target", "build", "node_modules"
    }

    role_mapping = {
        "RestController": "Controller",
        "Controller": "Controller",
        "Service": "Service",
        "Repository": "Repository",
        "Entity": "Entity",
        "Configuration": "Configuration",
        "Component": "Component",
    }

    for file_path in repo_path.rglob("*.java"):

        if any(part in ignored_directories for part in file_path.parts):
            continue

        try:
            content = file_path.read_text(encoding="utf-8")
        except (UnicodeDecodeError, OSError):
            continue

        package_match = re.search(
            r"^\s*package\s+([\w.]+)\s*;",
            content,
            re.MULTILINE
        )

        class_match = re.search(
    r"(?m)^\s*(?:(?:public|protected|private|abstract|final|static|sealed|non-sealed)\s+)*(class|interface|enum|record)\s+([A-Za-z_$][\w$]*)\b",
    content
)

        if not class_match:
            continue

            # Extract class inheritance and implemented interfaces
        declaration_end = content.find("{", class_match.end())

        declaration_header = (
            content[class_match.start() : declaration_end]
            if declaration_end != -1
            else ""
        )

        extends_match = re.search(r"\bextends\s+([\w.$]+)", declaration_header)

        implements_match = re.search(r"\bimplements\s+([^{]+)", declaration_header)

        extended_class = (
            extends_match.group(1).split(".")[-1] if extends_match else None
        )

        implemented_interfaces = []

        if implements_match:
            implemented_interfaces = [
                item.strip().split("<")[0].strip().split(".")[-1]
                for item in implements_match.group(1).split(",")
            ]

        annotations = re.findall(r"@(\w+)", content)

        spring_roles = []

        for annotation in annotations:
            if annotation in role_mapping:
                role = role_mapping[annotation]

                if role not in spring_roles:
                    spring_roles.append(role)

        endpoints = []

        # Find the controller's class-level URL prefix
        class_annotations = content[:class_match.start()]

        base_match = re.search(
            r'@RequestMapping\s*\(\s*(?:value\s*=\s*)?["\']([^"\']*)["\']',
            class_annotations
        )

        base_path = base_match.group(1) if base_match else ""

        http_methods = {
            "GetMapping": "GET",
            "PostMapping": "POST",
            "PutMapping": "PUT",
            "DeleteMapping": "DELETE",
            "PatchMapping": "PATCH",
        }

        for annotation, method in http_methods.items():
            pattern = (
                r"@" + annotation +
                r"\s*(?:\(\s*(?:value\s*=\s*)?['\"]([^'\"]*)['\"])?"
            )

            for match in re.finditer(pattern, content):
                method_path = match.group(1) or ""

                full_path = (
                    base_path.rstrip("/") + "/" +
                    method_path.lstrip("/")
                )

                full_path = full_path.rstrip("/") or "/"

                endpoints.append({
                    "method": method,
                    "path": full_path
                })

        # Extract imported classes
        imports = re.findall(
            r"^\s*import\s+(?!static\s+)([\w.]+);",
            content,
            re.MULTILINE
        )

        # Map imported class names to their full package paths
        imported_classes = {
            imported.split(".")[-1]: imported
            for imported in imports
        }

        # Detect JPA entity relationships from annotated fields
        field_relationships = []

        relationship_annotations = {
            "OneToOne",
            "OneToMany",
            "ManyToOne",
            "ManyToMany",
        }

        relationship_pattern = re.compile(
            r"@(?P<annotation>OneToOne|OneToMany|ManyToOne|ManyToMany)\b"
            r"[\s\S]*?"
            r"(?:(?:private|protected|public)\s+)"
            r"(?:final\s+)?"
            r"(?P<field_type>[\w.$]+)"
            r"(?:\s*<\s*(?P<generic>[\w.$]+)[^>]*>)?"
            r"\s+(?P<field>\w+)\s*(?:=[^;]*)?;",
            re.MULTILINE,
        )

        for match in relationship_pattern.finditer(content):
            target_name = match.group("generic") or re.search(
                r"[\w.$]+\s+(?P<type>[\w.$]+)\s+"
                + re.escape(match.group("field"))
                + r"\s*(?:=|;)",
                match.group(0),
            ).group("type")

            target_name = (
                match.group("generic") or match.group("field_type")
            ).split(".")[-1]

            target_fqn = imported_classes.get(
                target_name,
                (f"{package_match.group(1)}.{target_name}" if package_match else None),
            )

            if target_fqn:
                field_relationships.append(
                    {
                        "field": match.group("field"),
                        "class": target_name,
                        "package": target_fqn,
                        "annotation": match.group("annotation"),
                    }
                )

        # Detect the entity type in standard Spring Data repositories
        repository_entity = None

        repository_match = re.search(
            r"\bextends\s+(?:[\w.$]*\.)?"
            r"(?:JpaRepository|CrudRepository|PagingAndSortingRepository|"
            r"ListCrudRepository|ListPagingAndSortingRepository)"
            r"\s*<\s*([\w.$]+)",
            declaration_header,
        )

        if repository_match:
            entity_name = repository_match.group(1).split(".")[-1]

            repository_entity = {
                "class": entity_name,
                "package": imported_classes.get(
                    entity_name,
                    (
                        f"{package_match.group(1)}.{entity_name}"
                        if package_match
                        else None
                    ),
                ),
            }

        # Resolve implemented interfaces to fully qualified names
        implemented_interface_details = []

        for interface_name in implemented_interfaces:
            interface_fqn = imported_classes.get(
                interface_name,
                (
                    f"{package_match.group(1)}.{interface_name}"
                    if package_match
                    else None
                ),
            )

            if interface_fqn:
                implemented_interface_details.append(
                    {"name": interface_name, "package": interface_fqn}
                )

        # Resolve the extended class
        extended_class_fqn = None

        if extended_class:
            extended_class_fqn = imported_classes.get(
                extended_class,
                (
                    f"{package_match.group(1)}.{extended_class}"
                    if package_match
                    else None
                ),
            )

        # Find constructor parameters for this class
        constructor_dependencies = []

        class_name = class_match.group(2)

        constructor_pattern = (
            r"\b" + re.escape(class_name) +
            r"\s*\(([^)]*)\)\s*(?:throws\s+[\w.,\s]+)?\s*\{"
        )

        constructor_match = re.search(
            constructor_pattern,
            content
        )

        if constructor_match:
            parameters = constructor_match.group(1)

            parameter_types = re.findall(
                r"(?:final\s+)?([\w.]+)\s+\w+",
                parameters
            )

            for parameter_type in parameter_types:
                simple_name = parameter_type.split(".")[-1]

                dependency_fqn = imported_classes.get(
                    simple_name,
                    (
                        f"{package_match.group(1)}.{simple_name}"
                        if package_match
                        else None
                    ),
                )

                if dependency_fqn:
                    constructor_dependencies.append(
                        {"class": simple_name, "package": dependency_fqn}
                    )

        # Detect field injection using @Autowired
        field_dependencies = []

        field_pattern = (
            r"@Autowired\s+"
            r"(?:private|protected|public)?\s*"
            r"(?:final\s+)?([\w.]+)\s+(\w+)\s*;"
        )

        for match in re.finditer(field_pattern, content):
            dependency_type = match.group(1).split(".")[-1]

            dependency_fqn = imported_classes.get(
                dependency_type,
                (
                    f"{package_match.group(1)}.{dependency_type}"
                    if package_match
                    else None
                ),
            )

            if dependency_fqn:
                field_dependencies.append({
                "class": dependency_type,
                "package": dependency_fqn
    })

                # Detect setter injection using @Autowired
        setter_dependencies = []

        setter_pattern = (
            r"@Autowired\s+"
            r"(?:public|protected|private)?\s*"
            r"(?:final\s+)?[\w<>\[\].?,\s]+\s+"
            r"\w+\s*\(([^)]*)\)"
        )

        for match in re.finditer(setter_pattern, content):
            parameters = match.group(1)

            parameter_types = re.findall(r"(?:final\s+)?([\w.]+)\s+\w+", parameters)

            for parameter_type in parameter_types:
                dependency_type = parameter_type.split(".")[-1]

                dependency_fqn = imported_classes.get(
                    dependency_type,
                    (
                        f"{package_match.group(1)}.{dependency_type}"
                        if package_match
                        else None
                    ),
                )

                if dependency_fqn:
                    setter_dependencies.append(
                        {"class": dependency_type, "package": dependency_fqn}
                    )

        relative_path = file_path.relative_to(repo_path).as_posix()

        is_test = (
            "/test/" in f"/{relative_path}/"
            or relative_path.startswith("src/test/")
        )

        java_files.append(
            {
                "file": relative_path,
                "package": package_match.group(1) if package_match else None,
                "type": class_match.group(1),
                "name": class_match.group(2),
                "spring_roles": spring_roles,
                "endpoints": endpoints,
                "imports": imports,
                "is_test": is_test,
                "constructor_dependencies": constructor_dependencies,
                "field_dependencies": field_dependencies,
                "setter_dependencies": setter_dependencies,
                "extended_class": extended_class,
                "implemented_interfaces": implemented_interfaces,
                "extended_class_fqn": extended_class_fqn,
                "implemented_interface_details": implemented_interface_details,
                "field_relationships": field_relationships,
                "repository_entity": repository_entity,
            }
        )

    return java_files


def build_dependency_graph(java_files):
    nodes = []
    edges = {}

    # Create a lookup using production classes only
    class_lookup = {}

    for java_file in java_files:
        if java_file.get("is_test", False):
            continue

        package = java_file.get("package")
        name = java_file.get("name")

        if not package or not name:
            continue

        class_id = f"{package}.{name}"
        class_lookup[class_id] = java_file

        nodes.append(
            {
                "id": class_id,
                "name": name,
                "file": java_file["file"],
                "package": package,
                "type": java_file["type"],
                "spring_roles": java_file["spring_roles"],
                "endpoints": java_file.get("endpoints", []),
                "extended_class": java_file.get("extended_class"),
                "implemented_interfaces": java_file.get("implemented_interfaces", []),
                "implemented_interface_details": java_file.get(
                    "implemented_interface_details", []
                ),
            }
        )

    # Connect production classes through Java imports.
    # This captures dependencies on enums, interfaces and ordinary classes.
    for java_file in java_files:
        if java_file.get("is_test", False):
            continue

        package = java_file.get("package")
        name = java_file.get("name")

        if not package or not name:
            continue

        source_id = f"{package}.{name}"

        for imported_class in java_file.get("imports", []):
            target_id = imported_class

            # Ignore external libraries and unresolved imports.
            if target_id not in class_lookup:
                continue

            # Ignore self-imports.
            if source_id == target_id:
                continue

            edge_key = (source_id, target_id)

            if edge_key not in edges:
                edges[edge_key] = {
                    "source": source_id,
                    "target": target_id,
                    "injection_types": [],
                    "relationship_types": [],
                }

            if "import" not in edges[edge_key]["relationship_types"]:
                edges[edge_key]["relationship_types"].append("import")

        # Connect JPA entities through their annotated fields
    for java_file in java_files:
        if java_file.get("is_test", False):
            continue

        package = java_file.get("package")
        name = java_file.get("name")

        if not package or not name:
            continue

        source_id = f"{package}.{name}"

        for relationship in java_file.get("field_relationships", []):
            target_id = relationship["package"]

            if target_id not in class_lookup:
                continue

            edge_key = (source_id, target_id)

            if edge_key not in edges:
                edges[edge_key] = {
                    "source": source_id,
                    "target": target_id,
                    "injection_types": [],
                    "relationship_types": [],
                }

            relationship_type = f"entity_field:{relationship['annotation']}"

            if relationship_type not in edges[edge_key]["relationship_types"]:
                edges[edge_key]["relationship_types"].append(relationship_type)

    # Connect Spring Data repositories to their entity types
    for java_file in java_files:
        if java_file.get("is_test", False):
            continue

        package = java_file.get("package")
        name = java_file.get("name")

        if not package or not name:
            continue

        repository_entity = java_file.get("repository_entity")

        if not repository_entity or not repository_entity.get("package"):
            continue

        source_id = f"{package}.{name}"
        target_id = repository_entity["package"]

        if target_id not in class_lookup:
            continue

        edge_key = (source_id, target_id)

        if edge_key not in edges:
            edges[edge_key] = {
                "source": source_id,
                "target": target_id,
                "injection_types": [],
                "relationship_types": [],
            }

        if "repository_entity" not in edges[edge_key]["relationship_types"]:
            edges[edge_key]["relationship_types"].append("repository_entity")

    # Connect classes to interfaces implemented inside the repository
    for java_file in java_files:
        if java_file.get("is_test", False):
            continue

        package = java_file.get("package")
        name = java_file.get("name")

        if not package or not name:
            continue

        source_id = f"{package}.{name}"

        interface_details = java_file.get("implemented_interface_details", [])

        for interface in interface_details:
            target_id = interface["package"]

            # Ignore interfaces outside this repository
            if target_id not in class_lookup:
                continue

            edge_key = (source_id, target_id)

            if edge_key not in edges:
                edges[edge_key] = {
                    "source": source_id,
                    "target": target_id,
                    "injection_types": [],
                    "relationship_types": [],
                }

            if "implements" not in edges[edge_key]["relationship_types"]:
                edges[edge_key]["relationship_types"].append("implements")

            # Connect classes to parent classes inside the repository
    for java_file in java_files:
        if java_file.get("is_test", False):
            continue

        package = java_file.get("package")
        name = java_file.get("name")

        if not package or not name:
            continue

        source_id = f"{package}.{name}"
        parent_id = java_file.get("extended_class_fqn")

        # Ignore external parent classes
        if not parent_id or parent_id not in class_lookup:
            continue

        edge_key = (source_id, parent_id)

        if edge_key not in edges:
            edges[edge_key] = {
                "source": source_id,
                "target": parent_id,
                "injection_types": [],
                "relationship_types": [],
            }

        if "extends" not in edges[edge_key]["relationship_types"]:
            edges[edge_key]["relationship_types"].append("extends")

    return {"nodes": nodes, "edges": list(edges.values())}

SOURCE_EXTENSIONS = {
    ".java",
    ".py",
    ".js",
    ".jsx",
    ".ts",
    ".tsx",
    ".html",
    ".css",
    ".scss",
    ".sql",
    ".xml",
    ".yml",
    ".yaml",
    ".properties",
}

IGNORED_SOURCE_DIRECTORIES = {
    ".git",
    "node_modules",
    "__pycache__",
    ".venv",
    "venv",
    "target",
    "dist",
    "build",
}

SENSITIVE_FILE_NAMES = {
    ".env",
    ".env.local",
    ".env.production",
    "id_rsa",
    "id_ed25519",
    "credentials",
    "secrets.yml",
    "secrets.yaml",
}


def list_source_files(repo_path: Path) -> list[dict]:
    """Create an index of readable source files in a repository."""

    source_files = []

    for file_path in repo_path.rglob("*"):
        if not file_path.is_file():
            continue

        relative_path = file_path.relative_to(repo_path)

        if any(part in IGNORED_SOURCE_DIRECTORIES for part in relative_path.parts):
            continue

        if file_path.name.lower() in SENSITIVE_FILE_NAMES:
            continue

        if file_path.suffix.lower() not in SOURCE_EXTENSIONS:
            continue

        source_files.append(
            {"path": relative_path.as_posix(), "extension": file_path.suffix.lower()}
        )

        if len(source_files) >= 500:
            break

    return sorted(source_files, key=lambda item: item["path"])


def read_repository_source_files(repo_name: str, file_paths: list[str]) -> list[dict]:
    """Safely read selected source files from a cloned repository."""

    repo_path = (WORKSPACE / repo_name).resolve()

    if WORKSPACE not in repo_path.parents:
        raise ValueError("Invalid repository name.")

    if not repo_path.is_dir() or not (repo_path / ".git").is_dir():
        raise ValueError("Repository not found in workspace.")

    if len(file_paths) > 15:
        raise ValueError("A maximum of 15 source files can be read at once.")

    results = []
    total_characters = 0

    for raw_path in file_paths:
        relative_path = Path(raw_path)

        if relative_path.is_absolute() or ".." in relative_path.parts:
            raise ValueError("Invalid source file path.")

        file_path = (repo_path / relative_path).resolve()

        if not file_path.is_relative_to(repo_path):
            raise ValueError("Source file is outside the repository.")

        if not file_path.is_file():
            continue

        if file_path.name.lower() in SENSITIVE_FILE_NAMES:
            continue

        if file_path.suffix.lower() not in SOURCE_EXTENSIONS:
            continue

        if any(part in IGNORED_SOURCE_DIRECTORIES for part in relative_path.parts):
            continue

        try:
            content = file_path.read_text(encoding="utf-8")
        except (UnicodeDecodeError, OSError):
            continue

        content = content[:12000]

        remaining = 60000 - total_characters

        if remaining <= 0:
            break

        content = content[:remaining]
        total_characters += len(content)

        results.append({"path": relative_path.as_posix(), "content": content})

    return results


def get_experiment_workspace_path(repo_name: str, experiment_id: int) -> Path:
    """Resolve and validate an experiment Git worktree."""

    repo_name_path = Path(repo_name)

    if (
        not repo_name
        or repo_name_path.is_absolute()
        or len(repo_name_path.parts) != 1
        or repo_name in {".", ".."}
    ):
        raise ValueError("Invalid repository name.")

    if experiment_id <= 0:
        raise ValueError("Invalid experiment ID.")

    experiments_root = (WORKSPACE / "experiments" / repo_name).resolve()

    if not experiments_root.is_relative_to(WORKSPACE.resolve()):
        raise ValueError("Invalid experiment workspace.")

    workspace_path = (experiments_root / f"experiment-{experiment_id}").resolve()

    if not workspace_path.is_relative_to(experiments_root):
        raise ValueError("Invalid experiment workspace.")

    if not workspace_path.is_dir() or not (workspace_path / ".git").exists():
        raise ValueError("Experiment workspace not found.")

    return workspace_path


def read_experiment_source_file_exact(
    repo_name: str, experiment_id: int, raw_path: str
) -> str:
    """Read a complete source file from an experiment workspace."""

    repo_path = get_experiment_workspace_path(repo_name, experiment_id)

    if not isinstance(raw_path, str) or not raw_path:
        raise ValueError("Invalid source file path.")

    if "\\" in raw_path or ":" in raw_path or "\x00" in raw_path:
        raise ValueError("Invalid source file path.")

    relative_path = Path(raw_path)

    if relative_path.is_absolute() or ".." in relative_path.parts:
        raise ValueError("Invalid source file path.")

    if relative_path.suffix.lower() not in SOURCE_EXTENSIONS:
        raise ValueError("Unsupported source file extension.")

    if relative_path.name.lower() in SENSITIVE_FILE_NAMES:
        raise ValueError("Sensitive files cannot be read.")

    if any(part.lower() in IGNORED_SOURCE_DIRECTORIES for part in relative_path.parts):
        raise ValueError("Restricted directory.")

    current = repo_path

    for part in relative_path.parts:
        current = current / part

        if current.is_symlink():
            raise ValueError("Symbolic links are not allowed.")

    target = current.resolve()

    if not target.is_relative_to(repo_path):
        raise ValueError("Source file is outside the experiment workspace.")

    if not target.is_file():
        raise ValueError("Source file does not exist.")

    if target.stat().st_size > 2_000_000:
        raise ValueError("Source file exceeds the 2 MB limit.")

    return target.read_text(encoding="utf-8")


def read_experiment_source_files(
    repo_name: str, experiment_id: int, file_paths: list[str]
) -> list[dict]:
    """Safely read selected source files from an experiment workspace."""

    repo_path = get_experiment_workspace_path(repo_name, experiment_id)

    if len(file_paths) > 15:
        raise ValueError("A maximum of 15 source files can be read at once.")

    results = []
    total_characters = 0

    for raw_path in file_paths:
        if not isinstance(raw_path, str) or not raw_path:
            raise ValueError("Invalid source file path.")

        if "\\" in raw_path or ":" in raw_path or "\x00" in raw_path:
            raise ValueError("Invalid source file path.")

        relative_path = Path(raw_path)

        if relative_path.is_absolute() or ".." in relative_path.parts:
            raise ValueError("Invalid source file path.")

        if relative_path.name.lower() in SENSITIVE_FILE_NAMES:
            continue

        if relative_path.suffix.lower() not in SOURCE_EXTENSIONS:
            continue

        if any(
            part.lower() in IGNORED_SOURCE_DIRECTORIES for part in relative_path.parts
        ):
            continue

        current = repo_path

        for part in relative_path.parts:
            current = current / part

            if current.is_symlink():
                raise ValueError("Symbolic links are not allowed.")

        file_path = current.resolve()

        if not file_path.is_relative_to(repo_path):
            raise ValueError("Source file is outside the experiment workspace.")

        if not file_path.is_file():
            continue

        if file_path.stat().st_size > 2_000_000:
            raise ValueError("Source file exceeds the 2 MB limit.")

        try:
            content = file_path.read_text(encoding="utf-8")
        except (UnicodeDecodeError, OSError):
            continue

        content = content[:12000]

        remaining = 60000 - total_characters

        if remaining <= 0:
            break

        content = content[:remaining]
        total_characters += len(content)

        results.append({"path": relative_path.as_posix(), "content": content})

    return results


def read_agent_workspace_source_files(
    workspace_path: str,
    file_paths: list[str],
) -> list[dict]:
    """Safely read current source files from an isolated agent workspace."""

    workspace_root = (WORKSPACE / "agent-workspaces").resolve()

    agent_path = Path(workspace_path).resolve()

    if not agent_path.is_relative_to(workspace_root):
        raise ValueError("Invalid agent workspace path.")

    if agent_path == workspace_root or not agent_path.is_dir():
        raise ValueError("Agent workspace not found.")

    if len(file_paths) > 15:
        raise ValueError("A maximum of 15 source files can be read at once.")

    results = []
    total_characters = 0

    for raw_path in file_paths:
        if not isinstance(raw_path, str) or not raw_path:
            raise ValueError("Invalid source file path.")

        if "\\" in raw_path or ":" in raw_path or "\x00" in raw_path:
            raise ValueError("Invalid source file path.")

        relative_path = Path(raw_path)

        if relative_path.is_absolute() or ".." in relative_path.parts:
            raise ValueError("Invalid source file path.")

        if relative_path.suffix.lower() not in SOURCE_EXTENSIONS:
            continue

        if relative_path.name.lower() in SENSITIVE_FILE_NAMES:
            continue

        if any(
            part.lower() in IGNORED_SOURCE_DIRECTORIES for part in relative_path.parts
        ):
            continue

        current = agent_path

        for part in relative_path.parts:
            current = current / part

            if current.is_symlink():
                raise ValueError("Symbolic links are not allowed.")

        target = current.resolve()

        if not target.is_relative_to(agent_path):
            raise ValueError("Source file is outside the agent workspace.")

        if not target.is_file():
            continue

        if target.stat().st_size > 2_000_000:
            continue

        try:
            content = target.read_text(encoding="utf-8")
        except (UnicodeDecodeError, OSError):
            continue

        remaining = 60000 - total_characters

        if remaining <= 0:
            break

        content = content[: min(12000, remaining)]
        total_characters += len(content)

        results.append(
            {
                "path": relative_path.as_posix(),
                "content": content,
            }
        )

    return results


def read_repository_source_file_exact(repo_name: str, raw_path: str) -> str:
    """Read a complete source file for exact patch baseline verification."""

    repo_path = (WORKSPACE / repo_name).resolve()

    if not repo_path.is_relative_to(WORKSPACE):
        raise ValueError("Invalid repository name.")

    if not repo_path.is_dir():
        raise ValueError("Repository not found.")

    if not isinstance(raw_path, str) or not raw_path:
        raise ValueError("Invalid source file path.")

    if "\\" in raw_path or ":" in raw_path or "\x00" in raw_path:
        raise ValueError("Invalid source file path.")

    relative_path = Path(raw_path)

    if relative_path.is_absolute() or ".." in relative_path.parts:
        raise ValueError("Invalid source file path.")

    if relative_path.suffix.lower() not in SOURCE_EXTENSIONS:
        raise ValueError("Unsupported source file extension.")

    if relative_path.name.lower() in SENSITIVE_FILE_NAMES:
        raise ValueError("Sensitive files cannot be read.")

    if any(part.lower() in IGNORED_SOURCE_DIRECTORIES for part in relative_path.parts):
        raise ValueError("Restricted directory.")

    target = repo_path / relative_path

    current = repo_path

    for part in relative_path.parts:
        current = current / part

        if current.is_symlink():
            raise ValueError("Symbolic links are not allowed.")

    target = target.resolve()

    if not target.is_relative_to(repo_path):
        raise ValueError("Source file is outside the repository.")

    if not target.is_file():
        raise ValueError("Source file does not exist.")

    if target.stat().st_size > 2_000_000:
        raise ValueError("Source file exceeds the 2 MB limit.")

    return target.read_text(encoding="utf-8")


import shutil


def create_validation_snapshot(repo_name: str, experiment_id: int) -> dict:
    """Create a standalone source snapshot for Docker validation."""

    experiment_path = (
        WORKSPACE / "experiments" / repo_name / f"experiment-{experiment_id}"
    ).resolve()

    experiments_root = (WORKSPACE / "experiments").resolve()

    if not experiment_path.is_relative_to(experiments_root):
        raise ValueError("Invalid experiment path.")

    if not experiment_path.is_dir():
        raise ValueError("Experiment workspace not found.")

    validation_root = (WORKSPACE / "validation").resolve()
    validation_root.mkdir(parents=True, exist_ok=True)

    snapshot_path = (
        validation_root / repo_name / f"experiment-{experiment_id}"
    ).resolve()

    if not snapshot_path.is_relative_to(validation_root):
        raise ValueError("Invalid validation snapshot path.")

    if snapshot_path.exists():
        shutil.rmtree(snapshot_path)

    shutil.copytree(
        experiment_path,
        snapshot_path,
        ignore=shutil.ignore_patterns(
            ".git", "target", "node_modules", ".venv", "__pycache__", "dist", "build"
        ),
    )

    return {
        "experiment_id": experiment_id,
        "repository": repo_name,
        "snapshot_path": str(snapshot_path),
        "status": "READY",
    }


def create_agent_workspace(repo_name: str, experiment_id: int) -> dict:
    """Create a fresh isolated workspace for one autonomous agent run."""

    experiments_root = (WORKSPACE / "experiments").resolve()

    if (
        not repo_name
        or Path(repo_name).name != repo_name
        or repo_name in {".", ".."}
    ):
        raise ValueError("Invalid repository name.")

    experiment_path = (
        experiments_root / repo_name / f"experiment-{experiment_id}"
    ).resolve()

    if not experiment_path.is_relative_to(experiments_root):
        raise ValueError("Invalid experiment workspace path.")

    if not experiment_path.is_dir():
        raise ValueError("Experiment workspace not found.")

    for item in experiment_path.rglob("*"):
        if item.is_symlink():
            raise ValueError(
                f"Symbolic links are not allowed in experiment: {item}"
            )

    expected_branch = f"buildverse/experiment-{experiment_id}"
    experiment_repo = Repo(experiment_path)

    if experiment_repo.active_branch.name != expected_branch:
        raise ValueError("Experiment is not on its expected branch.")

    agent_root = (WORKSPACE / "agent-workspaces").resolve()

    workspace_path = (
        agent_root / repo_name / f"experiment-{experiment_id}" / uuid.uuid4().hex
    ).resolve()

    if not workspace_path.is_relative_to(agent_root):
        raise ValueError("Invalid agent workspace path.")

    workspace_path.parent.mkdir(parents=True, exist_ok=True)

    shutil.copytree(
        experiment_path,
        workspace_path,
        ignore=shutil.ignore_patterns(
            ".git",
            "target",
            "node_modules",
            ".venv",
            "__pycache__",
            "dist",
            "build",
        ),
    )

    return {
        "repository": repo_name,
        "experiment_id": experiment_id,
        "workspace_path": str(workspace_path),
        "status": "READY",
    }


def apply_agent_workspace_patches(workspace_path: str, patches: dict) -> dict:
    """Safely apply AI-generated patches inside an isolated agent workspace."""

    agent_root = (WORKSPACE / "agent-workspaces").resolve()
    workspace = Path(workspace_path).resolve()

    if not workspace.is_relative_to(agent_root) or workspace == agent_root:
        raise ValueError("Invalid agent workspace path.")

    if not workspace.is_dir():
        raise ValueError("Agent workspace not found.")

    changes = patches.get("changes")

    if not isinstance(changes, list) or not changes:
        raise ValueError("No patches supplied.")

    if len(changes) > 15:
        raise ValueError("Maximum 15 patches allowed.")

    allowed_extensions = {
        ".java",
        ".py",
        ".js",
        ".jsx",
        ".ts",
        ".tsx",
        ".html",
        ".css",
        ".scss",
        ".sql",
        ".xml",
        ".yml",
        ".yaml",
        ".properties",
    }

    restricted_names = {
        ".env",
        ".env.local",
        ".env.production",
        "id_rsa",
        "id_ed25519",
        "credentials",
        "secrets.yml",
        "secrets.yaml",
    }

    ignored_directories = {
        ".git",
        "node_modules",
        "__pycache__",
        ".venv",
        "venv",
        "target",
        "dist",
        "build",
    }

    validated = []
    seen_paths = set()

    # Validate every patch before writing anything.
    for change in changes:
        if not isinstance(change, dict):
            raise ValueError("Invalid patch entry.")

        raw_path = change.get("file")

        if (
            not isinstance(raw_path, str)
            or not raw_path
            or "\\" in raw_path
            or ":" in raw_path
            or "\x00" in raw_path
        ):
            raise ValueError("Invalid patch path.")

        relative_path = Path(raw_path)

        if (
            relative_path.is_absolute()
            or ".." in relative_path.parts
            or "." in relative_path.parts
            or not relative_path.parts
        ):
            raise ValueError("Unsafe patch path.")

        normalized = relative_path.as_posix()

        if normalized in seen_paths:
            raise ValueError("Duplicate patch path.")

        seen_paths.add(normalized)

        if (
            relative_path.name.lower() in restricted_names
            or any(part.lower() in ignored_directories for part in relative_path.parts)
            or relative_path.suffix.lower() not in allowed_extensions
        ):
            raise ValueError(f"Restricted file: {normalized}")

        current = workspace

        for part in relative_path.parts:
            current = current / part
            if current.is_symlink():
                raise ValueError(f"Symbolic links are not allowed: {normalized}")

        target = (workspace / relative_path).resolve()

        if not target.is_relative_to(workspace):
            raise ValueError("Patch targets outside agent workspace.")

        operation = change.get("operation")
        new_content = change.get("new_content")
        original_content = change.get("original_content")

        if not isinstance(new_content, str) or len(new_content) > 50000:
            raise ValueError("Invalid patch content.")

        if operation == "modify":
            if not isinstance(original_content, str):
                raise ValueError("Original baseline is missing.")

            if not target.is_file():
                raise ValueError(f"File to modify does not exist: {normalized}")

            current_content = target.read_text(encoding="utf-8")

            if current_content != original_content:
                raise ValueError(
                 f"BASELINE_CONFLICT: {normalized} "
                "has changed since patch generation."
            )

            previous_content = target.read_bytes()
        elif operation == "create":

            if original_content != "":
                raise ValueError("Invalid create-file baseline.")

            if target.exists():

                if target.is_file():
                    existing_content = target.read_text(encoding="utf-8")

                    if existing_content == new_content:
                        already_applied.append(normalized)
                        continue

                raise ValueError(f"File already exists: {normalized}")

            previous_content = None

        else:
            raise ValueError("Unsupported patch operation.")

        validated.append(
            {
                "path": target,
                "file": normalized,
                "operation": operation,
                "content": new_content.encode("utf-8"),
                "previous_content": previous_content,
            }
        )

    # Apply changes atomically and keep rollback data.
    applied = []

    try:
        for change in validated:
            target = change["path"]
            target.parent.mkdir(parents=True, exist_ok=True)

            if not target.parent.resolve().is_relative_to(workspace):
                raise ValueError("Invalid target directory.")

            temp_path = None

            try:
                with tempfile.NamedTemporaryFile(
                    mode="wb", dir=target.parent, delete=False
                ) as temp_file:
                    temp_path = Path(temp_file.name)
                    temp_file.write(change["content"])
                    temp_file.flush()
                    os.fsync(temp_file.fileno())

                os.replace(temp_path, target)
                applied.append(change)

            finally:
                if temp_path and temp_path.exists():
                    temp_path.unlink()

        return {
            "workspace_path": str(workspace),
            "applied_files": [
                {
                    "file": item["file"],
                    "operation": item["operation"],
                }
                for item in applied
            ],
            "total_files": len(applied),
            "status": "APPLIED",
        }

    except Exception as error:
        rollback_errors = []

        for change in reversed(applied):
            try:
                target = change["path"]
                previous = change["previous_content"]

                if previous is None:
                    target.unlink(missing_ok=True)
                else:
                    temp_path = None

                    try:
                        with tempfile.NamedTemporaryFile(
                            mode="wb", dir=target.parent, delete=False
                        ) as temp_file:
                            temp_path = Path(temp_file.name)
                            temp_file.write(previous)
                            temp_file.flush()
                            os.fsync(temp_file.fileno())

                        os.replace(temp_path, target)

                    finally:
                        if temp_path and temp_path.exists():
                            temp_path.unlink()

            except Exception as rollback_error:
                rollback_errors.append(str(rollback_error))

        if rollback_errors:
            raise RuntimeError(
                f"Patch application failed: {error}. "
                f"Rollback errors: {rollback_errors}"
            ) from error

        raise RuntimeError(
            f"Patch application failed. Changes rolled back: {error}"
        ) from error


def delete_experiment_workspace(repo_name: str, experiment_id: int) -> dict:
    """Safely remove an experiment Git worktree and its branch."""

    source_path = (WORKSPACE / repo_name).resolve()
    experiments_root = (WORKSPACE / "experiments" / repo_name).resolve()
    workspace_path = (experiments_root / f"experiment-{experiment_id}").resolve()

    if not source_path.is_relative_to(WORKSPACE):
        raise ValueError("Invalid repository name.")

    if not experiments_root.is_relative_to(WORKSPACE):
        raise ValueError("Invalid experiments directory.")

    if not workspace_path.is_relative_to(experiments_root):
        raise ValueError("Invalid experiment workspace.")

    if not source_path.is_dir() or not (source_path / ".git").exists():
        raise ValueError("Source repository not found.")

    source_repo = Repo(source_path)
    branch_name = f"buildverse/experiment-{experiment_id}"

    branch_exists = branch_name in [branch.name for branch in source_repo.branches]

    # Nothing remains to delete. Treat this as successful cleanup.
    if not workspace_path.exists() and not branch_exists:
        return {
            "experiment_id": experiment_id,
            "repository": repo_name,
            "status": "ALREADY_ABSENT",
        }

    # Remove the worktree if it exists.
    if workspace_path.exists():
        if workspace_path.is_symlink() or not workspace_path.is_dir():
            raise ValueError("Invalid experiment workspace path.")

        source_repo.git.worktree("remove", "--force", str(workspace_path))

    # Delete only this experiment's branch, if it exists.
    if branch_exists:
        worktree_list = source_repo.git.worktree("list", "--porcelain")

        if f"branch refs/heads/{branch_name}" in worktree_list:
            raise ValueError(
                "Experiment branch is still checked out in a Git worktree."
            )

        source_repo.git.branch("-D", branch_name)

    return {
        "experiment_id": experiment_id,
        "repository": repo_name,
        "status": "DELETED",
    }


import difflib


def get_experiment_diff(repo_name: str, experiment_id: int) -> dict:
    """Compare an experiment working tree against its original commit."""

    source_path = (WORKSPACE / repo_name).resolve()
    experiments_root = (WORKSPACE / "experiments" / repo_name).resolve()
    workspace_path = (experiments_root / f"experiment-{experiment_id}").resolve()

    if not source_path.is_relative_to(WORKSPACE):
        raise ValueError("Invalid repository name.")

    if not workspace_path.is_relative_to(experiments_root):
        raise ValueError("Invalid experiment workspace.")

    if not source_path.is_dir() or not (source_path / ".git").exists():
        raise ValueError("Source repository not found.")

    if not workspace_path.is_dir():
        raise ValueError("Experiment workspace not found.")

    experiment_repo = Repo(workspace_path)

    branch_name = f"buildverse/experiment-{experiment_id}"

    if experiment_repo.active_branch.name != branch_name:
        raise ValueError("Experiment is not on its expected branch.")

    base_commit = experiment_repo.head.commit

    name_status = experiment_repo.git.diff("--name-status", "HEAD", "--")

    files = []

    for line in name_status.splitlines():
        parts = line.split("\t")
        change_type = parts[0]

        old_path = parts[1]
        new_path = parts[-1]

        patch = experiment_repo.git.diff(
            "HEAD", "--no-ext-diff", "--unified=3", "--", new_path
        )

        files.append(
            {
                "path": new_path,
                "old_path": old_path,
                "new_path": new_path,
                "change_type": change_type,
                "is_new_file": change_type == "A",
                "is_deleted_file": change_type == "D",
                "is_renamed_file": change_type.startswith("R"),
                "diff": patch,
            }
        )

    for relative_path in experiment_repo.untracked_files:
        file_path = (workspace_path / relative_path).resolve()

        if not file_path.is_relative_to(workspace_path):
            continue

        if not file_path.is_file():
            continue

        try:
            new_content = file_path.read_text(encoding="utf-8")
        except UnicodeDecodeError:
            continue

        diff_lines = difflib.unified_diff(
            [],
            new_content.splitlines(keepends=True),
            fromfile="/dev/null",
            tofile=f"b/{relative_path}",
        )

        files.append(
            {
                "path": relative_path,
                "old_path": None,
                "new_path": relative_path,
                "change_type": "A",
                "is_new_file": True,
                "is_deleted_file": False,
                "is_renamed_file": False,
                "diff": "".join(diff_lines),
            }
        )

    return {
        "experiment_id": experiment_id,
        "repository": repo_name,
        "branch": branch_name,
        "base_commit": base_commit.hexsha,
        "total_changed_files": len(files),
        "files": files,
    }


def compare_experiment_workspaces(
    repo_name: str,
    first_experiment_id: int,
    second_experiment_id: int,
) -> dict:
    """Compare the actual working files of two experiments."""

    experiments_root = (WORKSPACE / "experiments" / repo_name).resolve()

    if not experiments_root.is_relative_to(WORKSPACE):
        raise ValueError("Invalid repository name.")

    first_path = (experiments_root / f"experiment-{first_experiment_id}").resolve()

    second_path = (experiments_root / f"experiment-{second_experiment_id}").resolve()

    for path in (first_path, second_path):
        if not path.is_relative_to(experiments_root):
            raise ValueError("Invalid experiment workspace.")

        if not path.is_dir():
            raise ValueError(f"Experiment workspace not found: {path.name}")

        experiment_repo = Repo(path)

        expected_branch = f"buildverse/{path.name}"

        if experiment_repo.active_branch.name != expected_branch:
            raise ValueError(f"{path.name} is not on its expected branch.")

    if first_experiment_id == second_experiment_id:
        raise ValueError("Select two different experiments.")

    ignored_directories = {
        ".git",
        "target",
        "node_modules",
        ".venv",
        "__pycache__",
        "dist",
        "build",
    }

    def read_workspace_files(workspace_path: Path) -> dict:
        file_contents = {}

        for file_path in workspace_path.rglob("*"):
            if not file_path.is_file():
                continue

            relative_path = file_path.relative_to(workspace_path)

            if any(part in ignored_directories for part in relative_path.parts):
                continue

            try:
                content = file_path.read_text(encoding="utf-8")
            except (UnicodeDecodeError, OSError):
                continue

            file_contents[relative_path.as_posix()] = content

        return file_contents

    first_files = read_workspace_files(first_path)
    second_files = read_workspace_files(second_path)

    all_paths = sorted(set(first_files) | set(second_files))

    changed_files = []

    for file_path in all_paths:
        first_content = first_files.get(file_path)
        second_content = second_files.get(file_path)

        if first_content == second_content:
            continue

        if first_content is None:
            change_type = "ADDED"
        elif second_content is None:
            change_type = "DELETED"
        else:
            change_type = "MODIFIED"

        diff_lines = difflib.unified_diff(
            (first_content or "").splitlines(keepends=True),
            (second_content or "").splitlines(keepends=True),
            fromfile=f"experiment-{first_experiment_id}/{file_path}",
            tofile=f"experiment-{second_experiment_id}/{file_path}",
        )

        changed_files.append(
            {
                "path": file_path,
                "change_type": change_type,
                "diff": "".join(diff_lines),
            }
        )

    return {
        "repository": repo_name,
        "first_experiment_id": first_experiment_id,
        "second_experiment_id": second_experiment_id,
        "first_branch": f"buildverse/experiment-{first_experiment_id}",
        "second_branch": f"buildverse/experiment-{second_experiment_id}",
        "total_changed_files": len(changed_files),
        "files": changed_files,
    }


def export_experiment_patch(repo_name: str, experiment_id: int) -> str:
    """Generate a Git-compatible patch for an experiment."""

    source_path = (WORKSPACE / repo_name).resolve()
    experiments_root = (WORKSPACE / "experiments" / repo_name).resolve()
    workspace_path = (experiments_root / f"experiment-{experiment_id}").resolve()

    if not source_path.is_relative_to(WORKSPACE):
        raise ValueError("Invalid repository name.")

    if not workspace_path.is_relative_to(experiments_root):
        raise ValueError("Invalid experiment workspace.")

    if not source_path.is_dir() or not (source_path / ".git").exists():
        raise ValueError("Source repository not found.")

    if not workspace_path.is_dir():
        raise ValueError("Experiment workspace not found.")

    experiment_repo = Repo(workspace_path)

    expected_branch = f"buildverse/experiment-{experiment_id}"

    if experiment_repo.active_branch.name != expected_branch:
        raise ValueError("Experiment is not on its expected branch.")

    base_commit = experiment_repo.head.commit

    # Generate patch for tracked modifications and deletions.
    tracked_patch = subprocess.run(
        [
            "git",
            "-C",
            str(workspace_path),
            "diff",
            "--no-ext-diff",
            "--binary",
            "--full-index",
            base_commit.hexsha,
            "--",
        ],
        capture_output=True,
        text=True,
        encoding="utf-8",
        check=True,
    ).stdout

    # Include untracked files as new-file patches.
    untracked_patches = []

    for relative_path in experiment_repo.untracked_files:
        file_path = (workspace_path / relative_path).resolve()

        if not file_path.is_relative_to(workspace_path):
            continue

        if not file_path.is_file():
            continue

        result = subprocess.run(
            [
                "git",
                "diff",
                "--no-index",
                "--binary",
                "--",
                "/dev/null",
                relative_path.replace("\\", "/"),
            ],
            cwd=str(workspace_path),
            capture_output=True,
            text=True,
            encoding="utf-8",
        )

        # git diff --no-index returns 1 when differences exist.
        if result.returncode not in (0, 1):
            raise RuntimeError("Unable to generate patch for a new file.")

        untracked_patches.append(result.stdout)

    patch = tracked_patch + "".join(untracked_patches)

    if not patch.strip():
        raise ValueError("This experiment has no changes to export.")

    return patch
