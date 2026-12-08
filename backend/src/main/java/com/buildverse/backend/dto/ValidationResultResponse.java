package com.buildverse.backend.dto;

import java.time.LocalDateTime;

import com.buildverse.backend.entity.ValidationResult;

public class ValidationResultResponse {

    private Long id;
    private Long experimentId;
    private String status;
    private int totalTests;
    private int failures;
    private int errors;
    private int skipped;
    private Long durationMillis;
    private LocalDateTime startedAt;
    private LocalDateTime completedAt;
    private String buildOutput;
    private String failureDetails;

    public ValidationResultResponse(ValidationResult result) {
        this.id = result.getId();
        this.experimentId = result.getExperiment().getId();
        this.status = result.getStatus();
        this.totalTests = result.getTotalTests();
        this.failures = result.getFailures();
        this.errors = result.getErrors();
        this.skipped = result.getSkipped();
        this.durationMillis = result.getDurationMillis();
        this.startedAt = result.getStartedAt();
        this.completedAt = result.getCompletedAt();
        this.buildOutput = result.getBuildOutput();
        this.failureDetails = result.getFailureDetails();
    }

    public Long getId() {
        return id;
    }

    public Long getExperimentId() {
        return experimentId;
    }

    public String getStatus() {
        return status;
    }

    public int getTotalTests() {
        return totalTests;
    }

    public int getFailures() {
        return failures;
    }

    public int getErrors() {
        return errors;
    }

    public int getSkipped() {
        return skipped;
    }

    public Long getDurationMillis() {
        return durationMillis;
    }

    public LocalDateTime getStartedAt() {
        return startedAt;
    }

    public LocalDateTime getCompletedAt() {
        return completedAt;
    }

    public String getBuildOutput() {
        return buildOutput;
    }

    public String getFailureDetails() {
        return failureDetails;
    }
}
