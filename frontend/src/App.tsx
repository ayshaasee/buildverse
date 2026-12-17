
import { useEffect, useRef, useState } from "react";
import {
  Activity,
  AlertCircle,
  ArrowUpRight,
  Bell,
  CheckCircle2,
  ChevronDown,
  CircleDot,
  Clock3,
  Code2,
  FolderGit2,
  GitBranch,
  LayoutDashboard,

  Orbit,
  Search,
  Settings2,
  Sparkles,
  Workflow,
} from "lucide-react";


import "./App.css";

import {
    previewRepository,
    getAiHealth,
    saveProject,
    getProjects,
    getDependencyGraph,
    getRepositorySummary,
    generateChangePlan,
    getExperiments,
    getValidationHistory,
    runExperimentValidation,
    createExperiment,
    deleteExperiment,
    updateExperimentApproval,
    downloadExperimentPatch,
    resetExperiment,
    getExperiment,
    getExperimentHistory,
    getExperimentAnalytics,
    getExperimentValidationTrend,
    createAgentRun,
    executeAgentRun,
    runAutonomousPatchValidation,
    getAgentRun,
    generateAgentRunPatches,
    getAgentRunPatches,
    approveGeneratedPatch,
    rejectGeneratedPatch,
    applyGeneratedPatch,
    getAgentRuns,
    deleteAgentRun,
    type AgentPatchResponse,
    type AgentRunResponse,
    type ExperimentValidationTrend,
    type ExperimentAnalytics,
    type ExperimentEvent,
    type Experiment,
    type ValidationResult,
    type AiHealth,
    type RepositoryPreview,
    type Project,
    type DependencyGraph as DependencyGraphData,
    type RepositorySummary,
    type DependencyNode,
    type ChangePlan,
    type CodePatch,
    type CodePatchResponse,
} from "./services/api";

import DependencyGraph from "./components/DependencyGraph";
import ExperimentDiffViewer from "./components/ExperimentDiffViewer";
import ExperimentComparison from "./components/ExperimentComparison";
import ValidationComparison from "./components/ValidationComparison";
import ExperimentTimeline from "./components/ExperimentTimeline";

