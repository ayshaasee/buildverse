
package com.buildverse.backend.service;
import java.util.Set;
import java.util.HashSet;
import java.net.URI;
import java.net.http.HttpClient;
import java.net.http.HttpRequest;
import java.net.http.HttpResponse;
import java.nio.charset.StandardCharsets;
import java.time.LocalDateTime;
import java.util.List;
import java.util.Map;
import java.nio.charset.StandardCharsets;
import java.util.UUID;
import org.springframework.scheduling.annotation.Async;
import org.springframework.stereotype.Service;
import org.springframework.web.client.RestClient;
import java.nio.charset.StandardCharsets;
import java.security.MessageDigest;
import java.security.NoSuchAlgorithmException;
import com.buildverse.backend.entity.AgentPatch;
import com.buildverse.backend.entity.AgentRun;
import com.buildverse.backend.entity.AgentStep;
import com.buildverse.backend.entity.Experiment;
import com.buildverse.backend.entity.Project;
import com.buildverse.backend.repository.AgentPatchRepository;
import com.buildverse.backend.repository.AgentRunRepository;
import com.buildverse.backend.repository.AgentStepRepository;
import com.buildverse.backend.repository.ProjectRepository;

import tools.jackson.databind.ObjectMapper;

@Service
public class AgentExecutionService {

    private final AgentRunRepository agentRunRepository;
    private final AgentStepRepository agentStepRepository;
    private final AgentPatchRepository agentPatchRepository;
    private final ProjectRepository projectRepository;
    private final ExperimentService experimentService;
    private final RestClient restClient;
    private final ObjectMapper objectMapper;
    private final HttpClient httpClient;
    private final AgentPatchMergeHelper patchMergeHelper =
        new AgentPatchMergeHelper();

    public AgentExecutionService(
            AgentRunRepository agentRunRepository,
            AgentStepRepository agentStepRepository,
            AgentPatchRepository agentPatchRepository,
            ProjectRepository projectRepository,
            ExperimentService experimentService,
            RestClient.Builder builder,
            ObjectMapper objectMapper) {

        this.agentRunRepository = agentRunRepository;
        this.agentStepRepository = agentStepRepository;
        this.agentPatchRepository = agentPatchRepository;
        this.projectRepository = projectRepository;
        this.experimentService = experimentService;
        this.objectMapper = objectMapper;

        this.restClient = builder
                .baseUrl("http://localhost:8000")
                .build();

        this.httpClient = HttpClient.newBuilder()
                .version(HttpClient.Version.HTTP_1_1)
                .build();
    }
    private String createFailureFingerprint(Map<?, ?> validation) {
        try {
            Object failureDetails = validation.get("failureDetails");
String evidence = failureDetails == null
        ? ""
        : failureDetails.toString();

            if (evidence.isBlank()) {
                evidence = String.valueOf(validation);
            }

            byte[] hash = MessageDigest.getInstance("SHA-256")
                    .digest(evidence.getBytes(StandardCharsets.UTF_8));

            return java.util.HexFormat.of().formatHex(hash);

        } catch (NoSuchAlgorithmException e) {
            throw new IllegalStateException(
                    "Unable to fingerprint validation failure", e
            );
        }
    }

    // --------------------------------------------------
    // INITIAL AGENT EXECUTION
    // Repository inspection, planning and experiment creation
    // --------------------------------------------------

