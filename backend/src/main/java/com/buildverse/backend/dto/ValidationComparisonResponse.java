package com.buildverse.backend.dto;

public class ValidationComparisonResponse {

    private Long firstExperimentId;
    private Long secondExperimentId;

    private ValidationResultResponse firstValidation;
    private ValidationResultResponse secondValidation;

    public ValidationComparisonResponse(
            Long firstExperimentId,
            Long secondExperimentId,
            ValidationResultResponse firstValidation,
            ValidationResultResponse secondValidation) {

        this.firstExperimentId = firstExperimentId;
        this.secondExperimentId = secondExperimentId;
        this.firstValidation = firstValidation;
        this.secondValidation = secondValidation;
    }

    public Long getFirstExperimentId() {
        return firstExperimentId;
    }

    public Long getSecondExperimentId() {
        return secondExperimentId;
    }

    public ValidationResultResponse getFirstValidation() {
        return firstValidation;
    }

    public ValidationResultResponse getSecondValidation() {
        return secondValidation;
    }
}