function App() {

    function formatAgentRunError(error: string): string {
        const jsonStart = error.indexOf("{");

        if (jsonStart === -1) {
            return error;
        }

        try {
            const parsed = JSON.parse(error.slice(jsonStart));
            const detail = parsed.detail;

            if (typeof detail === "object" && detail !== null) {
                const code = detail.error;
                const message = detail.message;

                if (typeof message === "string") {
                    return typeof code === "string"
                        ? `${code}: ${message}`
                        : message;
                }
            }

            if (typeof detail === "string") {
                return detail;
            }
        } catch {
            return error;
        }

        return error;
    }


    function parseValidationReport(report: string) {
        const getValue = (label: string) => {
            const match = report.match(
                new RegExp(`${label}:\\s*(.+)`)
            );
            return match ? match[1].trim() : "—";
        };

        return {
            status: getValue("Final validation status"),
            validationAttempts: getValue("Validation attempts"),
            correctionAttempts: getValue("Correction attempts"),
            maxCorrectionAttempts: getValue("Maximum correction attempts"),
            totalTests: getValue("Total tests"),
            failures: getValue("Failures"),
            errors: getValue("Errors"),
            skipped: getValue("Skipped"),
        };
    }

  const [projects, setProjects] = useState<Project[]>([]);
  const [projectsLoading, setProjectsLoading] = useState(true);
  const [projectsError, setProjectsError] = useState("");
  const [aiHealth, setAiHealth] = useState<AiHealth | null>(null);
  const [error, setError] = useState("");
    const [experimentAnalytics, setExperimentAnalytics] =
        useState<ExperimentAnalytics | null>(null);
    const [validationTrend, setValidationTrend] =
        useState<ExperimentValidationTrend[]>([]);

    const [trendLoading, setTrendLoading] = useState(false);
    const [patchValidationReport, setPatchValidationReport] = useState("");
    const [trendError, setTrendError] = useState("");
    const [analyticsLoading, setAnalyticsLoading] = useState(false);

    const [analyticsError, setAnalyticsError] = useState("");

const [repoUrl, setRepoUrl] = useState("");
const [repository, setRepository] =
  useState<RepositoryPreview | null>(null);
const [repoLoading, setRepoLoading] = useState(false);
const [repoError, setRepoError] = useState("");
const [selectedProject, setSelectedProject] = useState("");
const [selectedProjectId, setSelectedProjectId] = useState<number | null>(null);
    const [activeProjectView, setActiveProjectView] = useState<
        "architecture" | "agent-runs"
    >("architecture");
    const [selectedRepoName, setSelectedRepoName] = useState("");
const [dependencyGraph, setDependencyGraph] =
  useState<DependencyGraphData | null>(null);
const [graphLoading, setGraphLoading] = useState(false);
const [graphError, setGraphError] = useState("");
    const [selectedNode, setSelectedNode] =
        useState<DependencyNode | null>(null);
    const [agentRuns, setAgentRuns] = useState<AgentRunResponse[]>([]);
    const [agentRunsLoading, setAgentRunsLoading] = useState(false);
    const [agentRunsError, setAgentRunsError] = useState("");
    const [expandedAgentRunId, setExpandedAgentRunId] = useState<number | null>(null);
    const [agentRunPatches, setAgentRunPatches] = useState<
        Record<number, AgentPatchResponse | null>
    >({});
    const [agentRunPatchLoading, setAgentRunPatchLoading] =
        useState<number | null>(null);
    const [agentRunPatchErrors, setAgentRunPatchErrors] =
        useState<Record<number, string>>({});
    const [deletingAgentRunId, setDeletingAgentRunId] = useState<number | null>(null);
    const [agentRunDeleteError, setAgentRunDeleteError] = useState("");
    const [aiSummary, setAiSummary] =
        useState<RepositorySummary | null>(null);
    const [experiments, setExperiments] = useState<Experiment[]>([]);
    const [showCreateExperiment, setShowCreateExperiment] = useState(false);
    const [newExperimentName, setNewExperimentName] = useState("");
    const [creatingExperiment, setCreatingExperiment] = useState(false);
    const createExperimentInProgress = useRef(false);
    const [newExperimentDescription, setNewExperimentDescription] = useState("");
    const [selectedExperimentId, setSelectedExperimentId] = useState<number | "">("");
    const [selectedExperiment, setSelectedExperiment] =
        useState<Experiment | null>(null);
    const createExperimentKey = useRef<string | null>(null);
    const [resetLoading, setResetLoading] = useState(false);
    const [showResetConfirmation, setShowResetConfirmation] = useState(false);
    const [experimentEvents, setExperimentEvents] = useState<ExperimentEvent[]>([]);
    const [historyLoading, setHistoryLoading] = useState(false);
    const [historyError, setHistoryError] = useState("");
    const [approvalComment, setApprovalComment] = useState("");
    const [approvalLoading, setApprovalLoading] = useState(false);
    const [validationHistory, setValidationHistory] = useState<ValidationResult[]>([]);
    const [validationLoading, setValidationLoading] = useState(false);
    const [validationRunning, setValidationRunning] = useState(false);
    const [validationFirstId, setValidationFirstId] = useState<number | "">("");
    const [validationSecondId, setValidationSecondId] = useState<number | "">("");
    const [validationError, setValidationError] = useState("");
    const [summaryLoading, setSummaryLoading] = useState(false);
    const [summaryError, setSummaryError] = useState("");
    // AI Change Planning
    const [featureRequest, setFeatureRequest] = useState("");
    const [changePlan, setChangePlan] = useState<ChangePlan | null>(null);
    const [planLoading, setPlanLoading] = useState(false);
    const [planError, setPlanError] = useState("");
    // AI Code Patch Generation
    const [codePatches, setCodePatches] =
        useState<CodePatchResponse | null>(null);
    const [approvalStatus, setApprovalStatus] = useState("");
    const [approvalError, setApprovalError] = useState("");


    const [patchLoading, setPatchLoading] = useState(false);
    const [patchError, setPatchError] = useState("");
    const [selectedPatch, setSelectedPatch] =
        useState<CodePatch | null>(null);

    const [currentAgentRunId, setCurrentAgentRunId] =
        useState<number | null>(null);

    const [currentPatchId, setCurrentPatchId] =
        useState<number | null>(null);
    const [patchValidationRunning, setPatchValidationRunning] = useState(false);
    const [patchValidationStatus, setPatchValidationStatus] = useState("");
    const [patchValidationError, setPatchValidationError] = useState("");
    const [patchExportLoading, setPatchExportLoading] = useState(false);
    const delay = (ms: number) =>
        new Promise((resolve) => setTimeout(resolve, ms));

async function loadProjects() {
  try {
    setProjectsLoading(true);
    setProjectsError("");

    const data = await getProjects();
    setProjects(data);
  } catch (error) {
    setProjectsError(
      error instanceof Error
        ? error.message
        : "Unable to load projects"
    );
  } finally {
    setProjectsLoading(false);
  }
}
useEffect(() => {
  loadProjects();
}, []);


    useEffect(() => {
        if (!selectedProjectId || !selectedExperiment) {
            setExperimentEvents([]);
            return;
        }

        let cancelled = false;

        const loadHistory = async () => {
            try {
                setHistoryLoading(true);
                setHistoryError("");

                const events = await getExperimentHistory(
                    selectedProjectId,
                    selectedExperiment.id
                );

                if (!cancelled) {
                    setExperimentEvents(events);
                }
            } catch (error) {
                if (!cancelled) {
                    setHistoryError(
                        error instanceof Error
                            ? error.message
                            : "Unable to load experiment history"
                    );
                }
            } finally {
                if (!cancelled) {
                    setHistoryLoading(false);
                }
            }
        };

        loadHistory();

        return () => {
            cancelled = true;
        };
    }, [selectedProjectId, selectedExperiment?.id]);


    useEffect(() => {
        if (selectedProjectId === null) {
            setValidationTrend([]);
            return;
        }

        let cancelled = false;


        async function loadValidationTrend() {
            try {
                setTrendLoading(true);
                setTrendError("");

                const data = await getExperimentValidationTrend(
                    selectedProjectId!
                );

                if (!cancelled) {
                    setValidationTrend(data);
                }
            } catch (error) {
                if (!cancelled) {
                    setTrendError(
                        error instanceof Error
                            ? error.message
                            : "Unable to load validation trend"
                    );
                }
            } finally {
                if (!cancelled) {
                    setTrendLoading(false);
                }
            }
        }

        loadValidationTrend();

        return () => {
            cancelled = true;
        };
    }, [selectedProjectId]);

    useEffect(() => {
        if (selectedProjectId === null) {
            setAgentRuns([]);
            return;
        }

        let cancelled = false;

        async function loadAgentRuns() {
            try {
                setAgentRunsLoading(true);
                setAgentRunsError("");

                const data = await getAgentRuns(selectedProjectId!);

                if (!cancelled) {
                    setAgentRuns(data);
                }
            } catch (error) {
                if (!cancelled) {
                    setAgentRunsError(
                        error instanceof Error
                            ? error.message
                            : "Unable to load Agent Runs"
                    );
                }
            } finally {
                if (!cancelled) {
                    setAgentRunsLoading(false);
                }
            }
        }

        loadAgentRuns();

        return () => {
            cancelled = true;
        };
    }, [selectedProjectId]);

    useEffect(() => {
        if (selectedProjectId === null) {
            setExperimentAnalytics(null);
            return;
        }

        let cancelled = false;

        async function loadAnalytics() {
            try {
                setAnalyticsLoading(true);
                setAnalyticsError("");

                const data = await getExperimentAnalytics(selectedProjectId!);

                if (!cancelled) {
                    setExperimentAnalytics(data);
                }
            } catch (error) {
                if (!cancelled) {
                    setAnalyticsError(
                        error instanceof Error
                            ? error.message
                            : "Unable to load analytics"
                    );
                }
            } finally {
                if (!cancelled) {
                    setAnalyticsLoading(false);
                }
            }
        }

        loadAnalytics();

        return () => {
            cancelled = true;
        };
    }, [selectedProjectId]);

async function handleRepositorySubmit(
  event: React.FormEvent<HTMLFormElement>
) {
  event.preventDefault();

  setRepoLoading(true);
  setRepoError("");
  setRepository(null);

  try {
    const result = await previewRepository(repoUrl);

await saveProject(result);

setRepository(result);
await loadProjects();
  } catch (error) {
    setRepoError(
      error instanceof Error
        ? error.message
        : "Something went wrong"
    );
  } finally {
    setRepoLoading(false);
  }
}

    async function handleViewArchitecture(project: Project) {

        setActiveProjectView("architecture");
        const projectName = project.name;

        setSelectedProject(projectName);
        setSelectedProjectId(project.id);
        setSelectedRepoName(project.fullName.split("/").pop() || project.name);
        setSelectedNode(null);

        setExperiments([]);
        setSelectedExperimentId("");
        setValidationHistory([]);
        setValidationError("");

        setDependencyGraph(null);
        setAiSummary(null);

        setGraphError("");
        setSummaryError("");

        setGraphLoading(true);
        setSummaryLoading(true);

        const graphRequest = getDependencyGraph(projectName)
            .then((graph) => {
                setDependencyGraph(graph);
            })
            .catch((error) => {
                setGraphError(
                    error instanceof Error
                        ? error.message
                        : "Unable to load architecture"
                );
            })
            .finally(() => {
                setGraphLoading(false);
            });

        const summaryRequest = getRepositorySummary(projectName)
            .then((data) => {
                setAiSummary(data.summary);
            })
            .catch((error) => {
                setSummaryError(
                    error instanceof Error
                        ? error.message
                        : "Unable to generate AI summary"
                );
            })
            .finally(() => {
                setSummaryLoading(false);
            });

        await Promise.all([graphRequest, summaryRequest]);
    }

    function handleViewAgentRuns(project: Project) {
        setSelectedProject(project.name);
        setSelectedProjectId(project.id);
        setSelectedRepoName(
            project.fullName.split("/").pop() || project.name
        );

        setSelectedNode(null);
        setActiveProjectView("agent-runs");
        setExpandedAgentRunId(null);
    }

    const handleToggleAgentRunDetails = async (runId: number) => {
        if (expandedAgentRunId === runId) {
            setExpandedAgentRunId(null);
            return;
        }

        setExpandedAgentRunId(runId);

        // Don't fetch again if this run's patch is already loaded.
        if (agentRunPatches[runId] !== undefined) {
            return;
        }

        if (selectedProjectId === null) return;

        try {
            setAgentRunPatchLoading(runId);
            setAgentRunPatchErrors((prev) => ({
                ...prev,
                [runId]: "",
            }));

            const patch = await getAgentRunPatches(selectedProjectId, runId);

            setAgentRunPatches((prev) => ({
                ...prev,
                [runId]: patch,
            }));
        } catch (error) {
            setAgentRunPatchErrors((prev) => ({
                ...prev,
                [runId]:
                    error instanceof Error
                        ? error.message
                        : "Unable to load patch information",
            }));
        } finally {
            setAgentRunPatchLoading(null);
        }
    };

    async function handleDeleteAgentRun(runId: number) {
        if (selectedProjectId === null) return;

        const confirmed = window.confirm(
            `Delete Agent Run #${runId}? Its execution steps and generated patches will also be deleted. The linked experiment and workspace will remain. This cannot be undone.`
        );

        if (!confirmed) return;

        try {
            setDeletingAgentRunId(runId);
            setAgentRunDeleteError("");

            await deleteAgentRun(selectedProjectId, runId);

            setAgentRuns(prev => prev.filter(run => run.id !== runId));

            setAgentRunPatches(prev => {
                const next = { ...prev };
                delete next[runId];
                return next;
            });

            setAgentRunPatchErrors(prev => {
                const next = { ...prev };
                delete next[runId];
                return next;
            });

            if (expandedAgentRunId === runId) {
                setExpandedAgentRunId(null);
            }
        } catch (error) {
            setAgentRunDeleteError(
                error instanceof Error ? error.message : "Unable to delete Agent Run."
            );
        } finally {
            setDeletingAgentRunId(null);
        }
    }

    // Generate AI Change Plan
    async function handleGeneratePlan(
        event: React.FormEvent<HTMLFormElement>
    ) {
        event.preventDefault();

        if (!selectedProject || !featureRequest.trim()) {
            return;
        }

        setPlanLoading(true);
        setPlanError("");
        setChangePlan(null);

        try {
            const response = await generateChangePlan(
                selectedProject,
                featureRequest.trim()
            );

            setChangePlan(response.plan);
        } catch (error) {
            setPlanError(
                error instanceof Error
                    ? error.message
                    : "Unable to generate change plan"
            );
        } finally {
            setPlanLoading(false);
        }
    }

    async function handleValidateGeneratedPatch() {
        if (
            selectedProjectId === null ||
            currentAgentRunId === null ||
            currentPatchId === null
        ) {
            setPatchValidationError("Generate a code patch first.");
            return;
        }

        if (
            patchValidationRunning ||
            patchValidationStatus === "PASSED" ||
            patchValidationStatus === "AUTONOMOUS_RUNNING"
        ) {
            return;
        }

        setPatchValidationRunning(true);
        setPatchValidationError("");
        setPatchValidationStatus("");

        try {
            await runAutonomousPatchValidation(
                selectedProjectId,
                currentAgentRunId,
                currentPatchId
            );

            // Poll until validation finishes.
            for (let attempt = 0; attempt < 180; attempt++) {
                await delay(2000);

                const run = await getAgentRun(
                    selectedProjectId,
                    currentAgentRunId
                );

                setPatchValidationStatus(run.status);

                if (run.status === "PATCHES_READY") {
                    setPatchValidationStatus("PASSED");
                    setPatchValidationReport(run.finalReport ?? "");
                    return;
                }

                if (run.status === "FAILED") {
                    throw new Error(
                        run.errorMessage || "Autonomous validation failed."
                    );
                }
            }

            throw new Error("Validation timed out. Check the backend run status.");
        } catch (error) {
            setPatchValidationError(
                error instanceof Error
                    ? error.message
                    : "Autonomous validation failed."
            );
        } finally {
            setPatchValidationRunning(false);
        }
    }

    async function handleApproveGeneratedPatch() {
        if (
            selectedProjectId === null ||
            currentAgentRunId === null ||
            currentPatchId === null
        ) return;

        setApprovalLoading(true);
        setApprovalError("");

        try {
            await approveGeneratedPatch(
                selectedProjectId,
                currentAgentRunId,
                currentPatchId,
                approvalComment
            );

            setApprovalStatus("APPROVED");
        } catch (error) {
            setApprovalError(
                error instanceof Error ? error.message : "Approval failed."
            );
        } finally {
            setApprovalLoading(false);
        }
    }

    async function handleRejectGeneratedPatch() {
        if (
            selectedProjectId === null ||
            currentAgentRunId === null ||
            currentPatchId === null
        ) return;

        setApprovalLoading(true);
        setApprovalError("");

        try {
            await rejectGeneratedPatch(
                selectedProjectId,
                currentAgentRunId,
                currentPatchId,
                approvalComment
            );

            setApprovalStatus("REJECTED");
        } catch (error) {
            setApprovalError(
                error instanceof Error ? error.message : "Rejection failed."
            );
        } finally {
            setApprovalLoading(false);
        }
    }

    async function handleApplyGeneratedPatch() {
        if (
            selectedProjectId === null ||
            currentAgentRunId === null ||
            currentPatchId === null
        ) return;

        if (approvalStatus !== "APPROVED") {
            setApprovalError("Approve the patch before applying it.");
            return;
        }

        setApprovalLoading(true);
        setApprovalError("");

        try {
            await applyGeneratedPatch(
                selectedProjectId,
                currentAgentRunId,
                currentPatchId
            );

            setApprovalStatus("APPLIED");
        } catch (error) {
            setApprovalError(
                error instanceof Error
                    ? error.message
                    : "Patch application failed."
            );
        } finally {
            setApprovalLoading(false);
        }
    }

    async function handleGenerateCodePatches() {

        if (!selectedProjectId) {
            setPatchError("DEBUG: selectedProjectId is missing.");
            return;
        }

        if (selectedExperimentId === "") {
            setPatchError("DEBUG: selectedExperimentId is missing.");
            return;
        }

        if (!featureRequest.trim()) {
            setPatchError("DEBUG: featureRequest is empty.");
            return;
        }

        console.log({
            selectedProjectId,
            selectedExperimentId,
            featureRequest
        });

        setPatchLoading(true);
        setPatchError("");
        setCodePatches(null);
        setSelectedPatch(null);
        setCurrentAgentRunId(null);
        setCurrentPatchId(null);

        try {
            // STEP 1: Create an AgentRun linked to the selected experiment.
            const run = await createAgentRun(
                selectedProjectId,
                featureRequest.trim(),
                selectedExperimentId
            );

            // STEP 2: Start asynchronous agent execution.
            await executeAgentRun(selectedProjectId, run.id);

            // STEP 3: Wait for implementation plan and experiment setup.
            let currentRun: AgentRunResponse | null = null;

            for (let attempt = 0; attempt < 180; attempt++) {
                await delay(2000);

                currentRun = await getAgentRun(
                    selectedProjectId,
                    run.id
                );

                if (currentRun.status === "READY_FOR_PATCHING") {
                    break;
                }

                if (currentRun.status === "FAILED") {
                    throw new Error(
                        currentRun.errorMessage || "Agent execution failed."
                    );
                }
            }

            if (currentRun?.status !== "READY_FOR_PATCHING") {
                throw new Error(
                    "Agent execution timed out. Please check the AgentRun status."
                );
            }

            // STEP 4: Generate and persist AgentPatch.
            await generateAgentRunPatches(
                selectedProjectId,
                run.id
            );

            // STEP 5: Wait until patch generation finishes.
            let patchReady = false;

            for (let attempt = 0; attempt < 180; attempt++) {
                await delay(2000);

                currentRun = await getAgentRun(
                    selectedProjectId,
                    run.id
                );

                if (currentRun.status === "PATCHES_READY") {
                    patchReady = true;
                    break;
                }

                if (currentRun.status === "FAILED") {
                    throw new Error(
                        currentRun.errorMessage || "Patch generation failed."
                    );
                }
            }

            if (!patchReady) {
                throw new Error(
                    "Patch generation timed out. Please check the AgentRun status."
                );
            }

            // STEP 6: Retrieve the persisted patch from the database.
            const response = await getAgentRunPatches(
                selectedProjectId,
                run.id
            );

            setCurrentAgentRunId(run.id);
            setCurrentPatchId(response.patchId);

            if (!response.patches?.changes?.length) {
                throw new Error("No code changes were generated.");
            }

            // STEP 7: Display the existing code preview.
            setCodePatches({
                repository: selectedProject,
                feature_request: featureRequest.trim(),
                status: response.status,
                patches: response.patches
            });

            setSelectedPatch(response.patches.changes[0]);

        } catch (error) {
            setPatchError(
                error instanceof Error
                    ? error.message
                    : "Unable to generate code changes."
            );
        } finally {
            setPatchLoading(false);
        }
    }



    function formatPlanItem(item: unknown) {
        if (typeof item === "string") {
            return item;
        }

        if (item && typeof item === "object") {
            const data = item as Record<string, unknown>;

            const title =
                data.name ?? data.file ?? data.title ?? "Details";

            const description =
                data.reason ?? data.purpose ?? data.description ?? "";

            return (
                <>
                    <strong>{String(title)}</strong>
                    {description && (
                        <span> — {String(description)}</span>
                    )}
                </>
            );
        }

        return String(item ?? "");
    }


    interface DiffRow {
        oldLine: number | null;
        newLine: number | null;
        oldContent: string;
        newContent: string;
        type: "added" | "removed" | "changed" | "unchanged";
    }

    function buildSideBySideDiff(
        original: string,
        updated: string
    ): DiffRow[] {
        const oldLines = original.split("\n");
        const newLines = updated.split("\n");

        const diffRows: DiffRow[] = [];
        const maxLines = Math.max(oldLines.length, newLines.length);

        for (let i = 0; i < maxLines; i++) {
            const oldContent = oldLines[i] ?? "";
            const newContent = newLines[i] ?? "";

            if (i >= oldLines.length) {
                diffRows.push({
                    oldLine: null,
                    newLine: i + 1,
                    oldContent: "",
                    newContent,
                    type: "added"
                });
            } else if (i >= newLines.length) {
                diffRows.push({
                    oldLine: i + 1,
                    newLine: null,
                    oldContent,
                    newContent: "",
                    type: "removed"
                });
            } else {
                diffRows.push({
                    oldLine: i + 1,
                    newLine: i + 1,
                    oldContent,
                    newContent,
                    type: oldContent === newContent ? "unchanged" : "changed"
                });
            }
        }

        return diffRows;
    }

    const refreshExperimentHistory = async (experimentId: number) => {
        if (!selectedProjectId) return;

        try {
            const events = await getExperimentHistory(
                selectedProjectId,
                experimentId
            );

            setExperimentEvents(events);
        } catch (error) {
            console.error("Unable to refresh experiment history:", error);
        }
    };


  useEffect(() => {
    getAiHealth()
      .then((data) => {
        setAiHealth(data);
        setError("");
      })
      .catch(() => {
        setError("Unable to reach the AI service");
      });
  }, []);

    useEffect(() => {
        if (selectedProjectId === null) return;

        async function loadExperiments() {
            try {
                const data = await getExperiments(selectedProjectId!);
                setExperiments(data);
            } catch (error) {
                setValidationError(
                    error instanceof Error
                        ? error.message
                        : "Unable to load experiments"
                );
            }
        }

        loadExperiments();
    }, [selectedProjectId]);

    useEffect(() => {
        if (selectedProjectId === null || selectedExperimentId === "") {
            setValidationHistory([]);
            return;
        }

        async function loadValidationHistory() {
            setValidationLoading(true);
            setValidationError("");

            try {
                const data = await getValidationHistory(
                    selectedProjectId!,
                    selectedExperimentId as number
                );
                setValidationHistory(data);
            } catch (error) {
                setValidationError(
                    error instanceof Error
                        ? error.message
                        : "Unable to load validation history"
                );
            } finally {
                setValidationLoading(false);
            }
        }

        loadValidationHistory();
    }, [selectedProjectId, selectedExperimentId]);


    async function handleRunValidation() {
        if (
            selectedProjectId === null ||
            selectedExperimentId === "" ||
            !selectedRepoName
        ) {
            setValidationError("Please select a project and experiment.");
            return;
        }

        setValidationRunning(true);
        setValidationError("");

        try {
            await runExperimentValidation(
                selectedProjectId,
                selectedExperimentId,
                selectedRepoName
            );

            const history = await getValidationHistory(
                selectedProjectId,
                selectedExperimentId
            );

            setValidationHistory(history);
            const trend = await getExperimentValidationTrend(selectedProjectId);
            setValidationTrend(trend);
            await refreshExperimentHistory(Number(selectedExperimentId));

        } catch (error) {
            setValidationError(
                error instanceof Error
                    ? error.message
                    : "Unable to run validation"
            );
        } finally {
            setValidationRunning(false);
        }
    }

    async function handleCreateExperiment() {
        if (createExperimentInProgress.current) return;

        if (selectedProjectId === null) {
            setValidationError("Please select a project first.");
            return;
        }

        if (!newExperimentName.trim()) {
            setValidationError("Please enter an experiment name.");
            return;
        }

        createExperimentInProgress.current = true;
        setCreatingExperiment(true);

        try {
            setValidationError("");

            if (!createExperimentKey.current) {
                createExperimentKey.current = crypto.randomUUID();
            }

            await createExperiment(
                selectedProjectId,
                newExperimentName.trim(),
                newExperimentDescription.trim(),
                createExperimentKey.current
            );

            createExperimentKey.current = null;

            const updatedExperiments = await getExperiments(selectedProjectId);
            setExperiments(updatedExperiments);

            setNewExperimentName("");
            setNewExperimentDescription("");
            setShowCreateExperiment(false);
        } catch (error) {
            setValidationError(
                error instanceof Error
                    ? error.message
                    : "Unable to create experiment"
            );
        } finally {
            createExperimentInProgress.current = false;
            setCreatingExperiment(false);
        }
    }


    async function handleDeleteExperiment(experimentId: number) {
        if (selectedProjectId === null) {
            return;
        }

        const confirmed = window.confirm(
            "Are you sure you want to delete this experiment? This action cannot be undone."
        );

        if (!confirmed) return;

        try {
            setValidationError("");

            await deleteExperiment(selectedProjectId, experimentId);

            const updatedExperiments = await getExperiments(selectedProjectId);
            setExperiments(updatedExperiments);

            if (selectedExperiment?.id === experimentId) {
                setSelectedExperiment(null);
            }

            if (selectedExperimentId === experimentId) {
                setSelectedExperimentId("");
                setValidationHistory([]);
            }
        } catch (error) {
            setValidationError(
                error instanceof Error
                    ? error.message
                    : "Unable to delete experiment"
            );
        }
    }

    async function handleExperimentApproval(
        experimentId: number,
        decision: "APPROVED" | "REJECTED"
    ) {
        if (selectedProjectId === null) {
            return;
        }

        if (!approvalComment.trim()) {
            setValidationError("Please enter an approval or rejection comment.");
            return;
        }

        try {
            setApprovalLoading(true);
            setValidationError("");

            await updateExperimentApproval(
                selectedProjectId,
                experimentId,
                decision,
                approvalComment
            );

            await refreshExperimentHistory(experimentId);

            const updatedExperiments = await getExperiments(selectedProjectId);
            setExperiments(updatedExperiments);

            const updatedExperiment = updatedExperiments.find(
                (experiment) => experiment.id === experimentId
            );

            if (updatedExperiment) {
                setSelectedExperiment(updatedExperiment);
                setSelectedExperimentId(updatedExperiment.id);
            }

            setApprovalComment("");
        } catch (error) {
            setValidationError(
                error instanceof Error
                    ? error.message
                    : "Unable to update experiment approval"
            );
        } finally {
            setApprovalLoading(false);
        }
    }

    const handleDownloadPatch = async (experimentId: number) => {
        if (!selectedProjectId) return;

        try {
            setPatchExportLoading(true);
            setValidationError("");

            await downloadExperimentPatch(selectedProjectId, experimentId);

            await refreshExperimentHistory(experimentId);

        } catch (error) {
            setValidationError(
                error instanceof Error
                    ? error.message
                    : "Unable to download experiment patch"
            );
        } finally {
            setPatchExportLoading(false);
        }
    };
    const handleResetExperiment = async () => {
        if (!selectedProjectId || !selectedExperiment) return;

        try {
            setResetLoading(true);
            setValidationError("");

            const experimentId = selectedExperiment.id;

            await resetExperiment(selectedProjectId, experimentId);

            const [updatedExperiment, updatedExperiments] =
                await Promise.all([
                    getExperiment(selectedProjectId, experimentId),
                    getExperiments(selectedProjectId)
                ]);

            setSelectedExperiment(updatedExperiment);
            setExperiments(updatedExperiments);
            setShowResetConfirmation(false);

            await refreshExperimentHistory(experimentId);

        } catch (error) {
            setValidationError(
                error instanceof Error
                    ? error.message
                    : "Unable to reset experiment"
            );
        } finally {
            setResetLoading(false);
        }
    };
  const isConnected = aiHealth?.status === "UP";
    // Validation Trend Chart calculations

    const chartWidth = 720;
    const chartHeight = 240;

    const chartLeft = 42;
    const chartRight = 690;
    const chartTop = 20;
    const chartBottom = 180;

    const maxTrendRuns = Math.max(
        1,
        ...validationTrend.map((item) =>
            Math.max(item.passedRuns, item.failedRuns)
        )
    );

    const chartPoints = validationTrend.map((item, index) => {
        const x = validationTrend.length <= 1
            ? (chartLeft + chartRight) / 2
            : chartLeft +
            (index / (validationTrend.length - 1)) *
            (chartRight - chartLeft);

        const passedY =
            chartBottom -
            (item.passedRuns / maxTrendRuns) *
            (chartBottom - chartTop);

        const failedY =
            chartBottom -
            (item.failedRuns / maxTrendRuns) *
            (chartBottom - chartTop);


        return {
            ...item,
            x,
            passedY,
            failedY
        };
    });

    const passedLine = chartPoints
        .map((point) => `${point.x},${point.passedY}`)
        .join(" ");

    const failedLine = chartPoints
        .map((point) => `${point.x},${point.failedY}`)
        .join(" ");

    const totalTrendPassed = validationTrend.reduce(
        (total, item) => total + item.passedRuns,
        0
    );

    const totalTrendFailed = validationTrend.reduce(
        (total, item) => total + item.failedRuns,
        0
    );

    const totalTrendRuns = totalTrendPassed + totalTrendFailed;

    const trendSuccessRate = totalTrendRuns > 0
        ? Number(((totalTrendPassed / totalTrendRuns) * 100).toFixed(1))
            : 0;


    void activeProjectView;
    const renderAgentRunsSection = (showHeader = true) => (
        <div className="agent-runs-section">
            {showHeader && (
            <div className="agent-runs-header">
                <div>
                    <span className="inspector-eyebrow">
                        <Sparkles size={14} /> AUTONOMOUS ENGINEERING
                    </span>
                    <h2>Agent Runs</h2>
                    <p>Review previous AI execution sessions and their outcomes.</p>
                </div>

                <span className="project-count">
                    {agentRuns.length} runs
                </span>

            </div>
            )}
            {agentRunDeleteError && (
                <p className="repository-error">{agentRunDeleteError}</p>
            )}
            {agentRunsLoading ? (
                <p>Loading Agent Runs...</p>
            ) : agentRunsError ? (
                <p className="repository-error">{agentRunsError}</p>
            ) : agentRuns.length === 0 ? (
                <div className="validation-empty">
                    No Agent Runs yet. Generate your first AI implementation.
                </div>
            ) : (
                <div className="agent-runs-list">
                    {agentRuns.map((run) => (
                        <div className="agent-run-card" key={run.id}>
                            <div className="agent-run-card-main">
                                <div>
                                    <span className="agent-run-id">
                                        AGENT RUN #{run.id}
                                    </span>
                                    <h3>{run.task}</h3>
                                    <p>
                                        Experiment:{" "}
                                        {run.experimentId
                                            ? `#${run.experimentId}`
                                            : "Not linked"}
                                    </p>
                                    <small>
                                        Created:{" "}
                                        {new Date(run.createdAt).toLocaleString()}
                                    </small>
                                </div>

                                <span className={`agent-run-status ${run.status.toLowerCase()}`}>
                                    {run.status.replaceAll("_", " ")}
                                </span>
                            </div>

                            {run.finalReport && (
                                <details className="agent-run-report">
                                    <summary>View validation report</summary>
                                    <pre>{run.finalReport}</pre>
                                </details>
                            )}

                            {run.errorMessage && (
                                <p className="repository-error">
                                    {formatAgentRunError(run.errorMessage)}
                                </p>
                            )}

                            <div className="agent-run-actions">
                                <button
                                    type="button"
                                    className="secondary-button"
                                    onClick={() => handleToggleAgentRunDetails(run.id)}
                                >
                                    {expandedAgentRunId === run.id ? "Hide details" : "View run details"}
                                </button>

                                <button
                                    type="button"
                                    className="agent-run-delete-button"
                                    disabled={deletingAgentRunId === run.id}
                                    onClick={() => handleDeleteAgentRun(run.id)}
                                >
                                    {deletingAgentRunId === run.id ? "Deleting..." : "Delete"}
                                </button>
                            </div>

                            {expandedAgentRunId === run.id && (
                                <div className="agent-run-details">
                                    <p><strong>Run ID:</strong> #{run.id}</p>
                                    <p><strong>Project ID:</strong> {run.projectId}</p>
                                    <p><strong>Experiment ID:</strong> {run.experimentId ?? "Not linked"}</p>
                                    <p><strong>Retry count:</strong> {run.retryCount}</p>
                                    <p><strong>Started:</strong> {run.startedAt ? new Date(run.startedAt).toLocaleString() : "Not started"}</p>
                                    <p><strong>Completed:</strong> {run.completedAt ? new Date(run.completedAt).toLocaleString() : "Not completed"}</p>
                                </div>


                            )}
                            <div className="agent-run-patch-info">
                                <h4>Generated Patch</h4>

                                {agentRunPatchLoading === run.id ? (
                                    <p>Loading patch information...</p>
                                ) : agentRunPatchErrors[run.id] ? (
                                    <p className="repository-error">
                                        {agentRunPatchErrors[run.id]}
                                    </p>
                                ) : agentRunPatches[run.id] === null ? (
                                    <p>No patch generated for this run.</p>
                                ) : agentRunPatches[run.id] ? (
                                    <>
                                        <p>
                                            <strong>Patch ID:</strong>{" "}
                                            #{agentRunPatches[run.id]!.patchId}
                                        </p>
                                        <p>
                                            <strong>Validation:</strong>{" "}
                                            {agentRunPatches[run.id]!.status}
                                        </p>
                                        <p>
                                            <strong>Review status:</strong>{" "}
                                            {agentRunPatches[run.id]!.approvalStatus}
                                        </p>
                                        <p>
                                            <strong>Total changes:</strong>{" "}
                                            {agentRunPatches[run.id]!.totalChanges}
                                        </p>
                                        <p>
                                            <strong>Review comment:</strong>{" "}
                                            {agentRunPatches[run.id]!.approvalComment || "None"}
                                        </p>
                                        <p>
                                            <strong>Approved at:</strong>{" "}
                                            {agentRunPatches[run.id]!.approvedAt
                                                ? new Date(
                                                    agentRunPatches[run.id]!.approvedAt!
                                                ).toLocaleString()
                                                : "Not approved"}
                                        </p>
                                    </>
                                ) : (
                                    <p>Patch information has not been loaded.</p>
                                )}
                            </div>
                        </div>
                    ))}
                </div>
            )}
        </div>
            );

  return (
    <div className="app-shell">
      <aside className="sidebar">
        <div className="brand">
          <div className="brand-icon">
            <Orbit size={23} strokeWidth={1.8} />
          </div>

          <div className="brand-copy">
            <span className="brand-name">buildverse</span>
            <span className="brand-caption">DEVELOPER WORKSPACE</span>
          </div>
        </div>

        <div className="workspace-switcher">
          <div className="workspace-avatar">B</div>
          <div className="workspace-info">
            <span className="workspace-label">Workspace</span>
            <span className="workspace-name">My workspace</span>
          </div>
          <ChevronDown size={15} />
        </div>

        <div className="nav-section">
          <span className="nav-heading">WORKSPACE</span>

          <nav className="nav-list">
            <a className="nav-item active" href="#overview">
              <LayoutDashboard size={17} />
              <span>Overview</span>
            </a>

            <a className="nav-item" href="#projects">
              <FolderGit2 size={17} />
              <span>Projects</span>
            </a>

            <a className="nav-item" href="#experiments">
              <GitBranch size={17} />
              <span>Experiments</span>
            </a>

            <a className="nav-item" href="#activity">
              <Activity size={17} />
              <span>Activity</span>
            </a>
          </nav>
        </div>

        <div className="sidebar-bottom">
          <div className="sidebar-note">
            <div className="note-icon">
              <Sparkles size={16} />
            </div>
            <p>Your next great idea starts with an experiment.</p>
          </div>

          <a className="nav-item" href="#settings">
            <Settings2 size={17} />
            <span>Settings</span>
          </a>

          <div className="profile">
            <div className="profile-avatar">BV</div>
            <div className="profile-info">
              <span className="profile-name">My account</span>
              <span className="profile-role">Personal workspace</span>
            </div>
            <ChevronDown size={15} />
          </div>
        </div>
      </aside>

      <main className="main-area" id="overview">
        <header className="topbar">
          <div className="breadcrumb">
            <span>Workspace</span>
            <span className="breadcrumb-slash">/</span>
            <strong>Overview</strong>
          </div>

          <div className="topbar-actions">
            <div className="search-box">
              <Search size={15} />
              <span>Search</span>
              <kbd>⌘ K</kbd>
            </div>

            <button className="icon-button" aria-label="Notifications">
              <Bell size={18} />
              <span className="notification-dot" />
            </button>

            <div className="topbar-avatar">A</div>
          </div>
        </header>

        <div className="dashboard-content">
          <section className="welcome-section">
            <div>
              <div className="eyebrow">
                <Sparkles size={14} />
                YOUR CREATIVE ENGINEERING SPACE
              </div>

              <h1>
                Good things happen
                <br />
                when you <span>experiment.</span>
              </h1>

              <p className="welcome-description">
                Bring your codebase in. Explore different possibilities.
                Build something better.
              </p>
            </div>

            <div className="welcome-decoration" aria-hidden="true">
              <div className="orbit orbit-one" />
              <div className="orbit orbit-two" />
              <div className="orbit-core">
                <Orbit size={35} />
              </div>
              <span className="orbit-star star-one">✳</span>
              <span className="orbit-star star-two">✦</span>
            </div>
          </section>

          <section className="connection-strip">
            <div className="connection-icon">
              <Workflow size={19} />
            </div>

            <div className="connection-copy">
              <strong>Buildverse engine</strong>
              <span>
                {isConnected
                  ? "Your backend and AI service are communicating."
                  : error || "Checking service connection..."}
              </span>
            </div>

            <div className={`connection-status ${isConnected ? "online" : error ? "offline" : "checking"}`}>
              {isConnected ? (
                <CheckCircle2 size={15} />
              ) : (
                <AlertCircle size={15} />
              )}
              {isConnected ? "Connected" : error ? "Unavailable" : "Checking"}
            </div>
          </section>

                  {activeProjectView !== "agent-runs" && (
                      <>
                  <section className="section-heading" id="projects">
                      <div>
                          <h2>Your projects</h2>
                          <p>Your codebases will find their home here.</p>
                      </div>

                      <div className="project-count">
                          <CircleDot size={13} />
                          {projects.length} projects
                      </div>

                      <button
                          type="button"
                          className="primary-button"
                          onClick={() => {
                              console.log("Connect button clicked");

                              document
                                  .getElementById("repository-connection-form")
                                  ?.scrollIntoView({ behavior: "smooth", block: "center" });
                          }}
                      >
                          <GitBranch size={17} />
                          Connect repository
                          <ArrowUpRight size={16} />
                      </button>
                  </section>

          <section className={`empty-project-card ${projects.length > 0 ? "has-projects" : ""}`}>
            {projects.length === 0 && (
  <div className="empty-illustration">
              <div className="illustration-back back-one" />
              <div className="illustration-back back-two" />

              <div className="illustration-window">
                <div className="window-dots">
                  <i />
                  <i />
                  <i />
                </div>


                <div className="window-content">
                  <div className="window-line line-long" />
                  <div className="window-line line-short" />
                  <div className="window-branch">
                    <span />
                    <span />
                    <span />
                  </div>
                </div>
              </div>


              <div className="illustration-spark spark-left">✦</div>
              <div className="illustration-spark spark-right">✳</div>

            </div>
            )}

{projectsLoading ? (
  <div className="empty-copy">
    <p>Loading your projects...</p>
  </div>
) : projectsError ? (
  <div className="empty-copy">
    <p>{projectsError}</p>
    <button onClick={loadProjects}>Try again</button>
  </div>
) : projects.length > 0 ? (
  <div className="projects-grid">
    {projects.map((project) => (
      <div className="project-card" key={project.id}>
        <div className="project-card-top">
          <GitBranch size={20} />
          <span>{project.language || "Unknown language"}</span>
        </div>

        <h3>{project.name}</h3>

        <p>{project.description || "No description available."}</p>

        <div className="project-card-meta">
          <span>★ {project.stars}</span>
          <span>{project.forks} forks</span>
          <span>{project.defaultBranch}</span>
        </div>

        <a
          href={project.htmlUrl}
          target="_blank"
          rel="noreferrer"
        >
          View repository ↗
        </a>
            <button
                type="button"
                className="primary-button"
                onClick={() => handleViewArchitecture(project)}
                disabled={graphLoading}
            >
                View Architecture
            </button>

            <button
                type="button"
                className="secondary-button agent-runs-button"
                onClick={() => handleViewAgentRuns(project)}
            >
                <Sparkles size={15} />
                Agent Runs
            </button>
      </div>
    ))}
  </div>
) : (
  <div className="empty-copy">
    <div className="empty-tag">
      <Code2 size={13} />
      A FRESH START
    </div>

    <h3>Every great build starts somewhere.</h3>

    <p>
      Connect a GitHub repository to let Buildverse understand
      your codebase. Then start creating alternative versions
      of your ideas.
    </p>
  </div>
)}
<div id="repository-connection-form">
  <form className="repository-form" onSubmit={handleRepositorySubmit}>
    <input
      type="url"
      placeholder="https://github.com/owner/repository"
      value={repoUrl}
      onChange={(e) => setRepoUrl(e.target.value)}
      required
    />

    <button
      className="primary-button"
      type="submit"
      disabled={repoLoading}
    >
      <GitBranch size={17} />
      {repoLoading ? "Connecting..." : "Connect repository"}
      <ArrowUpRight size={16} />
    </button>
  </form>

  {repoError && <p className="repository-error">{repoError}</p>}

  {repository && (
    <div className="repository-result">
      <strong>{repository.fullName}</strong>
      <p>Repository connected successfully.</p>
    </div>
  )}
</div>

</section>
</>
                  )}

{selectedProject && (
    <section
    className={`architecture-section ${
        activeProjectView === "agent-runs" ? "agent-runs-page" : ""
    }`}
>
        {activeProjectView === "agent-runs" ? (
            <>
                <div className="section-heading">
                    <div>
                        <h2>Agent Runs</h2>
                        <p>Execution history for {selectedProject}</p>
                    </div>

                    <button
                        type="button"
                        className="secondary-button"
                        onClick={() => {
                            const project = projects.find(
                                (item) => item.id === selectedProjectId
                            );

                            if (project) {
                                handleViewArchitecture(project);
                            }
                        }}
                    >
                        Back to Architecture
                    </button>
                </div>

                {renderAgentRunsSection()}
            </>
        ) : (
            <>
    {/* Architecture Explorer Heading */}
    <div className="section-heading">
      <div>
        <h2>Architecture explorer</h2>
        <p>Exploring {selectedProject}</p>
      </div>
    </div>

    {renderAgentRunsSection()}

    {/* AI Repository Summary */}
    <div className="ai-summary-section">

      <div className="ai-summary-heading">
        <div>
          <span className="inspector-eyebrow">
            <Sparkles size={14} /> BUILT WITH AI
          </span>
          <h2>Repository intelligence</h2>
          <p>Understand your codebase with AI-powered analysis.</p>
        </div>
      </div>

      {summaryLoading && (
        <p>Analyzing your repository...</p>
      )}

      {summaryError && (
        <p className="repository-error">{summaryError}</p>
      )}

      {aiSummary && (
        <div className="ai-summary-content">

          <div className="summary-card">
            <h3>Project overview</h3>
            <p>{aiSummary.project_overview}</p>
          </div>

          <div className="summary-card">
            <h3>Architecture</h3>
            <p>{aiSummary.architecture}</p>
          </div>

          <div className="summary-card">
            <h3>Technologies</h3>
            <div className="summary-list">
              {aiSummary.technologies.map((tech, index) => (
                <div className="summary-item" key={index}>
                  <strong>{tech.name}</strong>
                  <p>{tech.purpose}</p>
                </div>
              ))}
            </div>
          </div>

          <div className="summary-card">
            <h3>Modules</h3>
            <div className="summary-list">
              {aiSummary.modules.map((module, index) => (
                <div className="summary-item" key={index}>
                  <strong>{module.name}</strong>
                  <p>{module.responsibility}</p>
                </div>
              ))}
            </div>
          </div>

          <div className="summary-card">
            <h3>Important dependencies</h3>
            <div className="summary-list">
              {aiSummary.important_dependencies.map((dependency, index) => (
                <div className="summary-item" key={index}>
                  <strong>{dependency.source.split(".").pop()}</strong>
                  <p>
                    {dependency.relationship} →{" "}
                    {dependency.target.split(".").pop()}
                  </p>
                </div>
              ))}
            </div>
          </div>

          <div className="summary-card">
            <h3>AI observations</h3>
            <ul>
              {aiSummary.observations.map((observation, index) => (
                <li key={index}>{observation}</li>
              ))}
            </ul>
          </div>

        </div>
      )}
    </div>

        {/* AI Change Planner */}
    <div className="change-planner-section">

        <div className="change-planner-heading">
            <div>
                <span className="inspector-eyebrow">
                    <Sparkles size={14} /> EXPLORE POSSIBILITIES
                </span>

                <h2>AI Change Planner</h2>

                <p>
                    Describe a feature you want to build.
                    Buildverse will analyze your codebase and
                    create an implementation plan.
                </p>
            </div>
        </div>

        <form
            className="change-planner-form"
            onSubmit={handleGeneratePlan}
        >
            <label htmlFor="feature-request">
                What would you like to build?
            </label>

            <textarea
                id="feature-request"
                value={featureRequest}
                onChange={(e) => setFeatureRequest(e.target.value)}
                placeholder="Example: Add an appointment booking feature that allows pet owners to schedule visits for their pets..."
                rows={4}
                required
                maxLength={3000}
            />

            <div className="change-planner-actions">
                <span>
                    {featureRequest.length}/3000 characters
                </span>

                <button
                    type="submit"
                    className="primary-button"
                    disabled={planLoading || !featureRequest.trim()}
                >
                    <Sparkles size={16} />

                    {planLoading
                        ? "Generating plan..."
                        : "Generate implementation plan"}
                </button>
            </div>
        </form>

        {planLoading && (
            <div className="plan-loading">
                <Sparkles size={18} />
                <p>
                    Analyzing your codebase and preparing
                    your implementation strategy...
                </p>
            </div>
        )}

        {planError && (
            <p className="repository-error">{planError}</p>
        )}

        {changePlan && (
            <div className="change-plan-result">

                <div className="change-plan-title">
                    <span className="inspector-eyebrow">
                        <CheckCircle2 size={14} />
                        IMPLEMENTATION PLAN GENERATED
                    </span>

                    <h3>{changePlan.feature_title}</h3>

                    <p>{changePlan.feature_understanding}</p>
                </div>

                <div className="change-plan-grid">

                    <div className="summary-card">
                        <h3>Affected modules</h3>
                        <ul>
                            {changePlan.affected_modules.map((item, index) => (
                                <li key={index}>{formatPlanItem(item)}</li>
                            ))}
                        </ul>
                    </div>

                    <div className="summary-card">
    <h3>Files to modify</h3>
    <ul>
        {changePlan.files_to_modify.map((item, index) => (
            <li key={index}>
                {formatPlanItem(item)}

                <span className={`verification-status ${
                    item.verified_existing ? "verified" : "unverified"
                }`}>
                    {item.verified_existing
                        ? "✓ Verified"
                        : "⚠ Unverified"}
                </span>
            </li>
        ))}
    </ul>
</div>

<div className="summary-card">
    <h3>Files to create</h3>
    <ul>
        {changePlan.files_to_create.map((item, index) => (
            <li key={index}>
                {formatPlanItem(item)}

                <span className={`verification-status ${
                    item.already_exists ? "warning" : "verified"
                }`}>
                    {item.already_exists
                        ? "⚠ Already exists"
                        : "✓ New file"}
                </span>
            </li>
        ))}
    </ul>
</div>

                    <div className="summary-card">
                        <h3>Implementation steps</h3>
                        <ol>
                            {changePlan.implementation_steps.map((item, index) => (
                                <li key={index}>{formatPlanItem(item)}</li>
                            ))}
                        </ol>
                    </div>

                    <div className="summary-card">
                        <h3>Testing strategy</h3>
                        <ul>
                            {changePlan.testing_strategy.map((item, index) => (
                                <li key={index}>{formatPlanItem(item)}</li>
                            ))}
                        </ul>
                    </div>

                    <div className="summary-card">
                        <h3>Potential risks</h3>
                        <ul>
                            {changePlan.potential_risks.map((item, index) => (
                                <li key={index}>{formatPlanItem(item)}</li>
                            ))}
                        </ul>
                    </div>

                    <div className="summary-card">
                        <h3>Assumptions</h3>
                        <ul>
                            {changePlan.assumptions.map((item, index) => (
                                <li key={index}>{formatPlanItem(item)}</li>
                            ))}
                        </ul>
                    </div>

                </div>
            </div>
        )}

    </div>
    <div className="code-generation-section">
    <button
        type="button"
        className="primary-button"
        onClick={handleGenerateCodePatches}
        disabled={patchLoading || !changePlan || !featureRequest.trim()}
    >
        <Sparkles size={16} />
        {patchLoading
            ? "Generating code changes..."
            : "Generate Code Changes"}
    </button>

    {patchError && (
        <p className="error-message">{patchError}</p>
    )}
</div>

{patchValidationReport && (() => {
    const report = parseValidationReport(patchValidationReport);

    const metrics = [
        { label: "Total Tests", value: report.totalTests },
        { label: "Failures", value: report.failures },
        { label: "Errors", value: report.errors },
        { label: "Skipped", value: report.skipped },
        { label: "Validation Attempts", value: report.validationAttempts },
        { label: "Correction Attempts", value: report.correctionAttempts },
    ];

    return (
        <div className="validation-report">
            <div className="validation-report-header">
                <div>
                    <h3>Autonomous Validation Report</h3>
                    <p>Final testing results for the generated patch</p>
                </div>
                <span className="validation-passed-badge">
                    {report.status}
                </span>
            </div>

            <div className="validation-metrics-grid">
                {metrics.map((metric) => (
                    <div className="validation-metric" key={metric.label}>
                        <span>{metric.label}</span>
                        <strong>{metric.value}</strong>
                    </div>
                ))}
            </div>

            <p className="validation-approval-note">
                Human approval is required before experiment application.
            </p>
        </div>
    );
})()}

                          {codePatches && currentAgentRunId !== null && currentPatchId !== null && (
                              <div>
                                  <button
                                      type="button"
                                      className="primary-button"
                                      onClick={handleValidateGeneratedPatch}
                                      disabled={patchValidationRunning}
                                  >
                                      {patchValidationRunning
                                          ? "Starting Validation..."
                                          : "Validate Generated Patch"}
                                  </button>

                                  {patchValidationStatus && (
                                      <p>Validation status: {patchValidationStatus}</p>
                                  )}

                                  {patchValidationError && (
                                      <p className="error-message">{patchValidationError}</p>
                                  )}

                                  {patchValidationStatus === "PASSED" && (
                                      <div className="patch-review-section">
                                          <h3>Review Generated Patch</h3>

                                          <textarea
                                              placeholder="Add an approval or rejection comment (optional)"
                                              value={approvalComment}
                                              onChange={(e) => setApprovalComment(e.target.value)}
                                              rows={3}
                                          />

{approvalStatus === "" && (
    <div className="patch-review-actions">
        <button
            type="button"
            className="primary-button"
            onClick={handleApproveGeneratedPatch}
            disabled={approvalLoading}
        >
            {approvalLoading ? "Processing..." : "Approve Patch"}
        </button>

        <button
            type="button"
            className="secondary-button"
            onClick={handleRejectGeneratedPatch}
            disabled={approvalLoading}
        >
            Reject Patch
        </button>
    </div>
)}
                                          {approvalStatus && (
                                              <p>Review status: {approvalStatus}</p>
                                          )}

                                          {approvalError && (
                                              <p className="error-message">{approvalError}</p>
                                          )}
                                      </div>
                                  )}
                              </div>
                          )}
                          {approvalStatus === "APPROVED" && (
    <button
        type="button"
        className="primary-button"
        onClick={handleApplyGeneratedPatch}
        disabled={approvalLoading}
    >
        {approvalLoading ? "Applying..." : "Apply Approved Patch"}
    </button>
)}

{approvalStatus === "APPLIED" && (
    <p className="success-message">
        Patch successfully applied to the experiment!
    </p>
)}

{patchValidationError && (
    <p className="error-message">{patchValidationError}</p>
)}

{codePatches && (
    <div className="code-preview-section">
        <div className="code-preview-header">
            <h3>Generated Code Changes</h3>
            <span>
                {codePatches.patches.changes.length} files generated
            </span>
        </div>

        <div className="code-preview-layout">
            <div className="code-file-list">
                 {codePatches.patches.changes.map((patch) => (
                    <button
                        key={patch.file}
                        type="button"
                        className={`code-file-item ${
                            selectedPatch?.file === patch.file
                                ? "active"
                                : ""
                        }`}
                        onClick={() => setSelectedPatch(patch)}
                    >
                        <span>{patch.operation === "create" ? "+" : "~"}</span>
                        {patch.file}
                    </button>
                ))}
            </div>

            <div className="code-file-content">
                {selectedPatch ? (
                    <>
                        <div className="code-file-header">
                            <strong>{selectedPatch.file}</strong>
                            <span>{selectedPatch.operation}</span>
                        </div>

                        <p>{selectedPatch.summary}</p>


<div className="side-by-side-diff">
    <div className="diff-column">
        <div className="diff-column-header">
            Original Code
            <span>Before</span>
        </div>

        {buildSideBySideDiff(
            selectedPatch.original_content,
            selectedPatch.new_content
        ).map((row, index) => (
            <div
                key={index}
                className={`comparison-line ${
                    row.type === "removed" || row.type === "changed"
                        ? "comparison-removed"
                        : ""
                }`}
            >
                <span className="line-number">
                    {row.oldLine ?? ""}
                </span>
                <code>{row.oldContent}</code>
            </div>
        ))}
    </div>

    <div className="diff-column">
        <div className="diff-column-header">
            Proposed Code
            <span>After</span>
        </div>

        {buildSideBySideDiff(
            selectedPatch.original_content,
            selectedPatch.new_content
        ).map((row, index) => (
            <div
                key={index}
                className={`comparison-line ${
                    row.type === "added" || row.type === "changed"
                        ? "comparison-added"
                        : ""
                }`}
            >
                <span className="line-number">
                    {row.newLine ?? ""}
                </span>
                <code>{row.newContent}</code>
            </div>
        ))}
    </div>
</div>

                    </>
                ) : (
                    <p>Select a file to preview its generated code.</p>
                )}
            </div>
        </div>

        {codePatches.patches.notes.length > 0 && (
            <div className="code-preview-notes">
                <h4>Implementation notes</h4>
                <ul>
                    {codePatches.patches.notes.map((note, index) => (
                        <li key={index}>{note}</li>
                    ))}
                </ul>
            </div>
        )}
    </div>
)}

    {/* Dependency Graph */}
    {graphLoading && (
      <p>Building your architecture map...</p>
    )}

    {graphError && (
      <p className="repository-error">{graphError}</p>
    )}

    {dependencyGraph && (
      <>
        <div className="graph-summary">
          <span>{dependencyGraph.nodes.length} classes</span>
          <span>{dependencyGraph.edges.length} connections</span>
        </div>

        <DependencyGraph
          graph={dependencyGraph}
          selectedNodeId={selectedNode?.id ?? null}
          onNodeSelect={setSelectedNode}
        />

        {/* Class Inspector */}
        {selectedNode && (
          <div className="class-inspector">
            <div className="inspector-header">
              <div>
                <span className="inspector-eyebrow">CLASS DETAILS</span>
                <h3>{selectedNode.name}</h3>
                <span>
                  {selectedNode.spring_roles.join(", ") || selectedNode.type}
                </span>
              </div>

              <button onClick={() => setSelectedNode(null)}>
                Close
              </button>
            </div>

            <div className="inspector-content">
              <h4>Package</h4>
              <p>{selectedNode.package}</p>

              <h4>Source file</h4>
              <p>{selectedNode.file}</p>

              <h4>REST endpoints ({selectedNode.endpoints.length})</h4>

              {selectedNode.endpoints.length > 0 ? (
                selectedNode.endpoints.map((endpoint, index) => (
                  <div className="inspector-endpoint" key={index}>
                    <strong>{endpoint.method}</strong>
                    <span>{endpoint.path}</span>
                  </div>
                ))
              ) : (
                <p>No REST endpoints detected.</p>
              )}

              <h4>Inheritance</h4>
              <p>
                {selectedNode.extended_class || "No parent class detected."}
              </p>

              <h4>Implemented interfaces</h4>

              {selectedNode.implemented_interface_details.length > 0 ? (
                selectedNode.implemented_interface_details.map((item) => (
                  <p key={item.package}>
                    {item.name} — {item.package}
                  </p>
                ))
              ) : (
                <p>No implemented interfaces detected.</p>
              )}
            </div>
          </div>
        )}
      </>
    )}

{/* Experiment Intelligence */}
<div className="analytics-section">
    <div className="analytics-header">
        <div>
            <h2>Experiment Intelligence</h2>
            <p>
                Understand experiment performance and validation outcomes.
            </p>
        </div>
        {analyticsLoading && <span>Updating...</span>}
    </div>

    {analyticsError && (
        <p className="repository-error">{analyticsError}</p>
    )}

    {!analyticsLoading && experimentAnalytics && (
        <>
            <div className="analytics-stats-grid">
                <div className="analytics-card">
                    <span>Total Experiments</span>
                    <strong>{experimentAnalytics.totalExperiments}</strong>
                    <small>Experiments created</small>
                </div>

                <div className="analytics-card">
                    <span>Validation Success Rate</span>
                    <strong>
                        {experimentAnalytics.validationSuccessRate}%
                    </strong>
                    <small>
                        {experimentAnalytics.passedValidationRuns} passed runs
                    </small>
                </div>

                <div className="analytics-card">
                    <span>Approved Experiments</span>
                    <strong>{experimentAnalytics.approvedExperiments}</strong>
                    <small>
                        {experimentAnalytics.rejectedExperiments} rejected
                    </small>
                </div>

                <div className="analytics-card">
                    <span>Needs Attention</span>
                    <strong>
                        {experimentAnalytics.experimentsNeedingAttention}
                    </strong>
                    <small>Experiments requiring investigation</small>
                </div>
            </div>

            <div className="analytics-charts-grid">

                {/* Validation Performance */}
                <div className="analytics-panel">
                    <h3>Validation Performance</h3>
                    <p>Results across all validation runs.</p>

                    <div className="analytics-progress-row">
                        <div>
                            <span>Passed</span>
                            <strong>
                                {experimentAnalytics.passedValidationRuns}
                            </strong>
                        </div>
                        <div className="analytics-progress-track">
                            <div
                                className="analytics-progress-fill passed"
                                style={{
                                    width: `${
                                        experimentAnalytics.validationSuccessRate
                                    }%`
                                }}
                            />
                        </div>
                    </div>

                    <div className="analytics-progress-row">
                        <div>
                            <span>Failed / Errors</span>
                            <strong>
                                {experimentAnalytics.failedValidationRuns}
                            </strong>
                        </div>
                        <div className="analytics-progress-track">
                            <div
                                className="analytics-progress-fill failed"
                                style={{
                                    width: `${
                                        experimentAnalytics.totalValidationRuns > 0
                                            ? experimentAnalytics.failedValidationRuns /
                                              experimentAnalytics.totalValidationRuns * 100
                                            : 0
                                    }%`
                                }}
                            />
                        </div>
                    </div>

                    <div className="analytics-total">
                        Total validation runs:
                        <strong>
                            {experimentAnalytics.totalValidationRuns}
                        </strong>
                    </div>
                </div>



                {/* Approval Breakdown */}
                <div className="analytics-panel">
                    <h3>Experiment Decisions</h3>
                    <p>Current approval distribution.</p>

                    {[
                        {
                            label: "Approved",
                            value: experimentAnalytics.approvedExperiments,
                            className: "passed"
                        },
                        {
                            label: "Rejected",
                            value: experimentAnalytics.rejectedExperiments,
                            className: "failed"
                        },
                        {
                            label: "Pending",
                            value: experimentAnalytics.pendingExperiments,
                            className: "pending"
                        }
                    ].map((item) => (
                        <div
                            className="analytics-progress-row"
                            key={item.label}
                        >
                            <div>
                                <span>{item.label}</span>
                                <strong>{item.value}</strong>
                            </div>

                            <div className="analytics-progress-track">
                                <div
                                    className={`analytics-progress-fill ${item.className}`}
                                    style={{
                                        width: `${
                                            experimentAnalytics.totalExperiments > 0
                                                ? item.value /
                                                  experimentAnalytics.totalExperiments * 100
                                                : 0
                                        }%`
                                    }}
                                />
                            </div>


                        </div>

                    ))}

                </div>
                {/* Validation Trend */}
<div className="analytics-panel analytics-trend-panel">
    <div className="analytics-trend-heading">
        <div>
            <h3>Validation Trends</h3>
            <p>Passed and failed runs over the latest 14-day period.</p>
        </div>

        <span className="analytics-trend-period">14 DAYS</span>
    </div>
    {/* Validation Summary Cards */}

{!trendLoading && !trendError && (
    <div className="trend-summary-grid">

        <div className="trend-summary-card">
            <span className="trend-summary-label">
                Total Runs
            </span>
            <strong>{totalTrendRuns}</strong>
            <span className="trend-summary-caption">
                Last 14 days
            </span>
        </div>

        <div className="trend-summary-card">
            <span className="trend-summary-label">
                Passed Runs
            </span>
            <strong className="trend-passed-value">
                {totalTrendPassed}
            </strong>
            <span className="trend-summary-caption">
                Successful validations
            </span>
        </div>

        <div className="trend-summary-card">
            <span className="trend-summary-label">
                Failed Runs
            </span>
            <strong className="trend-failed-value">
                {totalTrendFailed}
            </strong>
            <span className="trend-summary-caption">
                Failed or error runs
            </span>
        </div>

        <div className="trend-summary-card">
            <span className="trend-summary-label">
                Success Rate
            </span>
            <strong className="trend-success-value">
                {trendSuccessRate}%
            </strong>
            <span className="trend-summary-caption">
                Validation reliability
            </span>
        </div>

    </div>
)}
    <div className="analytics-trend-legend">
        <span>
            <i className="trend-dot passed-dot" />
            Passed
        </span>

        <span>
            <i className="trend-dot failed-dot" />
            Failed / Errors
        </span>
    </div>

    {trendLoading && (
        <p>Loading validation trends...</p>
    )}

    {trendError && (
        <p className="repository-error">{trendError}</p>
    )}

    {!trendLoading && !trendError && validationTrend.length > 0 && (
        <div className="analytics-trend-chart">
            <svg
                viewBox={`0 0 ${chartWidth} ${chartHeight}`}
                role="img"
                aria-label="Line chart showing passed and failed validation runs over 14 days"
            >
                {[0, 1, 2, 3].map((index) => {
                    const y = chartTop +
                        (index / 3) * (chartBottom - chartTop);

                    return (
                        <g key={index}>
                            <line
                                x1={chartLeft}
                                y1={y}
                                x2={chartRight}
                                y2={y}
                                className="trend-grid-line"
                            />

                            <text
                                x="28"
                                y={y + 4}
                                className="trend-axis-label"
                                textAnchor="end"
                            >
                                {Math.round(maxTrendRuns * (1 - index / 3))}
                            </text>
                        </g>
                    );
                })}

                {chartPoints.length > 1 && (
                    <>
                        <polyline
                            points={passedLine}
                            className="trend-line passed-line"
                        />

                        <polyline
                            points={failedLine}
                            className="trend-line failed-line"
                        />
                    </>
                )}

                {chartPoints.map((point) => (
                    <g key={point.date}>
                        <circle
                            cx={point.x}
                            cy={point.passedY}
                            r="4"
                            className="trend-point passed-point"
                        >
                            <title>
                                {point.date}: {point.passedRuns} passed
                            </title>
                        </circle>

                        <circle
                            cx={point.x}
                            cy={point.failedY}
                            r="4"
                            className="trend-point failed-point"
                        >
                            <title>
                                {point.date}: {point.failedRuns} failed
                            </title>
                        </circle>
                    </g>
                ))}

                {chartPoints
                    .filter((_, index) =>
                        index === 0 ||
                        index === chartPoints.length - 1 ||
                        index % 3 === 0
                    )
                    .map((point) => (
                        <text
                            key={`date-${point.date}`}
                            x={point.x}
                            y="215"
                            className="trend-axis-label"
                            textAnchor="middle"
                        >
                            {new Date(
                                `${point.date}T00:00:00`
                            ).toLocaleDateString("en-IN", {
                                day: "numeric",
                                month: "short"
                            })}
                        </text>
                    ))}
            </svg>
        </div>
    )}

    {!trendLoading && !trendError && validationTrend.length === 0 && (
        <p>No validation history available yet.</p>
    )}
</div>
            </div>

        </>
    )}

    {!analyticsLoading && !analyticsError && !experimentAnalytics && (
        <p>No analytics available for this project.</p>
    )}
</div>


{/* Experiments Workspace */}
<div className="experiments-section">
    <div className="experiments-header">
        <div>
            <h2>Experiments Workspace</h2>
            <p>Create and manage isolated versions of your repository.</p>
        </div>

        <button
            className="create-experiment-button"
            onClick={() => setShowCreateExperiment(!showCreateExperiment)}
        >
            + New Experiment
        </button>
    </div>

    {showCreateExperiment && (
        <div className="create-experiment-form">
            <h3>Create New Experiment</h3>

            <input
                type="text"
                placeholder="Experiment name"
                value={newExperimentName}
                onChange={(e) => setNewExperimentName(e.target.value)}
            />

            <textarea
                placeholder="What do you want to experiment with?"
                value={newExperimentDescription}
                onChange={(e) =>
                    setNewExperimentDescription(e.target.value)
                }
            />

            <div className="experiment-form-actions">
            <button
    onClick={handleCreateExperiment}
    disabled={!newExperimentName.trim() || creatingExperiment}
>
    {creatingExperiment ? "Creating..." : "Create Experiment"}
</button>

                <button
                    onClick={() => setShowCreateExperiment(false)}
                >
                    Cancel
                </button>
            </div>
        </div>
    )}

    <div className="experiment-list">
    {(experiments ?? []).length === 0 ? (
            <div className="validation-empty">
                No experiments yet. Create your first experiment!
            </div>
        ) : (
            (experiments ?? []).map((experiment) => (
                <div className="experiment-card" key={experiment.id}>
                    <div>
                        <h3>{experiment.name}</h3>

                        <p>
                            {experiment.description ||
                                "No description provided."}
                        </p>

                        <span className="experiment-status">
                            {experiment.status}
                        </span>
                    </div>

                    <div className="experiment-card-actions">
                        <span className="experiment-date">
                            {new Date(experiment.createdAt).toLocaleDateString()}
                        </span>

                        <button
                            onClick={() => {
                                setSelectedExperiment(experiment);
                                setSelectedExperimentId(experiment.id);
                            }}
                        >
                            Open Experiment
                        </button>

                        <button
                            className="delete-experiment-button"
                            onClick={() => handleDeleteExperiment(experiment.id)}
                        >
                            Delete
                        </button>
                    </div>
                </div>
            ))
        )}
    </div>
    {selectedExperiment && (
    <div className="experiment-details">
        <div className="experiment-details-header">
            <div>
                <span>EXPERIMENT DETAILS</span>
                <h3>{selectedExperiment.name}</h3>
            </div>

            <button
                onClick={() => setSelectedExperiment(null)}
            >
                Close
            </button>
        </div>

        <p>
            {selectedExperiment.description ||
                "No description provided."}
        </p>

        <div className="experiment-detail-grid">
            <div>
                <span>Experiment ID</span>
                <strong>#{selectedExperiment.id}</strong>
            </div>

            <div>
                <span>Status</span>
                <strong>{selectedExperiment.status}</strong>
            </div>

            <div>
                <span>Created</span>
                <strong>
                    {new Date(
                        selectedExperiment.createdAt
                    ).toLocaleString()}
                </strong>
            </div>
        </div>

        <div>
            <span>Workspace Path</span>
            <p>{selectedExperiment.workspacePath}</p>
        </div>


<div className="experiment-approval">
    <h4>Experiment Approval</h4>

    <div className="approval-status-row">
        <span>Approval Status</span>
        <strong className={`approval-status ${selectedExperiment.approvalStatus?.toLowerCase()}`}>
            {selectedExperiment.approvalStatus || "PENDING"}
        </strong>
    </div>

    {selectedExperiment.approvalComment && (
        <p>
            <strong>Review comment:</strong>{" "}
            {selectedExperiment.approvalComment}
        </p>
    )}

{selectedExperiment.approvalUpdatedAt && (
    <p>
        <strong>
            {selectedExperiment.approvalStatus === "APPROVED"
                ? "Approved at:"
                : "Decision updated at:"}
        </strong>{" "}
        {new Date(
            selectedExperiment.approvalUpdatedAt
        ).toLocaleString()}
    </p>
)}

    {selectedExperiment.approvalStatus !== "APPROVED" &&
     selectedExperiment.status === "VALIDATED" && (
        <>
            <textarea
                value={approvalComment}
                onChange={(event) => setApprovalComment(event.target.value)}
                placeholder="Enter your approval or rejection comment..."
                rows={3}
            />

            <div className="approval-actions">
                <button
                    onClick={() =>
                        handleExperimentApproval(selectedExperiment.id, "APPROVED")
                    }
                    disabled={approvalLoading || !approvalComment.trim()}
                >
                    {approvalLoading ? "Processing..." : "Approve"}
                </button>

                <button
                    onClick={() =>
                        handleExperimentApproval(selectedExperiment.id, "REJECTED")
                    }
                    disabled={approvalLoading || !approvalComment.trim()}
                >
                    Reject
                </button>
            </div>
        </>
    )}
</div>
{selectedExperiment.approvalStatus === "APPROVED" && (
    <div className="approval-actions">
        <button
            onClick={() => handleDownloadPatch(selectedExperiment.id)}
            disabled={patchExportLoading}
        >
            {patchExportLoading
                ? "Exporting..."
                : "Download Git Patch"}
        </button>
    </div>
)}
<div className="experiment-history">
    <div className="experiment-history-header">
        <h3>Experiment Activity</h3>
        <span>{experimentEvents.length} events</span>
    </div>

    {historyLoading ? (
        <p>Loading experiment history...</p>
    ) : historyError ? (
        <p className="history-error">{historyError}</p>
    ) : (
        <ExperimentTimeline events={experimentEvents} />
    )}
</div>
<div className="experiment-reset">
    <button
        className="reset-experiment-button"
        onClick={() => setShowResetConfirmation(true)}
        disabled={resetLoading}
    >
        Reset Experiment
    </button>
</div>

{showResetConfirmation && (
    <div className="reset-confirmation">
        <h3>Reset this experiment?</h3>
        <p>
            This will permanently discard all uncommitted changes
            in this experiment and reset its approval status.
            Your original repository will remain untouched.
        </p>

        <div className="reset-confirmation-actions">
            <button
                onClick={() => setShowResetConfirmation(false)}
                disabled={resetLoading}
            >
                Cancel
            </button>

            <button
                onClick={handleResetExperiment}
                disabled={resetLoading}
            >
                {resetLoading ? "Resetting..." : "Confirm Reset"}
            </button>
        </div>
    </div>
)}
    </div>
)}
{selectedExperiment && (
  <ExperimentDiffViewer
    repoName={selectedRepoName}
    experimentId={selectedExperiment.id}
  />
)}
<ExperimentComparison
  repoName={selectedRepoName}
  experiments={experiments ?? []}
/>

{selectedProjectId !== null && (
    <div className="validation-comparison">
      <div className="validation-comparison-header">
        <div>
          <h3>Validation Comparison</h3>
          <p>Compare test results between two experiments.</p>
        </div>
      </div>

      <div className="comparison-controls">
        <label>
          First experiment
          <select
            value={validationFirstId}
            onChange={(event) =>
              setValidationFirstId(
                event.target.value ? Number(event.target.value) : ""
              )
            }
          >
            <option value="">Select experiment</option>
            {(experiments ?? []).map((experiment) => (
              <option key={experiment.id} value={experiment.id}>
                {experiment.name} (#{experiment.id})
              </option>
            ))}
          </select>
        </label>

        <span className="comparison-vs">VS</span>

        <label>
          Second experiment
          <select
            value={validationSecondId}
            onChange={(event) =>
              setValidationSecondId(
                event.target.value ? Number(event.target.value) : ""
              )
            }
          >
            <option value="">Select experiment</option>
            {(experiments ?? []).map((experiment) => (
              <option key={experiment.id} value={experiment.id}>
                {experiment.name} (#{experiment.id})
              </option>
            ))}
          </select>
        </label>
      </div>

      {validationFirstId !== "" &&
        validationSecondId !== "" &&
        validationFirstId !== validationSecondId && (
          <ValidationComparison
            projectId={selectedProjectId}
            firstExperimentId={validationFirstId}
            secondExperimentId={validationSecondId}
          />
        )}

      {validationFirstId !== "" &&
        validationFirstId === validationSecondId && (
          <p className="comparison-error">
            Please select two different experiments.
          </p>
        )}
    </div>
  )}
</div>

{/* Validation History */}
<div className="validation-section">
<div className="validation-header">
    <div>
        <h2>Validation History</h2>
        <p>Review test results and build logs for your experiments.</p>
    </div>

    <div className="validation-actions">
        <select
            className="validation-select"
            value={selectedExperimentId}
            onChange={(e) =>
                setSelectedExperimentId(
                    e.target.value ? Number(e.target.value) : ""
                )
            }
        >
            <option value="">Select an experiment</option>

            {(experiments ?? []).map((experiment) => (
                <option key={experiment.id} value={experiment.id}>
                    {experiment.name}
                </option>
            ))}
        </select>

        <button
            className="run-validation-button"
            onClick={handleRunValidation}
            disabled={
                validationRunning ||
                selectedExperimentId === "" ||
                selectedProjectId === null
            }
        >
            {validationRunning ? "Running..." : "Run Validation"}
        </button>
    </div>
</div>
    {validationLoading && (
    <p>Loading validation history...</p>
)}

{validationError && (
    <p className="repository-error">{validationError}</p>
)}

{!validationLoading && selectedExperimentId !== "" && (
    <>
    <div className="validation-summary">
    <div className="validation-stat">
        <span>Total runs</span>
        <strong>{validationHistory.length}</strong>
    </div>

    <div className="validation-stat">
        <span>Passed</span>
        <strong>
            {validationHistory.filter((item) => item.status === "PASSED").length}
        </strong>
    </div>

    <div className="validation-stat">
        <span>Failed</span>
        <strong>
            {validationHistory.filter((item) => item.status === "FAILED").length}
        </strong>
    </div>

    <div className="validation-stat">
        <span>Errors</span>
        <strong>
            {validationHistory.filter((item) => item.status === "ERROR").length}
        </strong>
    </div>
</div>
    <div className="validation-list">
        {validationHistory.length === 0 ? (
            <div className="validation-empty">
                No validation runs found for this experiment.
            </div>
        ) : (
                   validationHistory.map((result, index) => (
                       <div
                           className={`validation-card ${index === 0 ? "latest-validation" : ""}`}
                           key={result.id}
                >
                    <div className="validation-card-top">
                        <span className={`validation-status ${result.status}`}>
                            {result.status}
                        </span>

                        <span className="validation-date">
                            {result.startedAt
                                ? new Date(result.startedAt).toLocaleString()
                                : "Date unavailable"}
                        </span>
                    </div>

                    <div className="validation-meta">
                        <span>Tests: {result.totalTests}</span>
                        <span>Failures: {result.failures}</span>
                        <span>Errors: {result.errors}</span>
                        <span>Skipped: {result.skipped}</span>
                        <span>
                            Duration: {result.durationMillis != null
                                ? `${(result.durationMillis / 1000).toFixed(1)}s`
                                : "N/A"}
                        </span>
                    </div>

                    {result.buildOutput && (
                        <details className="validation-logs">
                            <summary>View build logs</summary>
                            <pre>{result.buildOutput}</pre>
                        </details>

                    )}

                </div>
            ))
        )}
    </div>

    </>
)}

</div>
            </>
        )}
</section>
)}

          <section className="bottom-grid">
            <div className="info-card" id="experiments">
              <div className="info-card-heading">
                <div className="small-icon blue">
                  <GitBranch size={17} />
                </div>
                <span>Experiments</span>
              </div>
              <strong>Room for possibilities</strong>
              <p>Your alternative implementations will appear here.</p>
            </div>

            <div className="info-card" id="activity">
              <div className="info-card-heading">
                <div className="small-icon mint">
                  <Clock3 size={17} />
                </div>
                <span>Recent activity</span>
              </div>
              <strong>Your story starts here</strong>
              <p>Project and experiment updates will show up here.</p>
            </div>
          </section>

          <footer className="dashboard-footer">
            <span>Made for curious builders.</span>
            <span>BUILDVERSE · EARLY ACCESS</span>
          </footer>
        </div>
      </main>
    </div>
  );
}
export default App;
