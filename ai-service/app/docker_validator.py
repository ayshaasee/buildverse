from pathlib import Path
import shutil
import uuid
import time
import subprocess
import xml.etree.ElementTree as ET
import httpx
from datetime import datetime
from app.repository_inspector import WORKSPACE

VALIDATION_ROOT = (WORKSPACE / "validation").resolve()
RUNS_ROOT = (WORKSPACE / "validation-runs").resolve()
AGENT_WORKSPACES_ROOT = (WORKSPACE / "agent-workspaces").resolve()


def prepare_validation_workspace(repo_name: str, experiment_id: int) -> Path:
    """
    Create a fresh, isolated copy of an experiment's
    validation snapshot for one validation run.
    """

    snapshot_path = (
        VALIDATION_ROOT / repo_name / f"experiment-{experiment_id}"
    ).resolve()

    if not snapshot_path.is_relative_to(VALIDATION_ROOT):
        raise ValueError("Invalid validation snapshot path.")

    if not snapshot_path.is_dir():
        raise ValueError("Validation snapshot not found.")

    run_id = uuid.uuid4().hex

    run_path = (
        RUNS_ROOT / repo_name / f"experiment-{experiment_id}" / run_id
    ).resolve()

    if not run_path.is_relative_to(RUNS_ROOT):
        raise ValueError("Invalid validation run path.")

    run_path.parent.mkdir(parents=True, exist_ok=True)

    shutil.copytree(
        snapshot_path,
        run_path,
        ignore=shutil.ignore_patterns(
            ".git", "target", "node_modules", ".venv", "__pycache__", "dist", "build"
        ),
    )

    return run_path


