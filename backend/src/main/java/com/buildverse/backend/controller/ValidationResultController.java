package com.buildverse.backend.controller;

import java.util.List;

import org.springframework.http.HttpStatus;
import org.springframework.web.bind.annotation.CrossOrigin;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.PathVariable;
import org.springframework.web.bind.annotation.PostMapping;
import org.springframework.web.bind.annotation.RequestBody;
import org.springframework.web.bind.annotation.RequestMapping;
import org.springframework.web.bind.annotation.ResponseStatus;
import org.springframework.web.bind.annotation.RestController;
import com.buildverse.backend.dto.ValidationComparisonResponse;

import com.buildverse.backend.dto.ValidationResultRequest;
import com.buildverse.backend.dto.ValidationResultResponse;
import com.buildverse.backend.service.ValidationResultService;

@RestController
@RequestMapping(
        "/api/projects/{projectId}/experiments/{experimentId}/validations"
)
@CrossOrigin(origins = "http://localhost:5173")
public class ValidationResultController {

    private final ValidationResultService validationResultService;

    public ValidationResultController(
            ValidationResultService validationResultService) {
        this.validationResultService = validationResultService;
    }

    @PostMapping
    @ResponseStatus(HttpStatus.CREATED)
    public ValidationResultResponse saveValidationResult(
            @PathVariable Long projectId,
            @PathVariable Long experimentId,
            @RequestBody ValidationResultRequest request) {

        return validationResultService.saveValidationResult(
                projectId,
                experimentId,
                request
        );
    }

    @GetMapping
    public List<ValidationResultResponse> getValidationHistory(
            @PathVariable Long projectId,
            @PathVariable Long experimentId) {

        return validationResultService.getValidationHistory(
                projectId,
                experimentId
        );
    }
    @GetMapping("/compare")
    public ValidationComparisonResponse compareValidations(
            @PathVariable Long projectId,
            @PathVariable Long experimentId,
            @org.springframework.web.bind.annotation.RequestParam Long secondExperimentId) {

        return validationResultService.compareValidations(
                projectId,
                experimentId,
                secondExperimentId
        );
    }
}
