from pydantic import BaseModel, HttpUrl
from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware

from app.repository_inspector import (
    clone_repository,
    inspect_repository,
    create_experiment_workspace,
    apply_experiment_patches,
    apply_agent_generated_patches,
    create_validation_snapshot,
    delete_experiment_workspace,
    get_experiment_diff,
    export_experiment_patch,
    compare_experiment_workspaces,
    reset_experiment_workspace,
    create_agent_workspace,
    apply_agent_workspace_patches,
)

from app.docker_validator import (
    prepare_validation_workspace,
    prepare_agent_validation_workspace,
    run_validation,
    save_validation_result,
)

import asyncio

from app.ai_service import (
    generate_repository_summary,
    generate_change_plan,
    generate_code_patches,
    generate_patch_diffs,
    analyze_validation_failures,
    generate_agent_corrections,
)

from fastapi.responses import Response
from fastapi import Request
import traceback


def raise_ai_service_error(error: Exception, operation: str):
    status_code = getattr(error, "code", None) or getattr(error, "status_code", None)

    error_text = str(error).upper()

    try:
        status_code = int(status_code) if status_code is not None else None
    except (TypeError, ValueError):
        status_code = None

    if status_code == 429 or "RESOURCE_EXHAUSTED" in error_text:
        raise HTTPException(
            status_code=429,
            detail={
                "error": "AI_QUOTA_EXCEEDED",
                "message": "AI provider quota or rate limit exceeded. Please try again later.",
            },
        )

    if status_code in (401, 403, 500, 502, 503, 504):
        raise HTTPException(
            status_code=503,
            detail={
                "error": "AI_PROVIDER_UNAVAILABLE",
                "message": "AI provider is unavailable or could not process the request.",
            },
        )

    traceback.print_exc()

    raise HTTPException(
        status_code=500,
        detail={
            "error": "AI_OPERATION_FAILED",
            "message": f"Unable to {operation}.",
        },
    )


app = FastAPI(
    title="Buildverse AI Service",
    description="AI-powered software experimentation engine",
    version="0.1.0"
)