    @Async("agentTaskExecutor")
    public void executeRun(Long projectId, Long runId) {

        System.out.println("AGENT EXECUTION STARTED: " + runId);

        AgentRun run = agentRunRepository
        .findByIdAndProjectIdWithDetails(runId, projectId)
                .orElseThrow(() ->
                        new IllegalArgumentException("Agent run not found."));

        try {

            Project project = projectRepository.findById(projectId)
                    .orElseThrow(() ->
                            new IllegalArgumentException("Project not found."));

            run.setStatus("RUNNING");
            run.setStartedAt(LocalDateTime.now());
            agentRunRepository.save(run);

            String repoName = project.getName();

            // STEP 1: Inspect repository

            Map<?, ?> inspection = restClient.get()
                    .uri("/repositories/{repoName}/inspect", repoName)
                    .retrieve()
                    .body(Map.class);

            if (inspection == null) {
                throw new IllegalStateException(
                        "Repository inspection returned no data.");
            }

            saveStep(
                    run,
                    2,
                    "REPOSITORY_INSPECTED",
                    "Repository inspection completed",
                    Map.of("repository", repoName),
                    inspection
            );

            // STEP 2: Generate implementation plan

            Map<String, String> planRequest = Map.of(
                    "feature_request",
                    run.getTask()
            );

            String planJson = toJson(planRequest);

            HttpResponse<String> planResponse = sendJsonRequest(
                    "http://127.0.0.1:8000/repositories/"
                            + repoName + "/plan",
                    planJson
            );

            if (planResponse.statusCode() < 200
        || planResponse.statusCode() >= 300) {
    throw new IllegalStateException(
            formatAiServiceError(
                    planResponse,
                    "Change-plan generation"
            )
    );
}
            Map<?, ?> planResult = objectMapper.readValue(
                    planResponse.body(),
                    Map.class
            );

            if (planResult == null || planResult.get("plan") == null) {
                throw new IllegalStateException(
                        "Gemini did not return an implementation plan.");
            }

            Object plan = planResult.get("plan");

            saveStep(
                    run,
                    3,
                    "PLAN_GENERATED",
                    "Gemini generated an implementation plan",
                    Map.of("task", run.getTask()),
                    plan
            );

            // STEP 3: Reuse selected experiment or create a new one

            Experiment experiment = run.getExperiment();

            if (experiment == null) {

                String experimentName = "Agent Run " + run.getId();

                String idempotencyKey = UUID.nameUUIDFromBytes(
                    ("agent-run-" + run.getId())
                            .getBytes(StandardCharsets.UTF_8)
            ).toString();

            experiment = experimentService.createExperiment(
                    projectId,
                    experimentName,
                    run.getTask(),
                    idempotencyKey
            );

            } else if ("FAILED".equals(experiment.getStatus())
                    || "CREATED".equals(experiment.getStatus())
                    || experiment.getWorkspacePath() == null
                    || experiment.getWorkspacePath().isBlank()) {

                throw new IllegalStateException(
                        "Selected experiment workspace is not ready."
                );
            }

            // Diagnostic logs MUST be outside the if/else blocks.
            System.out.println("EXECUTION EXPERIMENT STATUS: "
                    + experiment.getStatus());

            System.out.println("EXECUTION WORKSPACE PATH: "
                    + experiment.getWorkspacePath());

            run.setExperiment(experiment);
            run.setStatus("READY_FOR_PATCHING");
            agentRunRepository.save(run);

            saveStep(
                    run,
                    4,
                    "EXPERIMENT_CREATED",
                    "Experiment workspace ready",
                    Map.of("experimentId", experiment.getId()),
                    Map.of(
                            "experimentId", experiment.getId(),
                            "workspacePath", experiment.getWorkspacePath()
                    )
            );
        } catch (Exception error) {

            markRunFailed(run, error, 99, "EXECUTION_FAILED");
        }
    }

    // --------------------------------------------------
    // PATCH GENERATION
    // Uses the already saved implementation plan.
    // Does NOT create another experiment.
    // --------------------------------------------------

