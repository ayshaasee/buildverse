import os
import json
import time

from dotenv import load_dotenv
from google import genai
from google.genai import types
from .repository_inspector import (
    read_repository_source_files,
    read_repository_source_file_exact,
    read_agent_workspace_source_files,
    read_experiment_source_files,
    read_experiment_source_file_exact,
)

import difflib

# --------------------------------------------------
# Configuration
# --------------------------------------------------

load_dotenv()

API_KEY = os.getenv("GEMINI_API_KEY")

if not API_KEY:
    raise RuntimeError("GEMINI_API_KEY is missing. Check your ai-service/.env file.")

client = genai.Client(api_key=API_KEY, http_options=types.HttpOptions(timeout=120_000))

# Try lighter models first.
MODELS = [
    "gemini-3.5-flash-lite",
    "gemini-3.5-flash",
    "gemini-3.6-flash",
    "gemini-3.7-flash",
    "gemini-3.8-flash",
]

MAX_RETRIES = 2
RETRYABLE_ERRORS = (
    "500",
    "502",
    "503",
    "504",
    "UNAVAILABLE",
    "DEADLINE_EXCEEDED",
)


# --------------------------------------------------
# Error handling
# --------------------------------------------------


def is_retryable_error(error: Exception) -> bool:
    error_message = str(error).upper()

    return any(code in error_message for code in RETRYABLE_ERRORS)


# --------------------------------------------------
# Prepare repository information
# --------------------------------------------------


def prepare_repository_context(repository_data: dict) -> dict:

    graph = repository_data.get("dependency_graph") or {}

    if isinstance(graph, dict):
        graph = {
            **graph,
            "nodes": (graph.get("nodes") or [])[:100],
            "edges": (graph.get("edges") or [])[:150],
        }

    elif isinstance(graph, list):
        graph = graph[:150]

    java_classes = []

    for item in repository_data.get("java_analysis", []):

        if item.get("is_test", False):
            continue

        java_classes.append(
            {
                "name": item.get("name"),
                "package": item.get("package"),
                "role": item.get("spring_roles", []),
                "endpoints": item.get("endpoints", []),
                "dependencies": item.get("constructor_dependencies", []),
            }
        )

    return {
        "repository": repository_data.get("repository"),
        "total_files": repository_data.get("total_files"),
        "file_types": repository_data.get("file_types"),
        "directories": (repository_data.get("directories") or [])[:50],
        "technologies": repository_data.get("technologies"),
        "important_files": (repository_data.get("important_files") or [])[:30],
        "java_classes": java_classes[:60],
        "dependency_graph": graph,
    }


# --------------------------------------------------
# Generate AI repository summary
# --------------------------------------------------


def generate_repository_summary(repository_data: dict) -> dict:

    context = prepare_repository_context(repository_data)

    prompt = f"""
You are Buildverse, an expert software architecture assistant.

Analyze the supplied repository information.

IMPORTANT RULES:
- Use ONLY the supplied information.
- Never invent technologies, features or business logic.
- Do not assume functionality that is not shown.
- Clearly mention when information is insufficient.
- Keep the explanation useful for software developers.

Return valid JSON with exactly these fields:

{{
    "project_overview": "string",
    "technologies": [
        {{
            "name": "string",
            "purpose": "string"
        }}
    ],
    "modules": [
        {{
            "name": "string",
            "responsibility": "string"
        }}
    ],
    "architecture": "string",
    "important_dependencies": [
        {{
            "source": "string",
            "target": "string",
            "relationship": "string"
        }}
    ],
    "observations": [
        "string"
    ]
}}

Repository information:

{json.dumps(context, separators=(",", ":"), default=str)}
"""

    print(f"Repository summary prompt prepared: " f"{len(prompt)} characters")

    last_error = None

    # Try each available model.
    for model_name in MODELS:

        print(f"\nTrying Gemini model: {model_name}")

        for attempt in range(1, MAX_RETRIES + 1):

            try:
                print(f"Attempt {attempt}/{MAX_RETRIES}")

                response = client.models.generate_content(
                    model=model_name,
                    contents=prompt,
                    config=types.GenerateContentConfig(
                        response_mime_type="application/json",
                        temperature=0.2,
                    ),
                )

                if not response.text:
                    raise RuntimeError("Gemini returned an empty response.")

                result = json.loads(response.text)

                required_fields = [
                    "project_overview",
                    "technologies",
                    "modules",
                    "architecture",
                    "important_dependencies",
                    "observations",
                ]

                missing_fields = [
                    field for field in required_fields if field not in result
                ]

                if missing_fields:
                    raise ValueError(
                        "Gemini response is missing fields: "
                        + ", ".join(missing_fields)
                    )

                print(
                    f"Repository summary generated " f"successfully using {model_name}"
                )

                return result

            except Exception as error:

                last_error = error

                print(f"Model {model_name} failed: " f"{type(error).__name__}: {error}")

                if not is_retryable_error(error):
                    raise RuntimeError(
                        f"Gemini request failed with a " f"non-retryable error: {error}"
                    ) from error

                if attempt < MAX_RETRIES:

                    if "429" in str(error) or "RESOURCE_EXHAUSTED" in str(error).upper():
                        wait_time = 60
                    else:
                        wait_time = 2**attempt

                    print(
                        f"Temporary API issue. "
                        f"Retrying in {wait_time} seconds..."
                    )

                    time.sleep(wait_time)

        print(f"Moving to the next model after " f"{model_name} failed.")

    raise RuntimeError(
        "All configured Gemini models failed. "
        "The Gemini API may be temporarily unavailable. "
        f"Last error: {last_error}"
    )