def prepare_agent_validation_workspace(agent_workspace_path: str) -> Path:
    """Create a fresh validation copy of an isolated agent workspace."""

    source_path = Path(agent_workspace_path).resolve()

    if not source_path.is_relative_to(AGENT_WORKSPACES_ROOT):
        raise ValueError("Invalid agent workspace path.")

    if source_path == AGENT_WORKSPACES_ROOT or not source_path.is_dir():
        raise ValueError("Agent workspace not found.")

    for item in source_path.rglob("*"):
        if item.is_symlink():
            raise ValueError(
                f"Symbolic links are not allowed in agent workspace: {item}"
            )

    validation_root = (WORKSPACE / "agent-validation-runs").resolve()

    run_path = (validation_root / uuid.uuid4().hex).resolve()

    if not run_path.is_relative_to(validation_root):
        raise ValueError("Invalid agent validation path.")

    validation_root.mkdir(parents=True, exist_ok=True)

    shutil.copytree(
        source_path,
        run_path,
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

    return run_path


def parse_surefire_reports(run_path: Path) -> dict:
    """Collect test statistics and detailed failure information."""

    reports_dir = run_path / "target" / "surefire-reports"

    if not reports_dir.is_dir():
        raise ValueError("Maven Surefire reports not found.")

    report_files = list(reports_dir.glob("TEST-*.xml"))

    if not report_files:
        raise ValueError("No Maven test reports were generated.")

    total_tests = 0
    failures = 0
    errors = 0
    skipped = 0
    test_failure_details = []

    for report_file in report_files:
        root = ET.parse(report_file).getroot()

        total_tests += int(root.attrib.get("tests", 0))
        failures += int(root.attrib.get("failures", 0))
        errors += int(root.attrib.get("errors", 0))
        skipped += int(root.attrib.get("skipped", 0))

        for testcase in root.findall(".//testcase"):
            class_name = testcase.attrib.get("classname", "Unknown")
            test_name = testcase.attrib.get("name", "Unknown")

            for failure in testcase.findall("failure") + testcase.findall("error"):
                failure_type = "ERROR" if failure.tag == "error" else "FAILURE"

                message = failure.attrib.get("message", "")
                details = (failure.text or "").strip()

                test_failure_details.append(
                    {
                        "className": class_name,
                        "testName": test_name,
                        "type": failure_type,
                        "message": message[:1000],
                        "details": details[:3000],
                    }
                )

    return {
        "testClasses": len(report_files),
        "totalTests": total_tests,
        "failures": failures,
        "errors": errors,
        "skipped": skipped,
        "testFailureDetails": test_failure_details,
    }


def execute_validation_container(run_path: Path, timeout_seconds: int = 1200) -> dict:
    """Execute Maven tests inside Docker with a reliable timeout."""

    run_path = Path(run_path).resolve()

    allowed_roots = [
        RUNS_ROOT.resolve(),
        (WORKSPACE / "agent-validation-runs").resolve(),
    ]

    is_allowed = any(
        run_path != root and run_path.is_relative_to(root) for root in allowed_roots
    )

    if not is_allowed:
        raise ValueError("Invalid validation run workspace path.")

    if not run_path.is_dir():
        raise ValueError("Validation run workspace not found.")

    command = [
        "docker",
        "run",
        "--rm",
        "--memory",
        "2g",
        "--cpus",
        "2",
        "--pids-limit",
        "256",
        "--mount",
        f"type=bind,source={run_path},target=/workspace",
        "--mount",
        f"type=bind,source={(WORKSPACE / '.maven-cache').resolve()},target=/home/validator/.m2",
        "buildverse-validator",
        "bash",
        "-c",
        "mvn -B -Dmaven.gitcommitid.skip=true test",
    ]

    try:
        process = subprocess.Popen(
            command,
            stdout=subprocess.PIPE,
            stderr=subprocess.STDOUT,
            text=True,
        )

        try:
            output, _ = process.communicate(timeout=timeout_seconds)

            print(output or "", end="", flush=True)

            return {
                "exit_code": process.returncode,
                "stdout": output or "",
                "stderr": "",
                "timed_out": False,
            }

        except subprocess.TimeoutExpired:
            process.kill()
            output, _ = process.communicate()

            output = output or ""
            print(output, end="", flush=True)

            return {
                "exit_code": None,
                "stdout": output,
                "stderr": "Docker validation timed out.",
                "timed_out": True,
            }

    except FileNotFoundError:
        raise RuntimeError("Docker CLI was not found.")


def run_validation(run_path: Path) -> dict:
    """Execute Docker validation and collect Maven test results."""

    started = time.perf_counter()
    started_at = datetime.now()

    result = {
        "status": "ERROR",
        "totalTests": 0,
        "failures": 0,
        "errors": 0,
        "skipped": 0,
        "durationMillis": 0,
        "buildOutput": None,
        "failureDetails": None,
        "startedAt": started_at.isoformat(),
        "completedAt": None,
        "testFailureDetails": [],
    }

    try:
        # Step 1: Execute Maven inside Docker
        execution = execute_validation_container(run_path)
        result["buildOutput"] = execution.get("stdout", "")

        # Step 2: Handle timeout
        if execution["timed_out"]:
            result["failureDetails"] = "Docker validation timed out."
            return result

        exit_code = execution["exit_code"]

        # Step 3: Read Maven test reports
        try:
            reports = parse_surefire_reports(run_path)

            result["totalTests"] = reports["totalTests"]
            result["failures"] = reports["failures"]
            result["errors"] = reports["errors"]
            result["skipped"] = reports["skipped"]
            result["testFailureDetails"] = reports["testFailureDetails"]

        except (ValueError, ET.ParseError, OSError) as exc:
            result["failureDetails"] = f"Could not read Maven test reports: {exc}"
            return result

        # Step 4: Determine validation status
        if result["failures"] > 0 or result["errors"] > 0:
            result["status"] = "FAILED"

        elif exit_code == 0:
            result["status"] = "PASSED"

        else:
            result["status"] = "ERROR"
            result["failureDetails"] = f"Maven exited with code {exit_code}."

        return result

    except Exception as exc:
        result["status"] = "ERROR"
        result["failureDetails"] = str(exc)
        return result

    finally:
        result["durationMillis"] = int((time.perf_counter() - started) * 1000)
        result["completedAt"] = datetime.now().isoformat()


async def save_validation_result(
    project_id: int, experiment_id: int, result: dict
) -> dict:
    """Send Docker validation results to the Spring Boot backend."""

    url = (
        f"http://localhost:8080/api/projects/{project_id}"
        f"/experiments/{experiment_id}/validations"
    )

    payload = {
        "status": result["status"],
        "totalTests": result["totalTests"],
        "failures": result["failures"],
        "errors": result["errors"],
        "skipped": result["skipped"],
        "durationMillis": result["durationMillis"],
        "buildOutput": result.get("buildOutput"),
        "failureDetails": result.get("failureDetails"),
        "startedAt": result.get("startedAt"),
        "completedAt": result.get("completedAt"),
    }

    
    async with httpx.AsyncClient(timeout=30.0) as client:
        response = await client.post(url, json=payload)
        response.raise_for_status()
        return response.json()