    @Async("agentTaskExecutor")
    public void generatePatches(Long projectId, Long runId) {

        AgentRun run = agentRunRepository
                .findByIdAndProjectId(runId, projectId)
                .orElseThrow(() ->
                        new IllegalArgumentException("Agent run not found."));

        try {

            if (run.getExperiment() == null) {
                throw new IllegalStateException(
                        "This agent run does not have an experiment.");
            }

            if (!"READY_FOR_PATCHING".equals(run.getStatus())
                    && !"PATCHES_READY".equals(run.getStatus())) {

                throw new IllegalStateException(
                        "Agent run is not ready for patch generation. "
                                + "Current status: " + run.getStatus()
                );
            }

            Project project = projectRepository.findById(projectId)
                    .orElseThrow(() ->
                            new IllegalArgumentException("Project not found."));

            Long experimentId = run.getExperiment().getId();

            // Retrieve the existing plan from agent history.

            List<AgentStep> steps =
                    agentStepRepository
                            .findByAgentRunIdOrderByStepNumberAsc(runId);

            AgentStep planStep = steps.stream()
                    .filter(step ->
                            "PLAN_GENERATED".equals(step.getStepType()))
                    .reduce((first, second) -> second)
                    .orElseThrow(() ->
                            new IllegalStateException(
                                    "No generated implementation plan found.")
                    );

            Map<?, ?> savedPlan = objectMapper.readValue(
                    planStep.getOutput(),
                    Map.class
            );

            if (savedPlan == null || savedPlan.isEmpty()) {
                throw new IllegalStateException(
                        "Saved implementation plan is empty.");
            }

            run.setStatus("GENERATING_PATCHES");
            run.setErrorMessage(null);
            agentRunRepository.save(run);

            // Send the existing plan to the new FastAPI endpoint.

            Experiment experiment = run.getExperiment();

if (experiment == null) {
    throw new IllegalStateException(
            "Agent run has no associated experiment.");
}

Map<String, Object> patchRequest = Map.of(
        "feature_request", run.getTask(),
        "change_plan", savedPlan,
        "experiment_id", experiment.getId()
);

            String patchRequestJson = toJson(patchRequest);

            String url = "http://127.0.0.1:8000/repositories/"
                    + project.getName()
                    + "/patches/from-plan";

            HttpResponse<String> patchResponse =
                    sendJsonRequest(url, patchRequestJson);

                    if (patchResponse.statusCode() < 200
                    || patchResponse.statusCode() >= 300) {
                throw new IllegalStateException(
                        formatAiServiceError(
                                patchResponse,
                                "Patch generation"
                        )
                );
            }

            Map<?, ?> patchResponseData = objectMapper.readValue(
                    patchResponse.body(),
                    Map.class
            );

            if (patchResponseData == null
                    || !(patchResponseData.get("patches") instanceof Map)) {

                throw new IllegalStateException(
                        "Gemini returned an invalid patch response.");
            }

            Map<?, ?> patches =
                    (Map<?, ?>) patchResponseData.get("patches");

            Object changesObject = patches.get("changes");

            if (!(changesObject instanceof List<?> changes)) {
                throw new IllegalStateException(
                        "Patch response does not contain a valid changes list.");
            }

            if (changes.isEmpty()) {
                throw new IllegalStateException(
                        "Gemini did not generate any code changes.");
            }

            // Persist the complete patch response in PostgreSQL TEXT.

            AgentPatch agentPatch = new AgentPatch();

            agentPatch.setAgentRun(run);
            agentPatch.setExperiment(run.getExperiment());
            agentPatch.setTotalChanges(changes.size());
            agentPatch.setPatchJson(toJson(patches));
            agentPatch.setStatus("GENERATED");

            agentPatch = agentPatchRepository.saveAndFlush(agentPatch);

            // Keep the step history small.
            // Complete source code is stored in AgentPatch.

            saveStep(
                    run,
                    5,
                    "PATCHES_GENERATED",
                    "Gemini generated proposed code changes",
                    Map.of(
                            "task", run.getTask(),
                            "experimentId", experimentId
                    ),
                    Map.of(
                            "patchId", agentPatch.getId(),
                            "totalChanges", changes.size(),
                            "status", "GENERATED"
                    )
            );

            run.setStatus("PATCHES_READY");
            agentRunRepository.save(run);

            System.out.println(
                    "PATCH GENERATION COMPLETED. Run: "
                            + runId
                            + ", Patch ID: "
                            + agentPatch.getId()
            );

        } catch (Exception error) {

            markRunFailed(
                    run,
                    error,
                    6,
                    "PATCH_GENERATION_FAILED"
            );
        }
    }



@Async("agentTaskExecutor")
public void runAutonomousValidation(
        Long projectId,
        Long runId,
        Long patchId) {

            AgentRun run = agentRunRepository
            .findByIdAndProjectIdWithDetails(runId, projectId)
            .orElseThrow(() ->
                    new IllegalArgumentException("Agent run not found."));

    try {
        Experiment experiment = run.getExperiment();

        if (experiment == null) {
            throw new IllegalStateException("Experiment not found.");
        }

        AgentPatch patch = agentPatchRepository
                .findByIdAndAgentRunIdAndExperimentId(
                        patchId, runId, experiment.getId())
                .orElseThrow(() ->
                        new IllegalArgumentException("Patch not found."));

        if (!"GENERATED".equals(patch.getStatus())) {
            throw new IllegalStateException(
                    "Only generated patches can enter autonomous validation.");
        }

        Project project = projectRepository.findById(projectId)
                .orElseThrow(() ->
                        new IllegalArgumentException("Project not found."));

        int stepNumber = 7;

        // STEP 1: Create isolated workspace

        String createUrl = "http://127.0.0.1:8000/repositories/"
                + project.getName()
                + "/experiments/"
                + experiment.getId()
                + "/agent-workspace";

        HttpResponse<String> createResponse =
                sendJsonRequest(createUrl, "{}");

        if (createResponse.statusCode() < 200
                || createResponse.statusCode() >= 300) {
            throw new IllegalStateException(
                    "Workspace creation failed: " + createResponse.body());
        }

        Map<?, ?> workspaceResponse = objectMapper.readValue(
                createResponse.body(), Map.class);

        if (!(workspaceResponse.get("result") instanceof Map<?, ?> workspaceResult)
                || !(workspaceResult.get("workspace_path") instanceof String workspacePath)
                || workspacePath.isBlank()) {
            throw new IllegalStateException(
                    "Invalid agent workspace response.");
        }

        saveStep(
                run, stepNumber++, "AGENT_WORKSPACE_CREATED",
                "Isolated agent workspace created",
                Map.of("experimentId", experiment.getId()),
                Map.of("workspacePath", workspacePath));

        // STEP 2: Read and apply initial patch

        Map<String, Object> patches = objectMapper.readValue(
                patch.getPatchJson(), Map.class);

        Map<String, Object> applyRequest = Map.of(
                "workspace_path", workspacePath,
                "patches", patches);

        HttpResponse<String> applyResponse = sendJsonRequest(
                "http://127.0.0.1:8000/agent-workspaces/apply-patches",
                toJson(applyRequest));

        if (applyResponse.statusCode() < 200
                || applyResponse.statusCode() >= 300) {
            throw new IllegalStateException(
                    "Initial patch application failed: "
                            + applyResponse.body());
        }

        Map<?, ?> applicationResult = objectMapper.readValue(
                applyResponse.body(), Map.class);

        if (!"success".equals(applicationResult.get("status"))) {
            throw new IllegalStateException(
                    "Initial patch application was not confirmed.");
        }

        saveStep(
                run, stepNumber++, "INITIAL_PATCH_APPLIED",
                "Initial patch applied to scratch workspace",
                Map.of("patchId", patchId),
                applicationResult);

        // Retrieve saved implementation plan

        List<AgentStep> steps =
                agentStepRepository.findByAgentRunIdOrderByStepNumberAsc(runId);

        AgentStep planStep = steps.stream()
                .filter(step ->
                        "PLAN_GENERATED".equals(step.getStepType()))
                .reduce((first, second) -> second)
                .orElseThrow(() ->
                        new IllegalStateException(
                                "Implementation plan not found."));

        Map<?, ?> savedPlan = objectMapper.readValue(
                planStep.getOutput(), Map.class);

        // STEP 3: Autonomous validation and correction loop

        final int MAX_CORRECTION_ATTEMPTS = 3;

        int validationAttempt = 0;
        int retryCount = 0;

        String finalStatus = null;
        Map<?, ?> lastValidation = null;
        Set<String> previousFailureFingerprints = new HashSet<>();

        while (true) {

            validationAttempt++;

            // Run Docker validation

            Map<String, Object> validationRequest = Map.of(
                    "workspace_path", workspacePath);

            HttpResponse<String> validationResponse = sendJsonRequest(
                    "http://127.0.0.1:8000/agent-workspaces/validate",
                    toJson(validationRequest));

            if (validationResponse.statusCode() < 200
                    || validationResponse.statusCode() >= 300) {
                throw new IllegalStateException(
                        "Validation request failed: "
                                + validationResponse.body());
            }

            Map<?, ?> validationResponseData = objectMapper.readValue(
                    validationResponse.body(), Map.class);

            if (!(validationResponseData.get("validation")
                    instanceof Map<?, ?> validation)) {
                throw new IllegalStateException(
                        "Invalid validation response.");
            }

            lastValidation = validation;

            if (!(validation.get("status") instanceof String status)) {
                throw new IllegalStateException(
                        "Validation status is missing.");
            }

            finalStatus = status.toUpperCase();

            saveStep(
                    run,
                    stepNumber++,
                    "VALIDATION_ATTEMPT_" + validationAttempt,
                    "Docker validation attempt " + validationAttempt,
                    Map.of("attempt", validationAttempt),
                    validation);

            System.out.println(
                    "VALIDATION ATTEMPT " + validationAttempt
                            + ": " + finalStatus);

            if ("PASSED".equals(finalStatus)) {
                break;
            }

            if ("ERROR".equals(finalStatus)) {
                throw new IllegalStateException(
                        "Docker validation encountered an execution error.");
            }

            if (!"FAILED".equals(finalStatus)) {
                throw new IllegalStateException(
                        "Unexpected validation status: " + finalStatus);
            }

            String failureFingerprint =
        createFailureFingerprint(validation);

if (!previousFailureFingerprints.add(failureFingerprint)) {
    saveStep(
            run,
            stepNumber++,
            "REPEATED_FAILURE_DETECTED",
            "Correction stopped because the same validation failure repeated.",
            Map.of("fingerprint", failureFingerprint),
            validation
    );

    finalStatus = "FAILED";
    break;
}

            // Do not exceed the correction limit.

            if (retryCount >= MAX_CORRECTION_ATTEMPTS) {
                break;
            }

            // STEP 4: Ask Gemini to diagnose the failure

            Map<String, Object> diagnosisRequest = Map.of(
                    "feature_request", run.getTask(),
                    "change_plan", savedPlan,
                    "patches", patches,
                    "validation_result", validation);

            HttpResponse<String> diagnosisResponse = sendJsonRequest(
                    "http://127.0.0.1:8000/agent-workspaces/analyze-failures",
                    toJson(diagnosisRequest));

                    if (diagnosisResponse.statusCode() < 200
        || diagnosisResponse.statusCode() >= 300) {
    throw new IllegalStateException(
            formatAiServiceError(
                    diagnosisResponse,
                    "Failure diagnosis"
            )
    );
}

            Map<?, ?> diagnosisResponseData = objectMapper.readValue(
                    diagnosisResponse.body(), Map.class);

            if (!(diagnosisResponseData.get("diagnosis")
                    instanceof Map<?, ?> diagnosis)) {
                throw new IllegalStateException(
                        "Invalid Gemini diagnosis response.");
            }

            saveStep(
                    run,
                    stepNumber++,
                    "FAILURE_DIAGNOSED_" + validationAttempt,
                    "Gemini diagnosed validation failures",
                    Map.of("validationAttempt", validationAttempt),
                    diagnosis);

            boolean retryRecommended =
                    Boolean.TRUE.equals(diagnosis.get("retry_recommended"));

            if (!retryRecommended) {
                System.out.println(
                        "Gemini does not recommend another correction.");
                break;
            }

            // STEP 5: Build verified correction allowlist

            java.util.Set<String> allowedFiles = new java.util.LinkedHashSet<>();

            // Include files from the original patch.
            Object originalChanges = patches.get("changes");

            if (originalChanges instanceof List<?> originalChangeList) {
                for (Object item : originalChangeList) {
                    if (item instanceof Map<?, ?> change
                            && change.get("file") instanceof String file) {
                        allowedFiles.add(file);
                    }
                }
            }

            // Include verified files from the implementation plan.
            Object plannedFiles = savedPlan.get("files_to_modify");

            if (plannedFiles instanceof List<?> plannedFileList) {
                for (Object item : plannedFileList) {
                    if (item instanceof Map<?, ?> fileInfo
                            && Boolean.TRUE.equals(fileInfo.get("verified_existing"))
                            && fileInfo.get("file") instanceof String file) {
                        allowedFiles.add(file);
                    }
                }
            }

            // Include related files identified by the implementation plan.
            // Include only verified existing related files.
Object relatedFiles = savedPlan.get("related_files_to_review");

if (relatedFiles instanceof List<?> relatedFileList) {
    for (Object item : relatedFileList) {
        if (item instanceof Map<?, ?> fileInfo
                && Boolean.TRUE.equals(fileInfo.get("verified_existing"))
                && fileInfo.get("file") instanceof String file) {
            allowedFiles.add(file);
        }
    }
}
            if (allowedFiles.isEmpty()) {
                throw new IllegalStateException(
                        "No verified files available for autonomous corrections.");
            }

            // STEP 6: Generate corrections

            Map<String, Object> correctionRequest = Map.of(
                    "workspace_path", workspacePath,
                    "diagnosis", diagnosis,
                    "allowed_files", allowedFiles);

            HttpResponse<String> correctionResponse = sendJsonRequest(
                    "http://127.0.0.1:8000/agent-workspaces/generate-corrections",
                    toJson(correctionRequest));


                    if (correctionResponse.statusCode() < 200
        || correctionResponse.statusCode() >= 300) {
    throw new IllegalStateException(
            formatAiServiceError(
                    correctionResponse,
                    "Correction generation"
            )
    );
}


            Map<?, ?> correctionResponseData = objectMapper.readValue(
                    correctionResponse.body(), Map.class);

            if (!(correctionResponseData.get("corrections")
                    instanceof Map<?, ?> corrections)
                    || !(corrections.get("changes")
                    instanceof List<?> correctionChanges)
                    || correctionChanges.isEmpty()) {
                throw new IllegalStateException(
                        "Gemini returned invalid corrections.");
            }

            // STEP 6: Apply corrections to scratch workspace

            Map<String, Object> correctionApplyRequest = Map.of(
                    "workspace_path", workspacePath,
                    "patches", corrections);

            HttpResponse<String> correctionApplyResponse = sendJsonRequest(
                    "http://127.0.0.1:8000/agent-workspaces/apply-patches",
                    toJson(correctionApplyRequest));

            if (correctionApplyResponse.statusCode() < 200
                    || correctionApplyResponse.statusCode() >= 300) {
                throw new IllegalStateException(
                        "Correction application failed: "
                                + correctionApplyResponse.body());
            }

            Map<?, ?> correctionApplication = objectMapper.readValue(
                    correctionApplyResponse.body(), Map.class);

            if (!"success".equals(correctionApplication.get("status"))) {
                throw new IllegalStateException(
                        "Correction application was not confirmed.");
            }

            // Merge corrections while preserving original file contents.

            patches = patchMergeHelper.merge(
                patches, corrections, allowedFiles);

            retryCount++;

            run.setRetryCount(retryCount);
            agentRunRepository.save(run);

            saveStep(
                    run,
                    stepNumber++,
                    "CORRECTIONS_APPLIED_" + retryCount,
                    "Gemini corrections applied to scratch workspace",
                    Map.of("retryCount", retryCount),
                    Map.of(
                            "correctionCount", correctionChanges.size(),
                            "application", correctionApplication));

            System.out.println(
                    "CORRECTION ATTEMPT " + retryCount
                            + " APPLIED. Revalidating...");
        }

        if (!"PASSED".equals(finalStatus)) {
            throw new IllegalStateException(
                    "Autonomous validation did not pass. "
                            + "Patch cannot be marked ready for approval."
            );
        }

        // STEP 7: Save final patch and report

        patch.setPatchJson(toJson(patches));
        patch.setStatus("VALIDATED");

        Object finalChanges = patches.get("changes");

        if (finalChanges instanceof List<?> changes) {
            patch.setTotalChanges(changes.size());
        }

        agentPatchRepository.saveAndFlush(patch);

        String finalReport =
                "Autonomous validation report\n"
                + "Final validation status: " + finalStatus + "\n"
                + "Validation attempts: " + validationAttempt + "\n"
                + "Correction attempts: " + retryCount + "\n"
                + "Maximum correction attempts: "
                + MAX_CORRECTION_ATTEMPTS + "\n"
                + "Total tests: " + lastValidation.get("totalTests") + "\n"
                + "Failures: " + lastValidation.get("failures") + "\n"
                + "Errors: " + lastValidation.get("errors") + "\n"
                + "Skipped: " + lastValidation.get("skipped") + "\n"
                + "Human approval required before experiment application.";

        run.setFinalReport(finalReport);
        run.setStatus("PATCHES_READY");
        run.setCompletedAt(LocalDateTime.now());
        run.setErrorMessage(null);

        agentRunRepository.save(run);

        saveStep(
                run,
                stepNumber,
                "AUTONOMOUS_VALIDATION_COMPLETED",
                "Autonomous validation workflow completed",
                Map.of("patchId", patchId),
                Map.of(
                        "finalStatus", finalStatus,
                        "retryCount", retryCount,
                        "report", finalReport));

        System.out.println(
                "AUTONOMOUS WORKFLOW COMPLETED: "
                        + runId + " STATUS: " + finalStatus);

    } catch (Exception error) {

        markRunFailed(
                run,
                error,
                99,
                "AUTONOMOUS_VALIDATION_FAILED");
    }
}


private Map<String, Object> mergeCorrectionsIntoOriginalPatch(
        Map<String, Object> originalPatch,
        Map<?, ?> corrections,
        java.util.Set<String> allowedFiles) {

    try {
        Object originalChangesObject = originalPatch.get("changes");
        Object correctionChangesObject = corrections.get("changes");

        if (!(originalChangesObject instanceof List<?> originalChanges)
                || !(correctionChangesObject instanceof List<?> correctionChanges)) {
            throw new IllegalStateException(
                    "Invalid patch changes structure.");
        }

        if (allowedFiles == null || allowedFiles.isEmpty()) {
            throw new IllegalStateException(
                    "Verified correction allowlist is empty.");
        }

        List<Map<String, Object>> mergedChanges = new java.util.ArrayList<>();

        Map<String, Map<String, Object>> changesByFile =
                new java.util.LinkedHashMap<>();

        // Preserve all original patch entries.
        for (Object item : originalChanges) {
            if (!(item instanceof Map<?, ?> itemMap)) {
                throw new IllegalStateException(
                        "Invalid original patch entry.");
            }

            Map<String, Object> change = new java.util.LinkedHashMap<>();

            itemMap.forEach((key, value) ->
                    change.put(String.valueOf(key), value));

            Object fileObject = change.get("file");

            if (!(fileObject instanceof String file)
                    || file.isBlank()
                    || !allowedFiles.contains(file)
                    || changesByFile.containsKey(file)) {
                throw new IllegalStateException(
                        "Invalid, unauthorized, or duplicate original patch file.");
            }

            changesByFile.put(file, change);
            mergedChanges.add(change);
        }

        java.util.Set<String> processedFiles = new java.util.HashSet<>();

        // Merge corrections into existing files or add verified related files.
        for (Object item : correctionChanges) {
            if (!(item instanceof Map<?, ?> correction)) {
                throw new IllegalStateException(
                        "Invalid correction entry.");
            }

            Object fileObject = correction.get("file");
            Object newContent = correction.get("new_content");

            if (!(fileObject instanceof String file)
                    || file.isBlank()
                    || !(newContent instanceof String content)
                    || content.isBlank()) {
                throw new IllegalStateException(
                        "Correction is missing a valid file or new_content.");
            }

            // Reject files outside the verified dependency allowlist.
            if (!allowedFiles.contains(file)) {
                throw new IllegalStateException(
                        "Correction targets a file outside the verified allowlist: "
                                + file);
            }

            if (!processedFiles.add(file)) {
                throw new IllegalStateException(
                        "Duplicate correction for file: " + file);
            }

            Map<String, Object> existingChange = changesByFile.get(file);

            if (existingChange != null) {
                // Preserve the original baseline and operation.
                existingChange.put("new_content", content);
            } else {
                // Additional verified dependency file.
                Object originalContent = correction.get("original_content");
                Object operation = correction.get("operation");

                if (!(originalContent instanceof String)
                        || !"modify".equals(operation)) {
                    throw new IllegalStateException(
                            "Additional file correction must include original_content "
                                    + "and operation=modify: " + file);
                }

                Map<String, Object> newChange =
                        new java.util.LinkedHashMap<>();

                newChange.put("file", file);
                newChange.put("operation", "modify");
                newChange.put("summary", correction.get("summary"));
                newChange.put("original_content", originalContent);
                newChange.put("new_content", content);

                changesByFile.put(file, newChange);
                mergedChanges.add(newChange);
            }
        }

        Map<String, Object> mergedPatch =
                new java.util.LinkedHashMap<>(originalPatch);

        mergedPatch.put("changes", mergedChanges);

        return mergedPatch;

    } catch (Exception error) {
        throw new IllegalStateException(
                "Unable to merge autonomous corrections into original patch.",
                error);
    }
}


public Map<String, Object> approveGeneratedPatch(
    Long projectId,
    Long runId,
    Long patchId,
    String comment){

    AgentRun run = agentRunRepository
            .findByIdAndProjectId(runId, projectId)
            .orElseThrow(() ->
                    new IllegalArgumentException("Agent run not found."));

    if (!"PATCHES_READY".equals(run.getStatus())) {
        throw new IllegalStateException(
                "Agent run is not ready for approval.");
    }

    Experiment experiment = run.getExperiment();

    if (experiment == null) {
        throw new IllegalStateException(
                "This agent run has no associated experiment.");
    }

    AgentPatch patch = agentPatchRepository
            .findByIdAndAgentRunIdAndExperimentId(
                    patchId,
                    runId,
                    experiment.getId())
            .orElseThrow(() ->
                    new IllegalArgumentException("Patch not found."));

                    if (!"VALIDATED".equals(patch.getStatus())) {
                        throw new IllegalStateException(
                                "Only successfully validated patches can be approved.");
                    }

                    if (!"PENDING".equals(patch.getApprovalStatus())) {
                        throw new IllegalStateException(
                                "This patch already has an approval decision.");
                    }

    patch.setApprovalStatus("APPROVED");
    patch.setApprovedAt(LocalDateTime.now());
    agentPatchRepository.saveAndFlush(patch);

    patch.setApprovalComment(
        comment == null || comment.isBlank()
                ? "Approved without comment."
                : comment.trim()
);

    return Map.of(
            "agentRunId", runId,
            "patchId", patchId,
            "patchStatus", patch.getStatus(),
            "message", "Patch approved successfully."
    );
}
    // --------------------------------------------------
    // SAFE AGENT PATCH APPLICATION
    // Applies a specific generated patch to its own experiment.
    // --------------------------------------------------

