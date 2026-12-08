
package com.buildverse.backend.controller;

import java.util.List;
import java.util.Map;
import com.buildverse.backend.entity.AgentRun;
import org.springframework.http.HttpStatus;
import org.springframework.http.ResponseEntity;
import org.springframework.web.bind.annotation.CrossOrigin;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.PathVariable;
import org.springframework.web.bind.annotation.PostMapping;
import org.springframework.web.bind.annotation.RequestBody;
import org.springframework.web.bind.annotation.RequestMapping;
import org.springframework.web.bind.annotation.ResponseStatus;
import org.springframework.web.bind.annotation.RestController;
import com.buildverse.backend.repository.AgentRunRepository;
import com.buildverse.backend.dto.AgentRunResponse;
import com.buildverse.backend.dto.AgentStepResponse;
import com.buildverse.backend.service.AgentExecutionService;
import com.buildverse.backend.service.AgentOrchestratorService;
import com.buildverse.backend.service.AgentPatchQueryService;
import org.springframework.web.bind.annotation.DeleteMapping;

@RestController
@RequestMapping("/api/projects/{projectId}/agent-runs")
@CrossOrigin(origins = "http://localhost:5173")
public class AgentController {

    private final AgentOrchestratorService agentOrchestratorService;
    private final AgentExecutionService agentExecutionService;
    private final AgentPatchQueryService agentPatchQueryService;
    private final AgentRunRepository agentRunRepository;

    public AgentController(
        AgentOrchestratorService agentOrchestratorService,
        AgentExecutionService agentExecutionService,
        AgentPatchQueryService agentPatchQueryService,
        AgentRunRepository agentRunRepository) {

    this.agentOrchestratorService = agentOrchestratorService;
    this.agentExecutionService = agentExecutionService;
    this.agentPatchQueryService = agentPatchQueryService;
    this.agentRunRepository = agentRunRepository;
}

    // Create agent run
    @PostMapping
    @ResponseStatus(HttpStatus.CREATED)
    public AgentRunResponse createRun(
            @PathVariable Long projectId,
            @RequestBody Map<String, Object> request) {
    
        String task = (String) request.get("task");
    
        Long experimentId = request.get("experimentId") == null
                ? null
                : Long.valueOf(request.get("experimentId").toString());
    
        return agentOrchestratorService.createRun(
                projectId,
                task,
                experimentId
        );
    }

    // Get all agent runs
    @GetMapping
    public List<AgentRunResponse> getRuns(
            @PathVariable Long projectId) {

        return agentOrchestratorService.getRuns(projectId);
    }

    // Get individual agent run
    @GetMapping("/{runId}")
    public AgentRunResponse getRun(
            @PathVariable Long projectId,
            @PathVariable Long runId) {

        return agentOrchestratorService.getRun(projectId, runId);
    }

    // Get agent execution steps
    @GetMapping("/{runId}/steps")
    public List<AgentStepResponse> getSteps(
            @PathVariable Long projectId,
            @PathVariable Long runId) {

        return agentOrchestratorService.getSteps(projectId, runId);
    }

    @DeleteMapping("/{runId}")
public ResponseEntity<Void> deleteRun(
        @PathVariable Long projectId,
        @PathVariable Long runId) {

    agentOrchestratorService.deleteRun(projectId, runId);

    return ResponseEntity.noContent().build();
}

    // Start asynchronous agent execution
    @PostMapping("/{runId}/execute")
    public ResponseEntity<Map<String, String>> executeRun(
            @PathVariable Long projectId,
            @PathVariable Long runId) {

        agentOrchestratorService.getRun(projectId, runId);

        agentExecutionService.executeRun(projectId, runId);

        return ResponseEntity.accepted().body(
                Map.of(
                        "message", "Agent execution started.",
                        "status", "RUNNING"
                )
        );
    }
    @PostMapping("/{runId}/generate-patches")
    public ResponseEntity<Map<String, String>> generatePatches(
            @PathVariable Long projectId,
            @PathVariable Long runId) {
    
        agentOrchestratorService.getRun(projectId, runId);
    
        agentExecutionService.generatePatches(projectId, runId);
    
        return ResponseEntity.accepted().body(
                Map.of(
                        "message", "Patch generation started.",
                        "status", "GENERATING_PATCHES"
                )
        );
    }

    
    @GetMapping("/{runId}/patches")
public Map<String, Object> getPatches(
        @PathVariable Long projectId,
        @PathVariable Long runId) {

    return agentPatchQueryService.getLatestPatch(projectId, runId);
}


// Apply a specific generated patch to the experiment workspace.
@PostMapping("/{runId}/patches/{patchId}/apply")
public ResponseEntity<Map<String, Object>> applyGeneratedPatch(
        @PathVariable Long projectId,
        @PathVariable Long runId,
        @PathVariable Long patchId) throws Exception {

    agentOrchestratorService.getRun(projectId, runId);

    Map<String, Object> result =
            agentExecutionService.applyGeneratedPatch(
                    projectId,
                    runId,
                    patchId
            );

    return ResponseEntity.ok(result);
}

@PostMapping("/{runId}/patches/{patchId}/approve")
public ResponseEntity<Map<String, Object>> approveGeneratedPatch(
        @PathVariable Long projectId,
        @PathVariable Long runId,
        @PathVariable Long patchId,
        @RequestBody Map<String, String> request) {

    return ResponseEntity.ok(
            agentExecutionService.approveGeneratedPatch(
                    projectId,
                    runId,
                    patchId,
                    request.get("comment")
            )
    );
}

@PostMapping("/{runId}/patches/{patchId}/reject")
public ResponseEntity<Map<String, Object>> rejectGeneratedPatch(
        @PathVariable Long projectId,
        @PathVariable Long runId,
        @PathVariable Long patchId,
        @RequestBody Map<String, String> request) {

    return ResponseEntity.ok(
            agentExecutionService.rejectGeneratedPatch(
                    projectId,
                    runId,
                    patchId,
                    request.get("comment")
            )
    );
}

// Start autonomous patch validation and correction workflow.

@PostMapping("/{runId}/patches/{patchId}/autonomous-validation")
public ResponseEntity<Map<String, String>> startAutonomousValidation(
        @PathVariable Long projectId,
        @PathVariable Long runId,
        @PathVariable Long patchId) {

            int claimed = agentRunRepository.claimAutonomousValidation(
                runId,
                projectId
        );
        
        if (claimed == 0) {
            throw new IllegalStateException(
                    "Agent run is not ready for autonomous validation, "
                            + "or validation is already running.");
        }
        
        agentExecutionService.runAutonomousValidation(
                projectId,
                runId,
                patchId
        );

    return ResponseEntity.accepted().body(
            Map.of(
                    "message", "Autonomous validation started.",
                    "status", "AUTONOMOUS_RUNNING"
            )
    );
}
}
