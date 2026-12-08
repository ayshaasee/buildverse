package com.buildverse.backend.dto;

import java.time.LocalDate;

public record ExperimentValidationTrendResponse(
        LocalDate date,
        long passedRuns,
        long failedRuns
) {}