    public Map<String, Object> applyGeneratedPatch(
            Long projectId,
            Long runId,
            Long patchId) throws Exception {

        // 1. Verify that the run belongs to this project.
        AgentRun run = agentRunRepository
                .findByIdAndProjectId(runId, projectId)
                .orElseThrow(() ->
                        new IllegalArgumentException("Agent run not found."));

        if (!"PATCHES_READY".equals(run.getStatus())) {
            throw new IllegalStateException(
                    "Agent run is not ready for patch application. Current status: "
                            + run.getStatus()
            );
        }

        // 2. Verify that the run has an experiment.
        Experiment experiment = run.getExperiment();

        if (experiment == null) {
            throw new IllegalStateException(
                    "This agent run has no associated experiment.");
        }

        Long experimentId = experiment.getId();

        // 3. Retrieve the exact patch and verify ownership.
        AgentPatch patch = agentPatchRepository
                .findByIdAndAgentRunIdAndExperimentId(
                        patchId,
                        runId,
                        experimentId
                )
                .orElseThrow(() ->
                        new IllegalArgumentException(
                                "Patch does not belong to this agent run and experiment."
                        ));

                        if (!"APPROVED".equals(patch.getApprovalStatus())) {
                            throw new IllegalStateException(
                                    "Patch cannot be applied without human approval. Current approval status: "
                                            + patch.getApprovalStatus()
                            );
                        }


        // 4. Retrieve the repository associated with the project.
        Project project = projectRepository.findById(projectId)
                .orElseThrow(() ->
                        new IllegalArgumentException("Project not found."));

        // 5. Read the stored patch JSON.
        Map<?, ?> patches = objectMapper.readValue(
                patch.getPatchJson(),
                Map.class
        );

        if (patches == null || !(patches.get("changes") instanceof List<?> changes)
                || changes.isEmpty()) {
            throw new IllegalStateException(
                    "Stored patch does not contain valid changes.");
        }

        // 6. Prepare the autonomous application request.
        Map<String, Object> applyRequest = Map.of(
                "agent_run_id", runId,
                "patch_id", patchId,
                "patches", patches
        );

        String requestJson = toJson(applyRequest);

        String url = "http://127.0.0.1:8000/repositories/"
                + project.getName()
                + "/experiments/"
                + experimentId
                + "/agent-apply-patches";

        // 7. Send the request to FastAPI.
        HttpResponse<String> response = sendJsonRequest(
                url,
                requestJson
        );

        if (response.statusCode() < 200
                || response.statusCode() >= 300) {
            throw new IllegalStateException(
                    "FastAPI patch application failed: "
                            + response.body()
            );
        }

        Map<?, ?> applicationResult = objectMapper.readValue(
                response.body(),
                Map.class
        );

        if (applicationResult == null
                || !"success".equals(applicationResult.get("status"))) {
            throw new IllegalStateException(
                    "FastAPI did not confirm successful patch application.");
        }

        // 8. Update the database only after FastAPI confirms success.
        patch.setStatus("APPLIED");
        agentPatchRepository.saveAndFlush(patch);

        run.setStatus("PATCHES_APPLIED");
        run.setErrorMessage(null);
        agentRunRepository.save(run);

        // 9. Record the application in agent execution history.
        saveStep(
                run,
                6,
                "AGENT_PATCHES_APPLIED",
                "Generated patches were applied to the isolated experiment",
                Map.of(
                        "patchId", patchId,
                        "experimentId", experimentId,
                        "totalChanges", changes.size()
                ),
                applicationResult
        );

        return Map.of(
                "agentRunId", runId,
                "patchId", patchId,
                "experimentId", experimentId,
                "totalChanges", changes.size(),
                "agentRunStatus", run.getStatus(),
                "patchStatus", patch.getStatus(),
                "application", applicationResult
        );
    }

