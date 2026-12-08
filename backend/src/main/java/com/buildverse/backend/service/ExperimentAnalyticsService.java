
package com.buildverse.backend.service;

import java.util.List;

import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;

import com.buildverse.backend.dto.ExperimentAnalyticsResponse;
import com.buildverse.backend.entity.Experiment;
import com.buildverse.backend.entity.ValidationResult;
import com.buildverse.backend.repository.ExperimentRepository;
import com.buildverse.backend.repository.ProjectRepository;
import com.buildverse.backend.repository.ValidationResultRepository;
import java.time.LocalDate;
import java.util.ArrayList;
import java.util.Map;
import java.util.TreeMap;

import com.buildverse.backend.dto.ExperimentValidationTrendResponse;

@Service
public class ExperimentAnalyticsService {

    private final ExperimentRepository experimentRepository;
    private final ValidationResultRepository validationResultRepository;
    private final ProjectRepository projectRepository;

    public ExperimentAnalyticsService(
            ExperimentRepository experimentRepository,
            ValidationResultRepository validationResultRepository,
            ProjectRepository projectRepository) {

        this.experimentRepository = experimentRepository;
        this.validationResultRepository = validationResultRepository;
        this.projectRepository = projectRepository;
    }

    @Transactional(readOnly = true)
    public ExperimentAnalyticsResponse getProjectAnalytics(Long projectId) {

        projectRepository.findById(projectId)
                .orElseThrow(() ->
                        new IllegalArgumentException("Project not found."));

        List<Experiment> experiments =
                experimentRepository.findByProjectIdOrderByCreatedAtDesc(
                        projectId
                );

        List<ValidationResult> validations =
                validationResultRepository
                        .findByExperimentProjectIdOrderByStartedAtDesc(
                                projectId
                        );

        long totalExperiments = experiments.size();

        long approved = experiments.stream()
                .filter(e -> "APPROVED".equalsIgnoreCase(
                        e.getApprovalStatus()))
                .count();

        long rejected = experiments.stream()
                .filter(e -> "REJECTED".equalsIgnoreCase(
                        e.getApprovalStatus()))
                .count();

        long pending = experiments.stream()
                .filter(e -> "PENDING".equalsIgnoreCase(
                        e.getApprovalStatus()))
                .count();

        long needingAttention = experiments.stream()
                .filter(e ->
                        "VALIDATION_FAILED".equalsIgnoreCase(e.getStatus())
                        || "FAILED".equalsIgnoreCase(e.getStatus()))
                .count();

        long totalRuns = validations.size();

        long passedRuns = validations.stream()
                .filter(v -> "PASSED".equalsIgnoreCase(v.getStatus()))
                .count();

        long failedRuns = validations.stream()
                .filter(v ->
                        "FAILED".equalsIgnoreCase(v.getStatus())
                        || "ERROR".equalsIgnoreCase(v.getStatus()))
                .count();

        double successRate = totalRuns == 0
                ? 0.0
                : Math.round((passedRuns * 1000.0 / totalRuns)) / 10.0;

        return new ExperimentAnalyticsResponse(
                totalExperiments,
                approved,
                rejected,
                pending,
                needingAttention,
                totalRuns,
                passedRuns,
                failedRuns,
                successRate
        );
    }

    @Transactional(readOnly = true)
public List<ExperimentValidationTrendResponse> getProjectValidationTrend(
        Long projectId) {

    projectRepository.findById(projectId)
            .orElseThrow(() ->
                    new IllegalArgumentException("Project not found."));

    List<ValidationResult> validations =
            validationResultRepository
                    .findByExperimentProjectIdOrderByStartedAtDesc(projectId);

    // No validation history yet.
    LocalDate latestDate = validations.stream()
            .filter(v -> v.getStartedAt() != null)
            .map(v -> v.getStartedAt().toLocalDate())
            .max(LocalDate::compareTo)
            .orElse(null);

    if (latestDate == null) {
        return List.of();
    }

    // Show the 14-day period ending on the latest validation date.
    LocalDate firstDate = latestDate.minusDays(13);

    Map<LocalDate, long[]> dailyCounts = new TreeMap<>();

    for (ValidationResult validation : validations) {
        if (validation.getStartedAt() == null) {
            continue;
        }

        LocalDate date = validation.getStartedAt().toLocalDate();

        if (date.isBefore(firstDate) || date.isAfter(latestDate)) {
            continue;
        }

        long[] counts = dailyCounts.computeIfAbsent(
                date, ignored -> new long[2]);

        String status = validation.getStatus();

        if ("PASSED".equalsIgnoreCase(status)) {
            counts[0]++;
        } else if ("FAILED".equalsIgnoreCase(status)
                || "ERROR".equalsIgnoreCase(status)) {
            counts[1]++;
        }
    }

    List<ExperimentValidationTrendResponse> trend = new ArrayList<>();

    for (int i = 0; i < 14; i++) {
        LocalDate date = firstDate.plusDays(i);
        long[] counts = dailyCounts.getOrDefault(date, new long[2]);

        trend.add(new ExperimentValidationTrendResponse(
                date,
                counts[0],
                counts[1]
        ));
    }

    return trend;
}
}