app.add_middleware(
    CORSMiddleware,
    allow_origins=["http://localhost:5173"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)
class ApplyPatchesRequest(BaseModel):
    patches: dict
    approved: bool = False


class AgentApplyPatchesRequest(BaseModel):
    agent_run_id: int
    patch_id: int
    patches: dict


class AgentWorkspacePatchRequest(BaseModel):
    workspace_path: str
    patches: dict


class AgentFailureAnalysisRequest(BaseModel):
    feature_request: str
    change_plan: dict
    patches: dict
    validation_result: dict


class ValidationRunRequest(BaseModel):
    project_id: int


class AgentWorkspaceValidationRequest(BaseModel):
    workspace_path: str


class AgentCorrectionRequest(BaseModel):
    workspace_path: str
    diagnosis: dict
    allowed_files: list[str]


@app.get("/")
def root():
    return {
        "message": "Welcome to Buildverse AI Service",
        "status": "running"
    }


@app.get("/health")
def health_check():
    return {
        "status": "UP",
        "service": "buildverse-ai-service"
    }
class RepositoryRequest(BaseModel):
    url: HttpUrl


@app.post("/repositories/clone")
def clone_repository_endpoint(request: RepositoryRequest):
    try:
        return clone_repository(str(request.url))

    except ValueError as error:
        from fastapi import HTTPException
        raise HTTPException(status_code=400, detail=str(error))

    except RuntimeError as error:
        from fastapi import HTTPException
        raise HTTPException(status_code=500, detail=str(error))

@app.get("/repositories/{repo_name}/inspect")
def inspect_repository_endpoint(repo_name: str):
    try:
        return inspect_repository(repo_name)

    except ValueError as error:
        from fastapi import HTTPException
        raise HTTPException(status_code=404, detail=str(error))


@app.get("/repositories/{repo_name}/summary")
def repository_summary_endpoint(repo_name: str):
    try:
        repository_data = inspect_repository(repo_name)

        summary = generate_repository_summary(repository_data)

        return {"repository": repo_name, "summary": summary, "status": "success"}

    except ValueError as error:
        from fastapi import HTTPException

        raise HTTPException(status_code=404, detail=str(error))

    except Exception as error:
        import traceback

        traceback.print_exc()

        from fastapi import HTTPException

        raise HTTPException(
            status_code=500,
            detail=f"Unable to generate repository summary: {str(error)}",
        )


# --------------------------------------------------
# AI Feature Change Planning
# --------------------------------------------------


class ChangePlanRequest(BaseModel):
    feature_request: str


class GeneratePatchesFromPlanRequest(BaseModel):
    feature_request: str
    change_plan: dict
    experiment_id: int


@app.post("/repositories/{repo_name}/plan")
def generate_change_plan_endpoint(repo_name: str, request: ChangePlanRequest):
    try:
        repository_data = inspect_repository(repo_name)

        plan = generate_change_plan(repository_data, request.feature_request)

        return {
            "repository": repo_name,
            "feature_request": request.feature_request,
            "plan": plan,
            "status": "success",
        }

    except ValueError as error:
        from fastapi import HTTPException

        raise HTTPException(status_code=400, detail=str(error))

    except Exception as error:
        raise_ai_service_error(error, "generate change plan")


@app.post("/repositories/{repo_name}/patches")
def generate_code_patches_endpoint(repo_name: str, request: ChangePlanRequest):
    try:
        repository_data = inspect_repository(repo_name)

        plan = generate_change_plan(repository_data, request.feature_request)

        patches = generate_code_patches(repository_data, plan, request.feature_request)
        patches = generate_patch_diffs(repository_data, patches)

        return {
            "repository": repo_name,
            "feature_request": request.feature_request,
            "patches": patches,
            "status": "success",
        }

    except ValueError as error:
        from fastapi import HTTPException

        raise HTTPException(status_code=400, detail=str(error))

    except Exception as error:
        raise_ai_service_error(error, "generate code patches")


@app.post("/repositories/{repo_name}/patches/from-plan")
def generate_patches_from_plan_endpoint(
    repo_name: str, request: GeneratePatchesFromPlanRequest
):
    try:
        if not request.feature_request.strip():
            raise HTTPException(
                status_code=400, detail="Feature request cannot be empty."
            )

        if not request.change_plan:
            raise HTTPException(
                status_code=400, detail="A valid implementation plan is required."
            )

        # Inspect the repository
        repository_data = inspect_repository(repo_name)

        # Generate patches using the EXISTING plan
        patches = generate_code_patches(
            repository_data,
            request.change_plan,
            request.feature_request,
            experiment_id=request.experiment_id,
        )

        # Generate unified diffs for review
        patches = generate_patch_diffs(repository_data, patches)

        return {
            "repository": repo_name,
            "feature_request": request.feature_request,
            "patches": patches,
            "total_changes": len(patches.get("changes", [])),
            "status": "success",
        }

    except HTTPException:
        raise

    except ValueError as error:
        raise HTTPException(status_code=400, detail=str(error))

    except Exception as error:
        raise_ai_service_error(error, "generate code patches")


@app.post("/repositories/{repo_name}/experiments/{experiment_id}/workspace")
def create_experiment_workspace_endpoint(repo_name: str, experiment_id: int):
    try:
        result = create_experiment_workspace(repo_name, experiment_id)

        return {**result, "status": "success"}

    except ValueError as error:
        raise HTTPException(status_code=400, detail=str(error))

    except Exception as error:
        traceback.print_exc()

        raise HTTPException(
            status_code=500,
            detail=f"Unable to create experiment workspace: {str(error)}",
        )


@app.post("/repositories/{repo_name}/experiments/{experiment_id}/agent-workspace")
async def create_agent_workspace_endpoint(
    repo_name: str,
    experiment_id: int,
):
    try:
        result = await asyncio.to_thread(
            create_agent_workspace,
            repo_name,
            experiment_id,
        )

        return {
            "message": "Agent workspace created successfully.",
            "result": result,
            "status": "success",
        }

    except ValueError as error:
        raise HTTPException(status_code=400, detail=str(error))

    except Exception as error:
        traceback.print_exc()
        raise HTTPException(
            status_code=500,
            detail=f"Unable to create agent workspace: {str(error)}",
        )


@app.post("/agent-workspaces/apply-patches")
async def apply_agent_workspace_patches_endpoint(
    request: AgentWorkspacePatchRequest,
):
    try:
        result = await asyncio.to_thread(
            apply_agent_workspace_patches,
            request.workspace_path,
            request.patches,
        )

        return {
            "message": "Agent workspace patches applied successfully.",
            "result": result,
            "status": "success",
        }

    except ValueError as error:
        raise HTTPException(status_code=400, detail=str(error))

    except Exception as error:
        traceback.print_exc()
        raise HTTPException(
            status_code=500,
            detail=f"Unable to apply agent workspace patches: {str(error)}",
        )


@app.delete("/repositories/{repo_name}/experiments/{experiment_id}/workspace")
def delete_experiment_workspace_endpoint(repo_name: str, experiment_id: int):
    try:
        result = delete_experiment_workspace(repo_name, experiment_id)

        return {**result, "status": "success"}

    except ValueError as error:
        raise HTTPException(status_code=400, detail=str(error))

    except Exception as error:
        traceback.print_exc()

        raise HTTPException(
            status_code=500,
            detail=f"Unable to delete experiment workspace: {str(error)}",
        )


@app.post("/repositories/{repo_name}/experiments/{experiment_id}/apply-patches")
def apply_experiment_patches_endpoint(
    repo_name: str, experiment_id: int, request: ApplyPatchesRequest
):
    if request.approved is not True:
        raise HTTPException(
            status_code=403,
            detail="Explicit approval is required before applying patches.",
        )

    try:
        result = apply_experiment_patches(repo_name, experiment_id, request.patches)

        return {
            "message": "Patches applied successfully.",
            "result": result,
            "status": "success",
        }

    except ValueError as error:
        raise HTTPException(status_code=400, detail=str(error))

    except Exception as error:
        traceback.print_exc()
        raise HTTPException(
            status_code=500, detail=f"Unable to apply patches: {str(error)}"
        )


@app.post("/repositories/{repo_name}/experiments/{experiment_id}/agent-apply-patches")
def agent_apply_patches_endpoint(
    repo_name: str,
    experiment_id: int,
    request: AgentApplyPatchesRequest,
):
    try:
        result = apply_agent_generated_patches(
            repo_name=repo_name,
            experiment_id=experiment_id,
            agent_run_id=request.agent_run_id,
            patch_id=request.patch_id,
            patches=request.patches,
        )

        return {
            "message": "Agent patches applied successfully.",
            "result": result,
            "status": "success",
        }

    except ValueError as error:
        raise HTTPException(status_code=400, detail=str(error))

    except Exception as error:
        traceback.print_exc()
        raise HTTPException(
            status_code=500,
            detail=f"Unable to apply agent patches: {str(error)}",
        )


@app.post("/repositories/{repo_name}/experiments/{experiment_id}/validation-snapshot")
def validation_snapshot_endpoint(repo_name: str, experiment_id: int):
    try:
        result = create_validation_snapshot(repo_name, experiment_id)

        return {
            "message": "Validation snapshot created successfully.",
            "result": result,
            "status": "success",
        }

    except ValueError as error:
        raise HTTPException(status_code=400, detail=str(error))

    except Exception as error:
        traceback.print_exc()
        raise HTTPException(
            status_code=500,
            detail=f"Unable to create validation snapshot: {str(error)}",
        )


@app.get("/repositories/{repo_name}/experiments/{experiment_id}/diff")
def get_experiment_diff_endpoint(repo_name: str, experiment_id: int):
    try:
        return get_experiment_diff(repo_name, experiment_id)

    except ValueError as error:
        raise HTTPException(status_code=400, detail=str(error))

    except Exception as error:
        traceback.print_exc()
        raise HTTPException(
            status_code=500, detail=f"Unable to generate experiment diff: {str(error)}"
        )


@app.get("/repositories/{repo_name}/experiments/{experiment_id}/export")
def export_experiment_patch_endpoint(
    repo_name: str,
    experiment_id: int,
):
    try:
        patch = export_experiment_patch(repo_name, experiment_id)

        return Response(
            content=patch,
            media_type="text/x-patch",
            headers={
                "Content-Disposition": (
                    f'attachment; filename="experiment-{experiment_id}.patch"'
                )
            },
        )

    except ValueError as error:
        raise HTTPException(status_code=400, detail=str(error))

    except Exception as error:
        traceback.print_exc()
        raise HTTPException(
            status_code=500,
            detail=f"Unable to export experiment patch: {str(error)}",
        )


@app.post("/repositories/{repo_name}/experiments/{experiment_id}/reset")
def reset_experiment_endpoint(repo_name: str, experiment_id: int):
    try:
        result = reset_experiment_workspace(repo_name, experiment_id)
        return result

    except ValueError as error:
        raise HTTPException(status_code=400, detail=str(error))

    except Exception as error:
        traceback.print_exc()
        raise HTTPException(
            status_code=500,
            detail=f"Unable to reset experiment: {str(error)}",
        )


@app.get("/repositories/{repo_name}/experiments/compare")
def compare_experiments_endpoint(
    repo_name: str,
    first_experiment_id: int,
    second_experiment_id: int,
):
    try:
        return compare_experiment_workspaces(
            repo_name,
            first_experiment_id,
            second_experiment_id,
        )

    except ValueError as error:
        raise HTTPException(
            status_code=400,
            detail=str(error),
        )

    except Exception as error:
        traceback.print_exc()
        raise HTTPException(
            status_code=500,
            detail=f"Unable to compare experiments: {str(error)}",
        )


@app.post("/repositories/{repo_name}/experiments/{experiment_id}/validate")
async def validate_experiment(
    repo_name: str, experiment_id: int, request: ValidationRunRequest
):
    try:
        # 1. Create a fresh validation snapshot
        await asyncio.to_thread(create_validation_snapshot, repo_name, experiment_id)

        # 2. Prepare an isolated workspace for this run
        run_path = await asyncio.to_thread(
            prepare_validation_workspace, repo_name, experiment_id
        )

        # 3. Execute Docker validation
        result = await asyncio.to_thread(run_validation, run_path)

        # 4. Save the result in Spring Boot / PostgreSQL
        saved_result = await save_validation_result(
            request.project_id, experiment_id, result
        )

        return {"message": "Validation completed.", "validation": saved_result}

    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc))

    except Exception:
        traceback.print_exc()
        raise HTTPException(
            status_code=500,
            detail="Validation workflow failed. Please try again."
        )