    public Map<String, Object> rejectGeneratedPatch(
        Long projectId,
        Long runId,
        Long patchId,
        String comment) {

    AgentRun run = agentRunRepository
            .findByIdAndProjectId(runId, projectId)
            .orElseThrow(() ->
                    new IllegalArgumentException("Agent run not found."));

    if (!"PATCHES_READY".equals(run.getStatus())) {
        throw new IllegalStateException(
                "Agent run is not ready for review.");
    }

    Experiment experiment = run.getExperiment();

    if (experiment == null) {
        throw new IllegalStateException(
                "This agent run has no associated experiment.");
    }

    AgentPatch patch = agentPatchRepository
            .findByIdAndAgentRunIdAndExperimentId(
                    patchId, runId, experiment.getId())
            .orElseThrow(() ->
                    new IllegalArgumentException("Patch not found."));

    if (!"VALIDATED".equals(patch.getStatus())) {
        throw new IllegalStateException(
                "Only validated patches can be rejected.");
    }

    if (!"PENDING".equals(patch.getApprovalStatus())) {
        throw new IllegalStateException(
                "This patch already has an approval decision.");
    }

    patch.setApprovalStatus("REJECTED");
    patch.setApprovalComment(
            comment == null || comment.isBlank()
                    ? "No rejection reason provided."
                    : comment.trim());

    agentPatchRepository.saveAndFlush(patch);

    return Map.of(
            "agentRunId", runId,
            "patchId", patchId,
            "approvalStatus", patch.getApprovalStatus(),
            "comment", patch.getApprovalComment(),
            "message", "Patch rejected successfully."
    );
}