import re


def select_relevant_source_files(
    repository_data: dict, feature_request: str, max_files: int = 10
) -> list[str]:
    """Rank source files using both filenames and actual source content."""

    source_index = repository_data.get("source_file_index", [])
    java_classes = repository_data.get("java_analysis", [])

    if not source_index:
        return []

    stop_words = {
        "the",
        "and",
        "for",
        "with",
        "that",
        "this",
        "from",
        "into",
        "allow",
        "users",
        "user",
        "create",
        "build",
        "implement",
        "feature",
        "existing",
        "system",
    }

    keywords = {
        word.lower()
        for word in re.findall(r"[a-zA-Z]{3,}", feature_request)
        if word.lower() not in stop_words
    }

    class_roles = {
        item.get("file", ""): item.get("spring_roles", [])
        for item in java_classes
        if not item.get("is_test", False)
    }

    # First, shortlist files using paths and architecture roles.
    candidates = []

    for item in source_index:
        file_path = item.get("path", "")

        if file_path.startswith("src/test/"):
            continue

        path_words = {word.lower() for word in re.findall(r"[a-zA-Z]{3,}", file_path)}

        path_score = len(keywords.intersection(path_words))

        roles = class_roles.get(file_path, [])

        if "Controller" in roles or "Service" in roles:
            path_score += 3
        elif "Repository" in roles or "Entity" in roles:
            path_score += 2

        candidates.append((path_score, file_path))

    candidates.sort(key=lambda item: (-item[0], item[1]))

    # Expand shortlisted Java files using the dependency graph
    graph = repository_data.get("dependency_graph") or {}
    edges = graph.get("edges", [])

    class_to_file = {
        f"{item.get('package')}.{item.get('name')}": item.get("file")
        for item in java_classes
        if item.get("package")
        and item.get("name")
        and item.get("file")
        and not item.get("is_test", False)
    }

    file_to_class = {
        file_path: class_id for class_id, file_path in class_to_file.items()
    }

    adjacency = {}

    for edge in edges:
        source = edge.get("source")
        target = edge.get("target")

        if source and target:
            adjacency.setdefault(source, set()).add(target)
            adjacency.setdefault(target, set()).add(source)

    seed_files = [
        file_path
        for score, file_path in candidates[:8]
        if score > 0 and file_path in file_to_class
    ]

    related_files = set()

    for file_path in seed_files:
        class_id = file_to_class[file_path]

        for related_class in adjacency.get(class_id, set()):
            related_file = class_to_file.get(related_class)

            if related_file:
                related_files.add(related_file)

    existing_paths = {path for _, path in candidates}

    for related_file in related_files:
        if related_file not in existing_paths:
            candidates.append((0, related_file))

    candidates.sort(key=lambda item: (-item[0], item[1]))

    shortlist = [file_path for _, file_path in candidates[:60]]

    # Read shortlisted files in batches.
    file_contents = []

    for start in range(0, len(shortlist), 15):
        batch = shortlist[start : start + 15]

        file_contents.extend(
            read_repository_source_files(repository_data.get("repository", ""), batch)
        )

    # Rank files using actual source-code content.
    ranked_files = []

    for source_file in file_contents:
        path = source_file["path"]
        content = source_file["content"].lower()

        path_score = next(
            (score for score, candidate_path in candidates if candidate_path == path), 0
        )

        content_score = sum(min(content.count(keyword), 5) for keyword in keywords)

        final_score = path_score + content_score

        if path in related_files:
            final_score += 4

        ranked_files.append((final_score, path))

    ranked_files.sort(key=lambda item: (-item[0], item[1]))

    selected = [path for score, path in ranked_files[:max_files] if score > 0]

    print(
        f"Semantic selection: inspected {len(file_contents)} files; "
        f"selected {len(selected)} relevant files."
    )

    return selected


