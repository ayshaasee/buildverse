
package com.buildverse.backend.service;

import java.util.List;

import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;

import com.buildverse.backend.dto.AgentRunResponse;
import com.buildverse.backend.dto.AgentStepResponse;
import com.buildverse.backend.entity.AgentRun;
import com.buildverse.backend.entity.AgentStep;
import com.buildverse.backend.entity.Experiment;
import com.buildverse.backend.entity.Project;
import com.buildverse.backend.repository.AgentRunRepository;
import com.buildverse.backend.repository.AgentStepRepository;
import com.buildverse.backend.repository.ProjectRepository;
import com.buildverse.backend.repository.AgentPatchRepository;

@Service
public class AgentOrchestratorService {

    private final AgentRunRepository agentRunRepository;
    private final AgentStepRepository agentStepRepository;
    private final ProjectRepository projectRepository;
    private final ExperimentService experimentService;
    private final AgentPatchRepository agentPatchRepository;

    public AgentOrchestratorService(
        AgentRunRepository agentRunRepository,
        AgentStepRepository agentStepRepository,
        AgentPatchRepository agentPatchRepository,
        ProjectRepository projectRepository,
        ExperimentService experimentService) {
    
        this.agentRunRepository = agentRunRepository;
        this.agentStepRepository = agentStepRepository;
        this.agentPatchRepository = agentPatchRepository;
        this.projectRepository = projectRepository;
        this.experimentService = experimentService;
    }

@Transactional
public AgentRunResponse createRun(
        Long projectId,
        String task,
        Long experimentId) {

    if (task == null || task.isBlank()) {
        throw new IllegalArgumentException(
                "Agent task cannot be empty."
        );
    }

    if (task.length() > 3000) {
        throw new IllegalArgumentException(
                "Agent task cannot exceed 3000 characters."
        );
    }

    Project project = projectRepository.findById(projectId)
            .orElseThrow(() ->
                    new IllegalArgumentException("Project not found."));

    AgentRun run = new AgentRun();
    run.setTask(task.trim());
    run.setProject(project);
    run.setStatus("QUEUED");

    if (experimentId != null) {
        Experiment experiment = experimentService.getExperimentForProject(
                experimentId,
                projectId
        );
        System.out.println("CREATION EXPERIMENT STATUS: "
        + experiment.getStatus());

System.out.println("CREATION WORKSPACE PATH: "
        + experiment.getWorkspacePath());
        if ("FAILED".equals(experiment.getStatus())
            || "CREATED".equals(experiment.getStatus())) {
    
        throw new IllegalStateException(
                "Selected experiment workspace is not ready."
        );
    }

        run.setExperiment(experiment);
    }

    run = agentRunRepository.save(run);

    saveStep(
            run,
            1,
            "TASK_RECEIVED",
            "Developer task received",
            task.trim(),
            "Task saved and waiting for agent execution.",
            "COMPLETED"
    );

    return AgentRunResponse.from(run, experimentId);
}

    @Transactional(readOnly = true)
    public List<AgentRunResponse> getRuns(Long projectId) {

        if (!projectRepository.existsById(projectId)) {
            throw new IllegalArgumentException("Project not found.");
        }

        return agentRunRepository
                .findByProjectIdOrderByCreatedAtDesc(projectId)
                .stream()
                .map(AgentRunResponse::from)
                .toList();
    }

    @Transactional(readOnly = true)
    public AgentRunResponse getRun(Long projectId, Long runId) {

        AgentRun run = findRun(projectId, runId);

        return AgentRunResponse.from(run);
    }

    @Transactional(readOnly = true)
    public List<AgentStepResponse> getSteps(
            Long projectId,
            Long runId) {

        findRun(projectId, runId);

        return agentStepRepository
                .findByAgentRunIdOrderByStepNumberAsc(runId)
                .stream()
                .map(AgentStepResponse::from)
                .toList();
    }

    @Transactional
    public AgentStep saveStep(
            AgentRun run,
            int stepNumber,
            String stepType,
            String description,
            String input,
            String output,
            String status) {

        AgentStep step = new AgentStep();

        step.setAgentRun(run);
        step.setStepNumber(stepNumber);
        step.setStepType(stepType);
        step.setDescription(description);
        step.setInput(input);
        step.setOutput(output);
        step.setStatus(status);

        return agentStepRepository.save(step);
    }

    @Transactional
public void deleteRun(Long projectId, Long runId) {

    AgentRun run = findRun(projectId, runId);

    String status = run.getStatus() == null
            ? ""
            : run.getStatus().trim().toUpperCase();

    List<String> activeStatuses = List.of(
            "QUEUED",
            "RUNNING",
            "GENERATING_PATCHES",
            "PATCH_GENERATION_RUNNING",
            "AUTONOMOUS_RUNNING",
            "VALIDATING"
    );

    if (activeStatuses.contains(status)) {
        throw new IllegalStateException(
                "Cannot delete an Agent Run while it is active. "
                + "Wait until execution or validation finishes."
        );
    }

    // Delete child records first.
    agentPatchRepository.deleteByAgentRunId(runId);
    agentStepRepository.deleteByAgentRunId(runId);

    // Delete only the AgentRun, not its linked Experiment.
    agentRunRepository.delete(run);
}

    private AgentRun findRun(Long projectId, Long runId) {

        return agentRunRepository
                .findByIdAndProjectId(runId, projectId)
                .orElseThrow(() ->
                        new IllegalArgumentException("Agent run not found."));
    }
}
