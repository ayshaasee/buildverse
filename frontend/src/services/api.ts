
const BACKEND_URL = "http://localhost:8080";

// ------------------------------------
// AI Health
// ------------------------------------

export interface AiHealth {
    status: string;
    service: string;
}

export async function getAiHealth(): Promise<AiHealth> {
    const response = await fetch(`${BACKEND_URL}/api/ai/health`);

    if (!response.ok) {
        throw new Error("Unable to connect to AI service");
    }

    return response.json();
}

// ------------------------------------
// AI Repository Summary
// ------------------------------------

export interface AiTechnology {
    name: string;
    purpose: string;
}

export interface AiModule {
    name: string;
    responsibility: string;
}

export interface AiDependency {
    source: string;
    target: string;
    relationship: string;
}

export interface RepositorySummary {
    project_overview: string;
    technologies: AiTechnology[];
    modules: AiModule[];
    architecture: string;
    important_dependencies: AiDependency[];
    observations: string[];
}

export interface AgentRunResponse {
    id: number;
    task: string;
    projectId: number;
    experimentId: number | null;
    status: string;
    finalReport: string | null;
    errorMessage: string | null;
    retryCount: number;
    createdAt: string;
    startedAt: string | null;
    completedAt: string | null;
    experiment?: {
        id: number;
    } | null;
}


export interface AgentPatchResponse {
    patchId: number;
    agentRunId: number;
    experimentId: number;
    status: string;
    approvalStatus: string;
    approvalComment?: string;
    approvedAt?: string;
    totalChanges: number;
    createdAt: string;
    patches: CodePatchResponse["patches"];
}

export async function getAgentRunPatches(
    projectId: number,
    runId: number
): Promise<AgentPatchResponse> {
    return agentRequest(
        `${BACKEND_URL}/api/projects/${projectId}/agent-runs/${runId}/patches`
    );
}

export async function getAgentRun(
    projectId: number,
    runId: number
): Promise<AgentRunResponse> {
    return agentRequest(
        `${BACKEND_URL}/api/projects/${projectId}/agent-runs/${runId}`
    );
}

export async function deleteAgentRun(
    projectId: number,
    runId: number
): Promise<void> {
    await agentRequest<void>(
        `${BACKEND_URL}/api/projects/${projectId}/agent-runs/${runId}`,
        {
            method: "DELETE",
        }
    );
}

export async function getAgentRuns(
    projectId: number
): Promise<AgentRunResponse[]> {
    return agentRequest(
        `${BACKEND_URL}/api/projects/${projectId}/agent-runs`
    );
}

export interface RepositorySummaryResponse {
    repository: string;
    summary: RepositorySummary;
    status: string;
}

export async function getRepositorySummary(
    repositoryName: string
): Promise<RepositorySummaryResponse> {
    const response = await fetch(
        `${BACKEND_URL}/api/ai/repositories/${encodeURIComponent(repositoryName)}/summary`
    );

    const data = await response.json().catch(() => null);

    if (!response.ok) {
        throw new Error(
            data?.detail || "Unable to generate repository summary"
        );
    }

    return data;
}

// ------------------------------------
// AI Change Planning
// ------------------------------------

export interface PlanFile {
    file: string;
    reason: string;
    verified_existing?: boolean;
    already_exists?: boolean;
    verification_note?: string;
}

export interface ChangePlan {
    feature_title: string;
    feature_understanding: string;
    affected_modules: string[];
    files_to_modify: PlanFile[];
    files_to_create: PlanFile[];
    implementation_steps: string[];
    testing_strategy: string[];
    potential_risks: string[];
    assumptions: string[];
}

export interface ChangePlanResponse {
    repository: string;
    feature_request: string;
    plan: ChangePlan;
    status: string;
}
export interface CodePatch {
    file: string;
    operation: "modify" | "create";
    summary: string;
    new_content: string;
    original_content: string;
    diff: string[];
}

export interface CodePatchResponse {
    repository: string;
    feature_request: string;
    patches: {
        changes: CodePatch[];
        notes: string[];
    };
    status: string;
}