def verify_change_plan_files(plan: dict, repository_data: dict) -> dict:
    """Verify planned files and identify connected files for review."""

    source_index = repository_data.get("source_file_index", [])
    existing_files = {item["path"] for item in source_index if item.get("path")}

    # Verify files proposed for modification.
    for item in plan.get("files_to_modify", []):
        if not isinstance(item, dict):
            continue

        file_path = item.get("file", "")
        verified = file_path in existing_files

        item["verified_existing"] = verified
        item["verification_note"] = (
            "Verified: file exists in repository."
            if verified
            else "Unverified: file was not found in repository index."
        )

    # Verify proposed new files.
    for item in plan.get("files_to_create", []):
        if not isinstance(item, dict):
            continue

        file_path = item.get("file", "")
        already_exists = file_path in existing_files

        item["already_exists"] = already_exists
        item["verification_note"] = (
            "Warning: this file already exists."
            if already_exists
            else "Verified: file does not exist in repository index."
        )

    # Find connected files using the dependency graph.
    graph = repository_data.get("dependency_graph") or {}
    nodes = graph.get("nodes", [])
    edges = graph.get("edges", [])

    node_to_file = {
        node["id"]: node["file"]
        for node in nodes
        if node.get("id") and node.get("file")
    }

    file_to_node = {file_path: node_id for node_id, file_path in node_to_file.items()}

    adjacency = {}

    for edge in edges:
        source = edge.get("source")
        target = edge.get("target")

        if source and target:
            adjacency.setdefault(source, set()).add(target)
            adjacency.setdefault(target, set()).add(source)

    planned_files = {
        item.get("file")
        for item in plan.get("files_to_modify", [])
        if isinstance(item, dict)
    }

    related_files = {}

    for file_path in planned_files:
        node_id = file_to_node.get(file_path)

        if not node_id:
            continue

        for related_node in adjacency.get(node_id, set()):
            related_file = node_to_file.get(related_node)

            if (
                related_file
                and related_file in existing_files
                and related_file not in planned_files
            ):
                related_files[related_file] = related_node

    plan["related_files_to_review"] = [
        {
            "file": file_path,
            "reason": "Connected to a planned file through the repository dependency graph.",
        }
        for file_path in sorted(related_files)
    ]

    plan["dependency_review"] = {
        "checked": True,
        "related_files_found": len(related_files),
        "message": (
            "Review connected files to confirm the implementation plan "
            "covers all affected dependencies."
        ),
    }

    return plan


# --------------------------------------------------
# Generate AI implementation plan
# --------------------------------------------------