    // --------------------------------------------------
    // HTTP HELPERS
    // --------------------------------------------------

    private String formatAiServiceError(
            HttpResponse<String> response,
            String operation) {

        String fallback = operation
                + " failed (HTTP "
                + response.statusCode()
                + ").";

        try {
            Map<?, ?> root = objectMapper.readValue(
                    response.body(),
                    Map.class
            );

            Object detail = root.get("detail");

            if (detail instanceof Map<?, ?> detailMap) {
                Object error = detailMap.get("error");
                Object message = detailMap.get("message");

                if (error instanceof String errorCode
                        && message instanceof String errorMessage) {
                    return errorCode + ": " + errorMessage;
                }
            }

            if (detail instanceof String detailMessage) {
                return operation + " failed: " + detailMessage;
            }

        } catch (Exception ignored) {
            // Use the fallback for unexpected response formats.
        }

        return fallback;
    }



    HttpResponse<String> sendJsonRequest(
            String url,
            String jsonBody) throws Exception {

        HttpRequest request = HttpRequest.newBuilder()
                .uri(URI.create(url))
                .version(HttpClient.Version.HTTP_1_1)
                .header("Content-Type", "application/json")
                .header("Accept", "application/json")
                .POST(HttpRequest.BodyPublishers.ofByteArray(
                        jsonBody.getBytes(StandardCharsets.UTF_8)
                ))
                .build();

        return httpClient.send(
                request,
                HttpResponse.BodyHandlers.ofString()
        );
    }