export async function generateChangePlan(
    repositoryName: string,
    featureRequest: string
): Promise<ChangePlanResponse> {
    const response = await fetch(
        `${BACKEND_URL}/api/ai/repositories/${encodeURIComponent(repositoryName)}/plan`,
        {
            method: "POST",
            headers: {
                "Content-Type": "application/json",
            },
            body: JSON.stringify({
                feature_request: featureRequest,
            }),
        }
    );

    const data = await response.json().catch(() => null);

    if (!response.ok) {
        throw new Error(
            data?.detail || "Unable to generate change plan"
        );
    }

    return data;
}

export async function generateCodePatches(
    repositoryName: string,
    featureRequest: string
): Promise<CodePatchResponse> {
    const response = await fetch(
        `${BACKEND_URL}/api/ai/repositories/${encodeURIComponent(repositoryName)}/patches`,
        {
            method: "POST",
            headers: {
                "Content-Type": "application/json",
            },
            body: JSON.stringify({
                feature_request: featureRequest,
            }),
        }
    );

    const data = await response.json().catch(() => null);

    if (!response.ok) {
        throw new Error(
            data?.detail || "Unable to generate code patches"
        );
    }

    return data;
}


async function agentRequest<T>(
    url: string,
    options?: RequestInit
): Promise<T> {
    const response = await fetch(url, {
        ...options,
        headers: {
            "Content-Type": "application/json",
            ...options?.headers,
        },
    });

    const data = await response.json().catch(() => null);

    if (!response.ok) {
        console.error("Agent API error:", {
            url,
            status: response.status,
            response: data
        });

        throw new Error(
            data?.message ||
            data?.detail ||
            `Agent request failed (${response.status})`
        );
    }

    return data as T;
}

export async function createAgentRun(
    projectId: number,
    task: string,
    experimentId: number
): Promise<AgentRunResponse> {
    return agentRequest(
        `${BACKEND_URL}/api/projects/${projectId}/agent-runs`,
        {
            method: "POST",
            body: JSON.stringify({ task, experimentId }),
        }
    );
}

export async function executeAgentRun(
    projectId: number,
    runId: number
): Promise<{ message: string; status: string }> {
    return agentRequest(
        `${BACKEND_URL}/api/projects/${projectId}/agent-runs/${runId}/execute`,
        { method: "POST" }
    );
}

export async function generateAgentRunPatches(
    projectId: number,
    runId: number
): Promise<{ message: string; status: string }> {
    return agentRequest(
        `${BACKEND_URL}/api/projects/${projectId}/agent-runs/${runId}/generate-patches`,
        { method: "POST" }
    );
}

export async function approveGeneratedPatch(
    projectId: number,
    runId: number,
    patchId: number,
    comment: string
) {
    return agentRequest(
        `${BACKEND_URL}/api/projects/${projectId}/agent-runs/${runId}/patches/${patchId}/approve`,
        {
            method: "POST",
            headers: { "Content-Type": "application/json" },
            body: JSON.stringify({ comment }),
        }
    );
}


export async function rejectGeneratedPatch(
    projectId: number,
    runId: number,
    patchId: number,
    comment: string
) {
    return agentRequest(
        `${BACKEND_URL}/api/projects/${projectId}/agent-runs/${runId}/patches/${patchId}/reject`,
        {
            method: "POST",
            headers: { "Content-Type": "application/json" },
            body: JSON.stringify({ comment }),
        }
    );
}

export async function applyGeneratedPatch(
    projectId: number,
    runId: number,
    patchId: number
) {
    return agentRequest(
        `${BACKEND_URL}/api/projects/${projectId}/agent-runs/${runId}/patches/${patchId}/apply`,
        {
            method: "POST",
        }
    );
}

// Start autonomous patch validation and correction workflow.
export async function runAutonomousPatchValidation(
    projectId: number,
    runId: number,
    patchId: number
): Promise<{ message: string; status: string }> {
    return agentRequest(
        `${BACKEND_URL}/api/projects/${projectId}/agent-runs/${runId}/patches/${patchId}/autonomous-validation`,
        { method: "POST" }
    );
}

// ------------------------------------
// GitHub Repository Preview
// ------------------------------------

export interface RepositoryPreview {
    name: string;
    fullName: string;
    description: string | null;
    htmlUrl: string;
    language: string | null;
    defaultBranch: string;
    stars: number;
    forks: number;
    privateRepository: boolean;
}