def generate_change_plan(repository_data: dict, feature_request: str) -> dict:

    if not feature_request or not feature_request.strip():
        raise ValueError("Feature request cannot be empty.")

    if len(feature_request) > 3000:
        raise ValueError("Feature request is too long. Maximum 3000 characters.")

    context = prepare_repository_context(repository_data)

    # Select and read actual source files.
    selected_files = select_relevant_source_files(repository_data, feature_request)

    source_code = read_repository_source_files(
        repository_data.get("repository", ""), selected_files
    )

    context["source_code"] = source_code

    print(f"Selected {len(source_code)} source files " "for change planning.")

    prompt = f"""
You are Buildverse, an expert software architect and senior developer.

Create an implementation plan for a requested feature in an existing
software repository.

FEATURE REQUEST:
{feature_request}

EXISTING REPOSITORY INFORMATION:
{json.dumps(context, separators=(",", ":"), default=str)}

IMPORTANT RULES:

1. Analyze the actual source code provided before proposing changes.
2. Use only the supplied repository information and source code.
3. Never invent existing files, classes, methods or technologies.
4. File paths listed under source_code are verified existing files.
5. Only use verified existing paths in files_to_modify.
6. New files may be proposed under files_to_create.
7. Explain why each selected file needs modification.
8. If the supplied source code is insufficient, state that clearly.
9. Avoid unrelated changes.
10. Do not generate or modify source code.
11. Include practical testing recommendations.
12. Identify implementation risks.
13. Distinguish verified facts from assumptions.
14. Do not claim that a file contains a method or feature unless
    its supplied source code supports that claim.

Return valid JSON with exactly these fields:

{{
    "feature_title": "Short title for the requested feature",
    "feature_understanding": "Explain what the developer wants to build",
    "affected_modules": [
        {{
            "name": "Module name",
            "reason": "Why this module needs changes"
        }}
    ],
    "files_to_modify": [
        {{
            "file": "Verified existing file path",
            "reason": "Why this file needs modification"
        }}
    ],
    "files_to_create": [
        {{
            "file": "Proposed new file path",
            "purpose": "Purpose of the new file"
        }}
    ],
    "implementation_steps": [
        "A clear implementation step"
    ],
    "testing_strategy": [
        "A recommended test"
    ],
    "potential_risks": [
        "A possible implementation risk"
    ],
    "assumptions": [
        "Information that needs confirmation"
    ]
}}

Return only valid JSON.
"""

    print(f"Change planning prompt prepared: {len(prompt)} characters")

    last_error = None

    for model_name in MODELS:

        print(f"\nGenerating change plan using {model_name}")

        for attempt in range(1, MAX_RETRIES + 1):

            try:
                print(f"Attempt {attempt}/{MAX_RETRIES}")

                response = client.models.generate_content(
                    model=model_name,
                    contents=prompt,
                    config=types.GenerateContentConfig(
                        response_mime_type="application/json",
                        temperature=0.2,
                    ),
                )

                if not response.text:
                    raise RuntimeError("Gemini returned an empty change plan.")

                result = json.loads(response.text)

                required_fields = [
                    "feature_title",
                    "feature_understanding",
                    "affected_modules",
                    "files_to_modify",
                    "files_to_create",
                    "implementation_steps",
                    "testing_strategy",
                    "potential_risks",
                    "assumptions",
                ]

                missing_fields = [
                    field for field in required_fields if field not in result
                ]

                if missing_fields:
                    raise ValueError(
                        "Change plan is missing fields: " + ", ".join(missing_fields)
                    )

                print(f"Change plan generated successfully " f"using {model_name}")

                verified_result = verify_change_plan_files(result, repository_data)

                return verified_result

            except Exception as error:

                last_error = error

                print(f"Model {model_name} failed: " f"{type(error).__name__}: {error}")

                if not is_retryable_error(error):
                    raise

                if attempt < MAX_RETRIES:
                    wait_time = 2**attempt

                    print(
                        f"Temporary API issue. " f"Retrying in {wait_time} seconds..."
                    )

                    time.sleep(wait_time)

        print(f"Trying the next model after {model_name} failed.")

    if last_error:
        raise last_error

    raise RuntimeError("Unable to generate a change plan.")


