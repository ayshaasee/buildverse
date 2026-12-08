
package com.buildverse.backend.dto;

import java.time.LocalDateTime;

import com.buildverse.backend.entity.AgentRun;

public record AgentRunResponse(
        Long id,
        String task,
        Long projectId,
        Long experimentId,
        String status,
        String finalReport,
        String errorMessage,
        int retryCount,
        LocalDateTime createdAt,
        LocalDateTime startedAt,
        LocalDateTime completedAt
) {
    public static AgentRunResponse from(AgentRun run) {
        return new AgentRunResponse(
                run.getId(),
                run.getTask(),
                run.getProject().getId(),
                run.getExperiment() != null
                        ? run.getExperiment().getId()
                        : null,
                run.getStatus(),
                run.getFinalReport(),
                run.getErrorMessage(),
                run.getRetryCount(),
                run.getCreatedAt(),
                run.getStartedAt(),
                run.getCompletedAt()
        );
    }
    public static AgentRunResponse from(
        AgentRun run,
        Long experimentId) {

    return new AgentRunResponse(
            run.getId(),
            run.getTask(),
            run.getProject().getId(),
            experimentId,
            run.getStatus(),
            run.getFinalReport(),
            run.getErrorMessage(),
            run.getRetryCount(),
            run.getCreatedAt(),
            run.getStartedAt(),
            run.getCompletedAt()
    );
}
}
