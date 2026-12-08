
package com.buildverse.backend.dto;

import java.time.LocalDateTime;

import com.buildverse.backend.entity.ExperimentEvent;

public record ExperimentEventResponse(
        Long id,
        String eventType,
        String description,
        String details,
        LocalDateTime createdAt
) {
    public static ExperimentEventResponse from(
            ExperimentEvent event) {

        return new ExperimentEventResponse(
                event.getId(),
                event.getEventType(),
                event.getDescription(),
                event.getDetails(),
                event.getCreatedAt()
        );
    }
}