    private String toJson(Object value) {

        try {
            return objectMapper.writeValueAsString(value);

        } catch (Exception error) {
            throw new IllegalStateException(
                    "Unable to serialize JSON data.",
                    error
            );
        }
    }

    // --------------------------------------------------
    // AGENT STEP HISTORY
    // --------------------------------------------------

    private void saveStep(
            AgentRun run,
            int stepNumber,
            String stepType,
            String description,
            Object input,
            Object output) {

        AgentStep step = new AgentStep();

        step.setAgentRun(run);
        step.setStepNumber(stepNumber);
        step.setStepType(stepType);
        step.setDescription(description);
        step.setInput(toSafeJson(input));
        step.setOutput(toSafeJson(output));
        step.setStatus("COMPLETED");

        agentStepRepository.save(step);
    }

    private String toSafeJson(Object value) {

        String json = toJson(value);

        if (json.length() > 9500) {
            return json.substring(0, 9500) + "... [truncated]";
        }

        return json;
    }

    // --------------------------------------------------
    // FAILURE HANDLING
    // --------------------------------------------------

    private void markRunFailed(
            AgentRun run,
            Exception error,
            int stepNumber,
            String stepType) {

        String message = error.getMessage() != null
                ? error.getMessage()
                : "Unknown agent execution error.";

        run.setStatus("FAILED");
        run.setErrorMessage(message);
        run.setCompletedAt(LocalDateTime.now());

        agentRunRepository.save(run);

        saveStep(
                run,
                stepNumber,
                stepType,
                "Agent execution failed",
                Map.of("task", run.getTask()),
                Map.of("error", message)
        );

        error.printStackTrace();
    }
}