export async function previewRepository(
    url: string
): Promise<RepositoryPreview> {
    const response = await fetch(
        `${BACKEND_URL}/api/repositories/preview`,
        {
            method: "POST",
            headers: {
                "Content-Type": "application/json",
            },
            body: JSON.stringify({ url }),
        }
    );

    const data = await response.json();

    if (!response.ok) {
        throw new Error(
            data.detail || "Unable to connect repository"
        );
    }

    return data;
}

// ------------------------------------
// Save Project
// ------------------------------------

export async function saveProject(
    repository: RepositoryPreview
) {
    const response = await fetch(
        `${BACKEND_URL}/api/projects`,
        {
            method: "POST",
            headers: {
                "Content-Type": "application/json",
            },
            body: JSON.stringify(repository),
        }
    );

    const data = await response.json().catch(() => null);

    if (!response.ok) {
        throw new Error(
            data?.message || "Unable to save project"
        );
    }

    return data;
}

// ------------------------------------
// Project
// ------------------------------------

export interface Project {
    id: number;
    name: string;
    fullName: string;
    description: string | null;
    htmlUrl: string;
    language: string | null;
    defaultBranch: string;
    stars: number;
    forks: number;
    createdAt: string;
}

export async function getProjects(): Promise<Project[]> {
    const response = await fetch(
        `${BACKEND_URL}/api/projects`
    );

    if (!response.ok) {
        throw new Error("Unable to fetch projects");
    }

    return response.json();
}

// ------------------------------------
// Dependency Graph
// ------------------------------------

export interface DependencyNode {
    id: string;
    name: string;
    file: string;
    package: string;
    type: string;
    spring_roles: string[];
    endpoints: {
        method: string;
        path: string;
    }[];
    extended_class: string | null;
    implemented_interfaces: string[];
    implemented_interface_details: {
        name: string;
        package: string;
    }[];
}

export interface DependencyEdge {
    source: string;
    target: string;
    injection_types: string[];
    relationship_types: string[];
}

export interface DependencyGraph {
    nodes: DependencyNode[];
    edges: DependencyEdge[];
}

export async function getDependencyGraph(
    repositoryName: string
): Promise<DependencyGraph> {
    const response = await fetch(
        `http://localhost:8000/repositories/${encodeURIComponent(repositoryName)}/inspect`
    );

    if (!response.ok) {
        throw new Error("Failed to fetch dependency graph");
    }

    const data = await response.json();

    return data.dependency_graph;
}

// ------------------------------------
// Validation History
// ------------------------------------

export interface ValidationResult {
    id: number;
    experimentId: number;
    status: "PASSED" | "FAILED" | "ERROR";
    totalTests: number;
    failures: number;
    errors: number;
    skipped: number;
    durationMillis: number | null;
    startedAt: string | null;
    completedAt: string | null;
    buildOutput: string | null;
    failureDetails: string | null;
}

export async function getValidationHistory(
    projectId: number,
    experimentId: number
): Promise<ValidationResult[]> {
    const response = await fetch(
        `${BACKEND_URL}/api/projects/${projectId}/experiments/${experimentId}/validations`
    );

    const data = await response.json().catch(() => null);

    if (!response.ok) {
        throw new Error(
            data?.message || "Unable to fetch validation history"
        );
    }

    return data;
}

export async function runExperimentValidation(
    projectId: number,
    experimentId: number,
    repoName: string
) {
    const response = await fetch(
        `http://localhost:8000/repositories/${repoName}/experiments/${experimentId}/validate`,
        {
            method: "POST",
            headers: {
                "Content-Type": "application/json",
            },
            body: JSON.stringify({
                project_id: projectId,
            }),
        }
    );

    const data = await response.json().catch(() => null);

    if (!response.ok) {
        throw new Error(
            data?.detail || "Unable to run experiment validation"
        );
    }

    return data;
}
export interface Experiment {
    id: number;
    name: string;
    description: string | null;
    status: string;
    workspacePath: string;
    createdAt: string;

    approvalStatus: "PENDING" | "APPROVED" | "REJECTED";
    approvalComment: string | null;
    approvedAt: string | null;
    approvalUpdatedAt: string | null;
}



