
package com.buildverse.backend.dto;

public record ExperimentAnalyticsResponse(
        long totalExperiments,
        long approvedExperiments,
        long rejectedExperiments,
        long pendingExperiments,
        long experimentsNeedingAttention,
        long totalValidationRuns,
        long passedValidationRuns,
        long failedValidationRuns,
        double validationSuccessRate
) {
}
