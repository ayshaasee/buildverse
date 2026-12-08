
package com.buildverse.backend.dto;

import java.time.LocalDateTime;

import com.buildverse.backend.entity.AgentStep;

public record AgentStepResponse(
        Long id,
        int stepNumber,
        String stepType,
        String description,
        String input,
        String output,
        String status,
        LocalDateTime createdAt
) {
    public static AgentStepResponse from(AgentStep step) {
        return new AgentStepResponse(
                step.getId(),
                step.getStepNumber(),
                step.getStepType(),
                step.getDescription(),
                step.getInput(),
                step.getOutput(),
                step.getStatus(),
                step.getCreatedAt()
        );
    }
}