def validate_generated_patch_response(
    result: dict,
    files_to_modify: list,
    files_to_create: list,
) -> dict:

    if not isinstance(result, dict):
        raise ValueError("Patch response must be a dictionary.")

    changes = result.get("changes")
    notes = result.get("notes")

    if not isinstance(changes, list) or not changes:
        raise ValueError("Patch response must contain at least one change.")

    if not isinstance(notes, list):
        raise ValueError("Patch notes must be a list.")

    allowed_modify = set(files_to_modify)
    allowed_create = set(files_to_create)
    allowed_files = allowed_modify | allowed_create

    seen_files = set()

    for change in changes:
        if not isinstance(change, dict):
            raise ValueError("Invalid change entry.")

        file_path = change.get("file")
        operation = change.get("operation")
        summary = change.get("summary")
        new_content = change.get("new_content")

        if not isinstance(file_path, str) or not file_path.strip():
            raise ValueError("Missing or invalid file path.")

        if file_path not in allowed_files:
            raise ValueError(f"AI proposed an unapproved file: {file_path}")

        if file_path in seen_files:
            raise ValueError(f"Duplicate patch entry: {file_path}")

        seen_files.add(file_path)

        expected_operation = "modify" if file_path in allowed_modify else "create"

        if operation != expected_operation:
            raise ValueError(f"Invalid operation for file: {file_path}")

        if not isinstance(summary, str) or not summary.strip():
            raise ValueError(f"Missing change summary: {file_path}")

        if not isinstance(new_content, str) or not new_content.strip():
            raise ValueError(f"Missing complete file content: {file_path}")

    return result


def generate_code_patches(
    repository_data: dict,
    change_plan: dict,
    feature_request: str,
    experiment_id: int | None = None,
) -> dict:

    if not change_plan:
        raise ValueError("A change plan is required.")

    source_index = repository_data.get("source_file_index", [])

    existing_files = {item["path"] for item in source_index if item.get("path")}

    files_to_modify = [
        item["file"]
        for item in change_plan.get("files_to_modify", [])
        if isinstance(item, dict)
        and item.get("verified_existing") is True
        and item.get("file") in existing_files
    ]

    files_to_create = [
        item["file"]
        for item in change_plan.get("files_to_create", [])
        if isinstance(item, dict)
        and item.get("already_exists") is False
        and item.get("file")
        and item["file"] not in existing_files
    ]

    if not files_to_modify and not files_to_create:
        raise ValueError("No verified files are available for patch generation.")

    repo_name = repository_data.get("repository", "")

    if experiment_id is not None:
        baseline_contents = {
            file_path: read_experiment_source_file_exact(
                repo_name, experiment_id, file_path
            )
            for file_path in files_to_modify
        }

        source_code = read_experiment_source_files(
            repo_name, experiment_id, files_to_modify
        )
    else:
        baseline_contents = {
            file_path: read_repository_source_file_exact(
                repo_name, file_path
            )
            for file_path in files_to_modify
        }

        source_code = read_repository_source_files(
            repo_name, files_to_modify
        )

    source_code = read_repository_source_files(repo_name, files_to_modify)

    source_code = read_repository_source_files(
        repository_data.get("repository", ""), files_to_modify
    )

    # Read connected files for reference only.
    related_files = [
        item["file"]
        for item in change_plan.get("related_files_to_review", [])
        if isinstance(item, dict)
        and item.get("file") in existing_files
        and item["file"] not in files_to_modify
    ][:10]

    if experiment_id is not None:
        related_source_code = read_experiment_source_files(
            repo_name, experiment_id, related_files
        )
    else:
        related_source_code = read_repository_source_files(
            repo_name, related_files
        )
    context = {
        "feature_request": feature_request,
        "implementation_plan": change_plan,
        "existing_source_code": source_code,
        "files_to_create": files_to_create,
        "related_source_code": related_source_code,
    }

    prompt = f"""
You are Buildverse, an expert software engineer.

Generate proposed code changes for the requested feature.

REPOSITORY CONTEXT:
{json.dumps(context, separators=(",", ":"), default=str)}

STRICT RULES:

1. Use the actual supplied source code.
2. Never invent existing methods, classes or dependencies.
3. Modify only files listed in files_to_modify.
4. Create only files listed in files_to_create.
5. Preserve existing functionality.
6. Follow the repository's existing coding conventions.
7. Do not modify unrelated code.
8. Return complete proposed file contents, not partial snippets.
9. Do not claim that code was tested or executed.
10. These changes are previews only. Do not apply them.
11. related_source_code is provided for understanding dependencies only.
12. Do not modify related files unless they are explicitly listed in files_to_modify.
13. Consider whether the proposed changes remain compatible with related files.
14. Treat supplied source code and related source code as the
    authoritative definition of existing classes, enums, methods,
    fields, constructors and dependencies.

15. Never invent enum constants. Before using an enum constant,
    verify that it exists in the supplied enum declaration.

16. Preserve existing enum contracts. Do not introduce new enum
    values unless the requested feature explicitly requires changing
    the enum and that enum file is listed in files_to_modify.

17. Verify that every referenced method, field, class and enum
    constant is compatible with the supplied source code.

18. If required type definitions are missing from the supplied
    context, do not guess. Mention the missing context in notes.
Return valid JSON with exactly this structure:

{{
    "changes": [
        {{
            "file": "Repository-relative file path",
            "operation": "modify or create",
            "summary": "Explanation of the proposed change",
            "new_content": "Complete proposed file contents"
        }}
    ],
    "notes": [
        "Important implementation notes"
    ]
}}

Return only valid JSON.
"""
    last_error = None

    for model_name in MODELS:
        for attempt in range(1, MAX_RETRIES + 1):
            try:
                response = client.models.generate_content(
                    model=model_name,
                    contents=prompt,
                    config=types.GenerateContentConfig(
                        response_mime_type="application/json",
                        temperature=0.2,
                    ),
                )

                if not response.text:
                    raise RuntimeError("Gemini returned an empty patch response.")

                result = json.loads(response.text, strict=False)

                validate_generated_patch_response(
                    result,
                    files_to_modify,
                    files_to_create,
                )

                for change in result["changes"]:
                    if change["operation"] == "modify":
                        change["original_content"] = baseline_contents[change["file"]]
                    else:
                        change["original_content"] = ""

                return result

            except Exception as error:
                last_error = error

                if not is_retryable_error(error):
                    raise

                if attempt < MAX_RETRIES:
                    delay = min(5 * (2 ** (attempt - 1)), 30)

                    print(
                        f"Gemini request failed for {model_name}. "
                        f"Retrying in {delay} seconds. "
                        f"Attempt {attempt}/{MAX_RETRIES}. "
                        f"Error: {error}"
                    )

                    time.sleep(delay)

    if last_error:
        raise RuntimeError(
            f"Patch generation failed after trying all configured models: "
            f"{last_error}"
        ) from last_error

    raise RuntimeError("Unable to generate code patches.")

