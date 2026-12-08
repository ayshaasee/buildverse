package com.buildverse.backend.service;

import java.util.List;

import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;

import com.buildverse.backend.dto.ValidationComparisonResponse;
import com.buildverse.backend.dto.ValidationResultRequest;
import com.buildverse.backend.dto.ValidationResultResponse;
import com.buildverse.backend.entity.Experiment;
import com.buildverse.backend.entity.ValidationResult;
import com.buildverse.backend.repository.ExperimentRepository;
import com.buildverse.backend.repository.ValidationResultRepository;
import com.buildverse.backend.service.ExperimentEventService;

@Service
public class ValidationResultService {

    private final ValidationResultRepository validationResultRepository;
    private final ExperimentRepository experimentRepository;
    private final ExperimentEventService experimentEventService;

    public ValidationResultService(
        ValidationResultRepository validationResultRepository,
        ExperimentRepository experimentRepository,
        ExperimentEventService experimentEventService) {

    this.validationResultRepository = validationResultRepository;
    this.experimentRepository = experimentRepository;
    this.experimentEventService = experimentEventService;
}

       @Transactional
    public ValidationResultResponse saveValidationResult(
            Long projectId,
            Long experimentId,
            ValidationResultRequest request) {

                if (request.getStatus() == null
                   || !List.of("PASSED", "FAILED", "ERROR")
                           .contains(request.getStatus().toUpperCase())) {
               throw new IllegalArgumentException("Invalid validation status.");
           }

           if (request.getTotalTests() < 0
                   || request.getFailures() < 0
                   || request.getErrors() < 0
                   || request.getSkipped() < 0) {
               throw new IllegalArgumentException("Test counts cannot be negative.");
           }

        Experiment experiment = experimentRepository.findById(experimentId)
                .orElseThrow(()
                        -> new IllegalArgumentException("Experiment not found."));

        if (!experiment.getProject().getId().equals(projectId)) {
            throw new IllegalArgumentException(
                    "Experiment does not belong to this project."
            );
        }

        ValidationResult result = new ValidationResult();

        result.setExperiment(experiment);
        result.setStatus(request.getStatus());
        result.setTotalTests(request.getTotalTests());
        result.setFailures(request.getFailures());
        result.setErrors(request.getErrors());
        result.setSkipped(request.getSkipped());
        result.setDurationMillis(request.getDurationMillis());
        result.setStartedAt(
        request.getStartedAt() != null
                ? request.getStartedAt()
                : java.time.LocalDateTime.now()
);

result.setCompletedAt(
        request.getCompletedAt() != null
                ? request.getCompletedAt()
                : java.time.LocalDateTime.now()
);
        result.setBuildOutput(request.getBuildOutput());
        result.setFailureDetails(request.getFailureDetails());

        ValidationResult savedResult =
        validationResultRepository.save(result);

String validationStatus = request.getStatus().toUpperCase();

experiment.setStatus(
        "PASSED".equals(validationStatus)
                ? "VALIDATED"
                : "VALIDATION_FAILED"
);

experimentRepository.save(experiment);

// Record validation activity
String eventType = "PASSED".equals(validationStatus)
        ? "VALIDATED"
        : "VALIDATION_FAILED";

String description = "PASSED".equals(validationStatus)
        ? "Experiment validation passed"
        : "Experiment validation failed";

String details = String.format(
        "Status: %s | Total tests: %d | Failures: %d | Errors: %d | Skipped: %d",
        validationStatus,
        request.getTotalTests(),
        request.getFailures(),
        request.getErrors(),
        request.getSkipped()
);

experimentEventService.recordEvent(
        experiment,
        eventType,
        description,
        details
);

return new ValidationResultResponse(savedResult);

           
    }
    

    
    @Transactional(readOnly = true)
    public List<ValidationResultResponse> getValidationHistory(
            Long projectId,
            Long experimentId) {

        Experiment experiment = experimentRepository.findById(experimentId)
                .orElseThrow(()
                        -> new IllegalArgumentException("Experiment not found."));

        if (!experiment.getProject().getId().equals(projectId)) {
            throw new IllegalArgumentException(
                    "Experiment does not belong to this project."
            );
        }

        return validationResultRepository
                .findByExperimentIdOrderByStartedAtDesc(experimentId)
                .stream()
                .map(ValidationResultResponse::new)
                .toList();
    }

    @Transactional(readOnly = true)
    public ValidationComparisonResponse compareValidations(
            Long projectId,
            Long firstExperimentId,
            Long secondExperimentId) {

        if (firstExperimentId.equals(secondExperimentId)) {
            throw new IllegalArgumentException(
                    "Select two different experiments."
            );
        }

        Experiment firstExperiment = experimentRepository
                .findById(firstExperimentId)
                .orElseThrow(()
                        -> new IllegalArgumentException(
                                "First experiment not found."
                        ));

        Experiment secondExperiment = experimentRepository
                .findById(secondExperimentId)
                .orElseThrow(()
                        -> new IllegalArgumentException(
                                "Second experiment not found."
                        ));

        if (!firstExperiment.getProject().getId().equals(projectId)
                || !secondExperiment.getProject().getId().equals(projectId)) {
            throw new IllegalArgumentException(
                    "Both experiments must belong to this project."
            );
        }

        ValidationResultResponse firstValidation
                = validationResultRepository
                        .findFirstByExperimentIdOrderByStartedAtDesc(
                                firstExperimentId
                        )
                        .map(ValidationResultResponse::new)
                        .orElse(null);

        ValidationResultResponse secondValidation
                = validationResultRepository
                        .findFirstByExperimentIdOrderByStartedAtDesc(
                                secondExperimentId
                        )
                        .map(ValidationResultResponse::new)
                        .orElse(null);

        return new ValidationComparisonResponse(
                firstExperimentId,
                secondExperimentId,
                firstValidation,
                secondValidation
        );
    }
}