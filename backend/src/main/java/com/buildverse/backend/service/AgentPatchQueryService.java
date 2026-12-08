
package com.buildverse.backend.service;

import java.util.LinkedHashMap;
import java.util.Map;

import org.springframework.http.HttpStatus;
import org.springframework.stereotype.Service;
import org.springframework.web.server.ResponseStatusException;

import com.buildverse.backend.entity.AgentPatch;
import com.buildverse.backend.repository.AgentPatchRepository;
import com.buildverse.backend.repository.AgentRunRepository;

import tools.jackson.databind.ObjectMapper;

@Service
public class AgentPatchQueryService {

    private final AgentRunRepository agentRunRepository;
    private final AgentPatchRepository agentPatchRepository;
    private final ObjectMapper objectMapper;

    public AgentPatchQueryService(
            AgentRunRepository agentRunRepository,
            AgentPatchRepository agentPatchRepository,
            ObjectMapper objectMapper) {

        this.agentRunRepository = agentRunRepository;
        this.agentPatchRepository = agentPatchRepository;
        this.objectMapper = objectMapper;
    }

    public Map<String, Object> getLatestPatch(Long projectId, Long runId) {

        // Verify that this run belongs to the requested project.
        var run = agentRunRepository.findByIdAndProjectId(runId, projectId)
                .orElseThrow(() -> new ResponseStatusException(
                        HttpStatus.NOT_FOUND, "Agent run not found."));

        // Retrieve the most recently generated patch.
        AgentPatch patch = agentPatchRepository
                .findTopByAgentRunIdOrderByCreatedAtDesc(runId)
                .orElseThrow(() -> new ResponseStatusException(
                        HttpStatus.NOT_FOUND, "No patches found for this agent run."));

        Map<String, Object> response = new LinkedHashMap<>();

        response.put("patchId", patch.getId());
        response.put("agentRunId", run.getId());
        response.put("experimentId", patch.getExperiment().getId());
        response.put("status", patch.getStatus());
response.put("approvalStatus", patch.getApprovalStatus());
response.put("approvalComment", patch.getApprovalComment());
response.put("approvedAt", patch.getApprovedAt());
response.put("totalChanges", patch.getTotalChanges());
response.put("createdAt", patch.getCreatedAt());

        try {
            Map<?, ?> patches = objectMapper.readValue(
                    patch.getPatchJson(), Map.class);

            response.put("patches", patches);

        } catch (Exception exception) {
            throw new IllegalStateException(
                    "Unable to read the generated patch data.", exception);
        }

        return response;
    }
}