@app.post("/agent-workspaces/validate")
async def validate_agent_workspace(request: AgentWorkspaceValidationRequest):
    try:
        # 1. Create a fresh validation copy of the agent workspace
        run_path = await asyncio.to_thread(
            prepare_agent_validation_workspace,
            request.workspace_path,
        )

        # 2. Execute Docker validation
        result = await asyncio.to_thread(run_validation, run_path)

        return {
            "message": "Agent workspace validation completed.",
            "validation": result,
        }

    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc))

    except Exception as exc:
        raise HTTPException(
            status_code=500,
            detail=f"Agent workspace validation failed: {str(exc)}",
        )


@app.post("/agent-workspaces/analyze-failures")
async def analyze_agent_failures(request: AgentFailureAnalysisRequest):
    try:
        diagnosis = await asyncio.to_thread(
            analyze_validation_failures,
            request.feature_request,
            request.change_plan,
            request.patches,
            request.validation_result,
        )

        return {
            "message": "Failure analysis completed.",
            "diagnosis": diagnosis,
        }

    except Exception as exc:
        raise HTTPException(
            status_code=500,
            detail=f"Agent failure analysis failed: {str(exc)}",
        )


@app.post("/agent-workspaces/generate-corrections")
async def generate_agent_workspace_corrections(
    request: AgentCorrectionRequest,
):
    try:
        corrections = await asyncio.to_thread(
            generate_agent_corrections,
            request.workspace_path,
            request.diagnosis,
            request.allowed_files,
        )

        return {
            "message": "Agent corrections generated successfully.",
            "corrections": corrections,
        }

    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc))

    except Exception as exc:
        raise_ai_service_error(exc, "generate agent corrections")
