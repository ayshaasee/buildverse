
package com.buildverse.backend.controller;

import java.util.List;
import java.util.Map;

import org.springframework.http.HttpStatus;
import org.springframework.http.ResponseEntity;
import org.springframework.web.bind.annotation.CrossOrigin;
import org.springframework.web.bind.annotation.DeleteMapping;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.PathVariable;
import org.springframework.web.bind.annotation.PostMapping;
import org.springframework.web.bind.annotation.PutMapping;
import org.springframework.web.bind.annotation.RequestBody;
import org.springframework.web.bind.annotation.RequestMapping;
import org.springframework.web.bind.annotation.ResponseStatus;
import org.springframework.web.bind.annotation.RestController;
import org.springframework.web.bind.annotation.RequestHeader;
import com.buildverse.backend.dto.ExperimentEventResponse;
import com.buildverse.backend.entity.Experiment;
import com.buildverse.backend.service.ExperimentEventService;
import com.buildverse.backend.service.ExperimentService;

@RestController
@RequestMapping("/api/projects/{projectId}/experiments")
@CrossOrigin(origins = "http://localhost:5173")
public class ExperimentController {

    private final ExperimentEventService experimentEventService;
    private final ExperimentService experimentService;

    public ExperimentController(
            ExperimentService experimentService,
            ExperimentEventService experimentEventService) {

        this.experimentService = experimentService;
        this.experimentEventService = experimentEventService;
    }

    @PostMapping
@ResponseStatus(HttpStatus.CREATED)
public Experiment createExperiment(
        @PathVariable Long projectId,
        @RequestHeader("Idempotency-Key") String idempotencyKey,
        @RequestBody Map<String, String> request) {

    return experimentService.createExperiment(
            projectId,
            request.get("name"),
            request.get("description"),
            idempotencyKey
    );
}

    @GetMapping
    public List<Experiment> getExperiments(
            @PathVariable Long projectId) {

        return experimentService.getExperiments(projectId);
    }

    @GetMapping("/{experimentId}")
    public Experiment getExperiment(
            @PathVariable Long projectId,
            @PathVariable Long experimentId) {

        return experimentService.getExperiment(
                projectId,
                experimentId
        );
    }

    @DeleteMapping("/{experimentId}")
    @ResponseStatus(HttpStatus.NO_CONTENT)
    public void deleteExperiment(
            @PathVariable Long projectId,
            @PathVariable Long experimentId) {

        experimentService.getExperiment(projectId, experimentId);

        experimentService.deleteExperiment(experimentId);
    }

    @PutMapping("/{experimentId}/approval")
    public Experiment updateApproval(
            @PathVariable Long projectId,
            @PathVariable Long experimentId,
            @RequestBody Map<String, String> request) {

        return experimentService.updateApproval(
                projectId,
                experimentId,
                request.get("decision"),
                request.get("comment")
        );
    }

    @GetMapping("/{experimentId}/export")
    public ResponseEntity<String> exportApprovedExperiment(
            @PathVariable Long projectId,
            @PathVariable Long experimentId) {

        Experiment experiment = experimentService.getApprovedExperiment(
                projectId,
                experimentId
        );

        return experimentService.exportApprovedExperiment(experiment);
    }

    @PostMapping("/{experimentId}/reset")
    @ResponseStatus(HttpStatus.OK)
    public Map<String, String> resetExperiment(
            @PathVariable Long projectId,
            @PathVariable Long experimentId) {

        experimentService.resetExperiment(projectId, experimentId);

        return Map.of(
                "status", "RESET",
                "message", "Experiment reset successfully."
        );
    }

    @GetMapping("/{experimentId}/history")
    public List<ExperimentEventResponse> getExperimentHistory(
            @PathVariable Long projectId,
            @PathVariable Long experimentId) {

        experimentService.getExperiment(projectId, experimentId);

        return experimentEventService
                .getExperimentHistory(experimentId)
                .stream()
                .map(ExperimentEventResponse::from)
                .toList();
    }
}