export async function getExperiments(
    projectId: number
): Promise<Experiment[]> {
    const url = `${BACKEND_URL}/api/projects/${projectId}/experiments`;

    const response = await fetch(url);
    const rawBody = await response.text();

    console.log("PROJECT ID:", projectId);
    console.log("HTTP STATUS:", response.status);
    console.log("RAW API RESPONSE:", JSON.stringify(rawBody));

    let data: unknown = null;

    try {
        data = rawBody ? JSON.parse(rawBody) : null;
    } catch {
        console.error("Invalid JSON returned by experiments API");
    }

    console.log("PARSED RESPONSE:", data);

    if (!response.ok) {
        throw new Error("Unable to fetch experiments");
    }

    if (!Array.isArray(data)) {
        throw new Error("Experiments API did not return an array");
    }

    return data as Experiment[];
}


export async function getExperiment(
    projectId: number,
    experimentId: number
): Promise<Experiment> {
    const response = await fetch(
        `${BACKEND_URL}/api/projects/${projectId}/experiments/${experimentId}`
    );

    const data = await response.json().catch(() => null);

    if (!response.ok) {
        throw new Error(
            data?.message || "Unable to fetch experiment"
        );
    }

    return data;
}

export async function createExperiment(
    projectId: number,
    name: string,
    description: string,
    idempotencyKey: string
): Promise<Experiment> {
    const response = await fetch(
        `${BACKEND_URL}/api/projects/${projectId}/experiments`,
        {
            method: "POST",
            headers: {
                "Content-Type": "application/json",
                "Idempotency-Key": idempotencyKey,
            },
            body: JSON.stringify({ name, description }),
        }
    );

    const data = await response.json().catch(() => null);

    if (!response.ok) {
        throw new Error(
            data?.message || "Unable to create experiment"
        );
    }

    return data;
}


export async function updateExperimentApproval(
    projectId: number,
    experimentId: number,
    decision: "APPROVED" | "REJECTED",
    comment: string
): Promise<Experiment> {
    const response = await fetch(
        `${BACKEND_URL}/api/projects/${projectId}/experiments/${experimentId}/approval`,
        {
            method: "PUT",
            headers: {
                "Content-Type": "application/json",
            },
            body: JSON.stringify({ decision, comment }),
        }
    );

    const data = await response.json().catch(() => null);

    if (!response.ok) {
        throw new Error(
            data?.message || data?.detail || "Unable to update experiment approval"
        );
    }

    return data;
}


export async function downloadExperimentPatch(
    projectId: number,
    experimentId: number
): Promise<void> {
    const response = await fetch(
        `${BACKEND_URL}/api/projects/${projectId}/experiments/${experimentId}/export`
    );

    if (!response.ok) {
        const data = await response.json().catch(() => null);

        throw new Error(
            data?.message ||
            data?.detail ||
            "Unable to export experiment patch"
        );
    }

    const blob = await response.blob();
    const downloadUrl = URL.createObjectURL(blob);

    const link = document.createElement("a");
    link.href = downloadUrl;
    link.download = `experiment-${experimentId}.patch`;

    document.body.appendChild(link);
    link.click();
    link.remove();

    URL.revokeObjectURL(downloadUrl);
}

export async function resetExperiment(
    projectId: number,
    experimentId: number
): Promise<void> {
    const response = await fetch(
        `${BACKEND_URL}/api/projects/${projectId}/experiments/${experimentId}/reset`,
        {
            method: "POST",
        }
    );

    const data = await response.json().catch(() => null);

    if (!response.ok) {
        throw new Error(
            data?.message ||
            data?.detail ||
            "Unable to reset experiment"
        );
    }
}

export async function deleteExperiment(
    projectId: number,
    experimentId: number
): Promise<void> {
    const response = await fetch(
        `${BACKEND_URL}/api/projects/${projectId}/experiments/${experimentId}`,
        {
            method: "DELETE",
        }
    );

    if (!response.ok) {
        const data = await response.json().catch(() => null);
        throw new Error(
            data?.message || "Unable to delete experiment"
        );
    }
}

export interface ExperimentDiffFile {
    path: string;
    old_path: string | null;
    new_path: string | null;
    change_type: string;
    is_new_file: boolean;
    is_deleted_file: boolean;
    is_renamed_file: boolean;
    diff: string;
}