def generate_patch_diffs(repository_data: dict, patches: dict) -> dict:

    changes = patches.get("changes", [])

    for change in changes:

        file_path = change["file"]
        operation = change["operation"]
        new_content = change["new_content"]

        if operation == "modify":
            old_content = change.get("original_content")

            if old_content is None:
                raise ValueError(
                    f"Missing original content for modified file: {file_path}"
                )

        elif operation == "create":
            old_content = ""

        else:
            raise ValueError(f"Unsupported operation: {operation}")

        diff = list(
            difflib.unified_diff(
                old_content.splitlines(),
                new_content.splitlines(),
                fromfile=f"a/{file_path}" if operation == "modify" else "/dev/null",
                tofile=f"b/{file_path}",
                lineterm="",
            )
        )

        change["original_content"] = old_content
        change["diff"] = diff

    return patches


def analyze_validation_failures(
    feature_request: str,
    change_plan: dict,
    patches: dict,
    validation_result: dict,
) -> dict:
    """Use Gemini to diagnose actual test failures."""

    failure_details = validation_result.get("testFailureDetails", [])

    if validation_result.get("status") == "PASSED":
        return {
            "root_cause": None,
            "explanation": "All tests passed. No failure diagnosis is needed.",
            "affected_files": [],
            "recommended_fixes": [],
            "retry_recommended": False,
        }

    if not failure_details:
        return {
            "root_cause": "Test failure details are unavailable.",
            "explanation": validation_result.get("failureDetails")
            or "Validation failed without detailed Surefire test failures.",
            "affected_files": [],
            "recommended_fixes": [],
            "retry_recommended": False,
        }

    context = {
        "feature_request": feature_request,
        "implementation_plan": change_plan,
        "generated_patches": patches.get("changes", []),
        "test_failure_details": failure_details,
        "validation_status": validation_result.get("status"),
        "test_statistics": {
            "totalTests": validation_result.get("totalTests"),
            "failures": validation_result.get("failures"),
            "errors": validation_result.get("errors"),
            "skipped": validation_result.get("skipped"),
        },
        "maven_build_output": (validation_result.get("buildOutput") or "")[-12000:],
    }

    prompt = f"""
You are Buildverse, an expert software debugging engineer.

Analyze the actual test failures using the supplied evidence.

DEBUGGING CONTEXT:
{json.dumps(context, separators=(",", ":"), default=str)}

RULES:
1. Base your diagnosis on the supplied test evidence.
2. Do not invent source code, methods, or dependencies.
3. Identify whether the failure is likely related to the generated changes.
4. Distinguish confirmed facts from hypotheses.
5. Do not claim a fix has been implemented or tested.
6. Recommend the smallest safe correction.
7. If evidence is insufficient, explicitly say so.
8. Never recommend bypassing or deleting failing tests merely to obtain a passing build.
9. Recommend retry only when a specific, actionable correction is supported by evidence.

Return valid JSON with exactly this structure:

{{
    "root_cause": "Most likely root cause, or insufficient evidence",
    "explanation": "Detailed evidence-based explanation",
    "affected_files": [
        "Repository-relative file path"
    ],
    "recommended_fixes": [
        {{
            "file": "Repository-relative file path",
            "problem": "Identified problem",
            "correction": "Specific recommended correction",
            "evidence": "Test evidence supporting this correction"
        }}
    ],
    "retry_recommended": true
}}

Return only valid JSON.
"""

    last_error = None

    for model_name in MODELS:
        for attempt in range(1, MAX_RETRIES + 1):
            try:
                response = client.models.generate_content(
                    model=model_name,
                    contents=prompt,
                    config=types.GenerateContentConfig(
                        response_mime_type="application/json",
                        temperature=0.2,
                    ),
                )

                if not response.text:
                    raise RuntimeError("Gemini returned an empty failure diagnosis.")

                result = parse_ai_json_response(response.text)

                required_keys = {
                    "root_cause",
                    "explanation",
                    "affected_files",
                    "recommended_fixes",
                    "retry_recommended",
                }

                if not isinstance(result, dict) or set(result.keys()) != required_keys:
                    raise ValueError("Gemini returned an invalid diagnosis structure.")

                if not isinstance(result["affected_files"], list):
                    raise ValueError("Invalid affected_files format.")

                if not isinstance(result["recommended_fixes"], list):
                    raise ValueError("Invalid recommended_fixes format.")

                if not isinstance(result["retry_recommended"], bool):
                    raise ValueError("Invalid retry_recommended value.")

                return result

            except Exception as error:
                last_error = error

                if not is_retryable_error(error):
                    raise RuntimeError(f"Failure diagnosis failed: {error}") from error

                if attempt < MAX_RETRIES:
                    time.sleep(2**attempt)

    raise RuntimeError(
        f"Unable to diagnose validation failures. Last error: {last_error}"
    )