export interface ExperimentDiff {
    experiment_id: number;
    repository: string;
    branch: string;
    base_commit: string;
    total_changed_files: number;
    files: ExperimentDiffFile[];
}

export interface ExperimentEvent {
    id: number;
    eventType: string;
    description: string;
    details: string | null;
    createdAt: string;
}

export const getExperimentDiff = async (
    repoName: string,
    experimentId: number
): Promise<ExperimentDiff> => {
    const response = await fetch(
        `http://localhost:8000/repositories/${encodeURIComponent(repoName)}/experiments/${experimentId}/diff`
    );

    if (!response.ok) {
        throw new Error("Failed to fetch experiment diff");
    }

    return response.json();
  };

export interface ExperimentComparisonFile {
    path: string;
    change_type: "ADDED" | "MODIFIED" | "DELETED";
    diff: string;
}

export interface ExperimentComparison {
    repository: string;
    first_experiment_id: number;
    second_experiment_id: number;
    first_branch: string;
    second_branch: string;
    total_changed_files: number;
    files: ExperimentComparisonFile[];
}


export interface ExperimentAnalytics {
    totalExperiments: number;
    approvedExperiments: number;
    rejectedExperiments: number;
    pendingExperiments: number;
    experimentsNeedingAttention: number;
    totalValidationRuns: number;
    passedValidationRuns: number;
    failedValidationRuns: number;
    validationSuccessRate: number;
}


export async function getExperimentAnalytics(
    projectId: number
): Promise<ExperimentAnalytics> {
    const response = await fetch(
        `${BACKEND_URL}/api/projects/${projectId}/analytics`
    );

    const data = await response.json().catch(() => null);

    if (!response.ok) {
        throw new Error(
            data?.message || "Unable to fetch experiment analytics"
        );
    }

    return data;
}

export interface ExperimentValidationTrend {
    date: string;
    passedRuns: number;
    failedRuns: number;
}

export async function getExperimentValidationTrend(
    projectId: number
): Promise<ExperimentValidationTrend[]> {
    const response = await fetch(
        `${BACKEND_URL}/api/projects/${projectId}/validation-trend`
    );

    const data = await response.json().catch(() => null);

    if (!response.ok) {
        throw new Error(
            data?.message || "Unable to fetch validation trend"
        );
    }

    return data;
}

export const compareExperiments = async (
    repoName: string,
    firstExperimentId: number,
    secondExperimentId: number
): Promise<ExperimentComparison> => {
    const params = new URLSearchParams({
        first_experiment_id: String(firstExperimentId),
        second_experiment_id: String(secondExperimentId),
    });

    const response = await fetch(
        `http://localhost:8000/repositories/${encodeURIComponent(repoName)}/experiments/compare?${params}`
    );

    if (!response.ok) {
        throw new Error("Failed to compare experiments");
    }

    return response.json();
};

export interface ValidationComparisonResult {
    id: number;
    experimentId: number;
    status: string;
    totalTests: number;
    failures: number;
    errors: number;
    skipped: number;
    durationMillis: number | null;
    startedAt: string | null;
    completedAt: string | null;
    buildOutput: string | null;
    failureDetails: string | null;
}

export interface ValidationComparison {
    firstExperimentId: number;
    secondExperimentId: number;
    firstValidation: ValidationComparisonResult | null;
    secondValidation: ValidationComparisonResult | null;
}

export const compareExperimentValidations = async (
    projectId: number,
    firstExperimentId: number,
    secondExperimentId: number
): Promise<ValidationComparison> => {
    const params = new URLSearchParams({
        secondExperimentId: String(secondExperimentId),
    });

    const response = await fetch(
        `http://localhost:8080/api/projects/${projectId}/experiments/${firstExperimentId}/validations/compare?${params}`
    );

    if (!response.ok) {
        throw new Error("Failed to compare validation results.");
    }

    return response.json();
};
  
export async function getExperimentHistory(
    projectId: number,
    experimentId: number
): Promise<ExperimentEvent[]> {
    const response = await fetch(
        `${BACKEND_URL}/api/projects/${projectId}/experiments/${experimentId}/history`
    );

    const data = await response.json().catch(() => null);

    if (!response.ok) {
        throw new Error(
            data?.message || "Unable to fetch experiment history"
        );
    }

    return data;
}