def parse_ai_json_response(response_text: str) -> dict:
    """Parse AI-generated JSON while tolerating trailing commas."""

    if not response_text:
        raise ValueError("AI returned an empty JSON response.")

    cleaned = []
    in_string = False
    escaped = False
    index = 0

    while index < len(response_text):
        char = response_text[index]

        if in_string:
            cleaned.append(char)

            if escaped:
                escaped = False
            elif char == "\\":
                escaped = True
            elif char == '"':
                in_string = False

        elif char == '"':
            in_string = True
            cleaned.append(char)

        elif char == ",":
            next_index = index + 1

            while (
                next_index < len(response_text) and response_text[next_index].isspace()
            ):
                next_index += 1

            if next_index < len(response_text) and response_text[next_index] in "}]":
                index += 1
                continue

            cleaned.append(char)

        else:
            cleaned.append(char)

        index += 1

    result = json.loads("".join(cleaned))

    if not isinstance(result, dict):
        raise ValueError("AI response must be a JSON object.")

    return result


def generate_agent_corrections(
    workspace_path: str,
    diagnosis: dict,
    allowed_files: list[str] | None = None,
) -> dict:
    """Generate corrections using the latest agent workspace source code."""

    if not diagnosis.get("retry_recommended"):
        raise ValueError("The diagnosis does not recommend another attempt.")

    recommended_fixes = diagnosis.get("recommended_fixes", [])

    allowed_file_set = set(allowed_files or [])

    if not allowed_file_set:
        raise ValueError("No verified files are allowed for correction.")

    requested_files = {
        fix.get("file")
        for fix in recommended_fixes
        if isinstance(fix, dict) and fix.get("file")
    }

    unauthorized_files = requested_files - allowed_file_set

    if unauthorized_files:
        raise ValueError(
            "Gemini requested files outside the verified dependency allowlist: "
            + ", ".join(sorted(unauthorized_files))
        )

    if not recommended_fixes:
        raise ValueError("No actionable corrections were recommended.")

    files_to_modify = list(
        dict.fromkeys(
            fix.get("file")
            for fix in recommended_fixes
            if isinstance(fix, dict) and fix.get("file")
        )
    )

    if not files_to_modify:
        raise ValueError("No valid correction file paths were provided.")

    # Give Gemini all verified dependency files as read-only context.
    # Only files in files_to_modify may be changed.
    source_code = read_agent_workspace_source_files(
    workspace_path,
    sorted(allowed_file_set),
)

    source_by_path = {item["path"]: item["content"] for item in source_code}

    missing_files = [
        file_path for file_path in files_to_modify if file_path not in source_by_path
    ]

    if missing_files:
        raise ValueError(
            "Could not read correction files from agent workspace: "
            + ", ".join(missing_files)
        )

    context = {
        "diagnosis": diagnosis,
        "current_agent_workspace_source": source_code,
    }

    prompt = f"""
You are Buildverse, an expert software debugging engineer.

Generate corrected source code based on the supplied diagnosis.

CORRECTION CONTEXT:
{json.dumps(context, separators=(",", ":"), default=str)}

STRICT RULES:

1. Use the latest source code supplied from the agent workspace.
2. Correct only the identified problems.
3. Preserve previous successful changes.
4. Modify only files listed in the recommended fixes.
5. Do not create additional files.
6. Do not invent classes, methods, dependencies or APIs.
7. Preserve unrelated functionality.
8. Return complete updated file contents.
9. Do not claim that corrections have been tested.
10. These corrections will be applied only to an isolated agent workspace.
11. Treat repository interfaces and existing test mocks as contracts.
12. Before changing a repository method call, inspect its declaration
    and all supplied test stubs for that method.
13. Preserve existing business rules, including severity and status filters.
14. Never change production behavior merely to make an inconsistent test pass.
15. If the failure cannot be explained by the supplied source and test
    evidence, do not invent a correction. Explain the missing evidence.
Return valid JSON with exactly this structure:

{{
    "changes": [
        {{
            "file": "Repository-relative file path",
            "operation": "modify",
            "summary": "Explanation of the correction",
            "new_content": "Complete corrected file contents"
        }}
    ],
    "notes": [
        "Important correction notes"
    ]
}}

Return only valid JSON.
"""

    last_error = None

    for model_name in MODELS:
        for attempt in range(1, MAX_RETRIES + 1):
            try:
                response = client.models.generate_content(
                    model=model_name,
                    contents=prompt,
                    config=types.GenerateContentConfig(
                        response_mime_type="application/json",
                        temperature=0.2,
                    ),
                )

                if not response.text:
                    raise RuntimeError("Gemini returned an empty correction response.")

                result = parse_ai_json_response(response.text)

                validate_generated_patch_response(
                    result,
                    files_to_modify,
                    [],
                )

                for change in result["changes"]:
                    change["original_content"] = source_by_path[change["file"]]

                return result

            except Exception as error:
                last_error = error

                if not is_retryable_error(error):
                    raise RuntimeError(
                        f"Agent correction generation failed: {error}"
                    ) from error

                if attempt < MAX_RETRIES:
                    time.sleep(2**attempt)

    raise RuntimeError(
        f"Unable to generate agent corrections. Last error: {last_error}"
    )
