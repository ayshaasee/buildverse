package com.buildverse.backend.service;

import java.net.http.HttpClient;
import java.time.LocalDateTime;
import java.util.List;
import java.util.Map;
import java.util.UUID;

import org.springframework.dao.DataIntegrityViolationException;
import org.springframework.http.ResponseEntity;
import org.springframework.http.client.JdkClientHttpRequestFactory;
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;
import org.springframework.web.client.RestClient;

import com.buildverse.backend.entity.Experiment;
import com.buildverse.backend.entity.Project;
import com.buildverse.backend.repository.ExperimentRepository;
import com.buildverse.backend.repository.ProjectRepository;

@Service
public class ExperimentService {

    private final ExperimentRepository experimentRepository;
    private final ProjectRepository projectRepository;
    private final ExperimentEventService experimentEventService;
    private final RestClient restClient;

   public ExperimentService(
        ExperimentRepository experimentRepository,
        ProjectRepository projectRepository,
        ExperimentEventService experimentEventService,
        RestClient.Builder builder) {

    this.experimentRepository = experimentRepository;
    this.projectRepository = projectRepository;
    this.experimentEventService = experimentEventService;

    HttpClient httpClient = HttpClient.newBuilder()
            .version(HttpClient.Version.HTTP_1_1)
            .build();

    this.restClient = builder
            .baseUrl("http://localhost:8000")
            .requestFactory(new JdkClientHttpRequestFactory(httpClient))
            .build();
}

    
public Experiment createExperiment(
    Long projectId,
    String name,
    String description,
    String idempotencyKey) {

if (name == null || name.isBlank()) {
    throw new IllegalArgumentException("Experiment name is required.");
}

if (idempotencyKey == null || idempotencyKey.isBlank()) {
    throw new IllegalArgumentException("Idempotency key is required.");
}

try {
    UUID.fromString(idempotencyKey);
} catch (IllegalArgumentException error) {
    throw new IllegalArgumentException("Invalid idempotency key.");
}

Project project = projectRepository.findById(projectId)
        .orElseThrow(() ->
                new IllegalArgumentException("Project not found."));

// Return the existing experiment for a repeated request.
var existing = experimentRepository
        .findByProjectIdAndIdempotencyKey(projectId, idempotencyKey);

if (existing.isPresent()) {
    return existing.get();
}

Experiment experiment = new Experiment();
experiment.setName(name.trim());
experiment.setDescription(description);
experiment.setProject(project);
experiment.setStatus("CREATED");
experiment.setIdempotencyKey(idempotencyKey);
experiment.setWorkspacePath(
        "pending/" + projectId + "/" + UUID.randomUUID()
);

// Reserve the request key in the database before calling FastAPI.
try {
    experiment = experimentRepository.saveAndFlush(experiment);
} catch (DataIntegrityViolationException error) {
    // Another concurrent request may have reserved this key first.
    return experimentRepository
            .findByProjectIdAndIdempotencyKey(projectId, idempotencyKey)
            .orElseThrow(() -> error);
}

try {
    Map<String, Object> workspace = restClient.post()
            .uri(
                    "/repositories/{repoName}/experiments/{experimentId}/workspace",
                    project.getName(),
                    experiment.getId()
            )
            .retrieve()
            .body(Map.class);

    if (workspace == null || workspace.get("workspace_path") == null) {
        throw new IllegalStateException(
                "FastAPI did not return a workspace path."
        );
    }

    experiment.setWorkspacePath(
            workspace.get("workspace_path").toString()
    );

    experiment.setStatus("READY");

    experiment = experimentRepository.save(experiment);

    experimentEventService.recordEvent(
            experiment,
            "CREATED",
            "Experiment created successfully",
            "Experiment workspace initialized successfully."
    );

    return experiment;

} catch (Exception error) {

    experiment.setStatus("FAILED");
    experimentRepository.saveAndFlush(experiment);

    throw new IllegalStateException(
            "Experiment was created, but workspace creation failed: "
                    + error.getMessage(),
            error
    );
}
}
    
    @Transactional(readOnly = true)
    public List<Experiment> getExperiments(Long projectId) {
        return experimentRepository
                .findByProjectIdOrderByCreatedAtDesc(projectId);
    }

    @Transactional(readOnly = true)
    public Experiment getExperiment(Long experimentId) {
        return experimentRepository.findById(experimentId)
                .orElseThrow(()
                        -> new IllegalArgumentException("Experiment not found."));
    }
    @Transactional(readOnly = true)
public Experiment getExperiment(Long projectId, Long experimentId) {

    Experiment experiment = getExperiment(experimentId);

    if (!experiment.getProject().getId().equals(projectId)) {
        throw new IllegalArgumentException(
                "Experiment does not belong to this project."
        );
    }

    return experiment;
}

    
    @Transactional(readOnly = true)
    public Experiment getApprovedExperiment(
            Long projectId,
            Long experimentId) {
    
        Experiment experiment = getExperiment(experimentId);
    
        if (!experiment.getProject().getId().equals(projectId)) {
            throw new IllegalArgumentException(
                    "Experiment does not belong to this project."
            );
        }
    
        if (!"APPROVED".equals(experiment.getApprovalStatus())) {
            throw new IllegalArgumentException(
                    "Only approved experiments can be exported."
            );
        }
    
        return experiment;
    }
    

    @Transactional
    public void deleteExperiment(Long experimentId) {
        Experiment experiment = getExperiment(experimentId);

        String repoName = experiment.getProject().getName();

        // Remove the Git worktree and branch through FastAPI first.
        restClient.delete()
                .uri(
                        "/repositories/{repoName}/experiments/{experimentId}/workspace",
                        repoName,
                        experimentId
                )
                .retrieve()
                .toBodilessEntity();

        // Delete the database record only after workspace cleanup succeeds.
        experimentRepository.delete(experiment);
    }
    
    @Transactional
    public Experiment updateApproval(
            Long projectId,
            Long experimentId,
            String decision,
            String comment) {

        Experiment experiment = getExperiment(experimentId);

        if (!experiment.getProject().getId().equals(projectId)) {
            throw new IllegalArgumentException(
                    "Experiment does not belong to this project."
            );
        }

        String normalizedDecision = decision.toUpperCase().trim();

        if (!normalizedDecision.equals("APPROVED")
                && !normalizedDecision.equals("REJECTED")) {
            throw new IllegalArgumentException(
                    "Decision must be APPROVED or REJECTED."
            );
        }

        if (comment == null || comment.isBlank()) {
            throw new IllegalArgumentException(
                    "An approval or rejection comment is required."
            );
        }

        if (normalizedDecision.equals("APPROVED")
                && !experiment.getStatus().equals("VALIDATED")) {
            throw new IllegalArgumentException(
                    "Only successfully validated experiments can be approved."
            );
        }

        LocalDateTime now = LocalDateTime.now();

        experiment.setApprovalStatus(normalizedDecision);
        experiment.setApprovalComment(comment.trim());
        experiment.setApprovalUpdatedAt(now);

        if (normalizedDecision.equals("APPROVED")) {
            experiment.setApprovedAt(now);
        } else {
            experiment.setApprovedAt(null);
        }

        experiment = experimentRepository.save(experiment);

String eventType = normalizedDecision.equals("APPROVED")
        ? "APPROVED"
        : "REJECTED";

String description = normalizedDecision.equals("APPROVED")
        ? "Experiment approved"
        : "Experiment rejected";

experimentEventService.recordEvent(
        experiment,
        eventType,
        description,
        "Review comment: " + comment.trim()
);

return experiment;
    }
    
@Transactional
public ResponseEntity<String> exportApprovedExperiment(
        Experiment experiment) {

    String repoName = experiment.getProject().getName();

    String patch = restClient.get()
            .uri(
                    "/repositories/{repoName}/experiments/{experimentId}/export",
                    repoName,
                    experiment.getId()
            )
            .retrieve()
            .body(String.class);

            experimentEventService.recordEvent(
                experiment,
                "PATCH_EXPORTED",
                "Git patch exported",
                "Experiment patch was generated successfully."
        );

    return ResponseEntity.ok()
            .header(
                    org.springframework.http.HttpHeaders.CONTENT_DISPOSITION,
                    "attachment; filename=\"experiment-" + experiment.getId() + ".patch\""
            )
            .contentType(org.springframework.http.MediaType.parseMediaType(
                    "text/x-patch"
            ))
            .body(patch);
}
@Transactional
public void resetExperiment(Long projectId, Long experimentId) {

    Experiment experiment = getExperiment(experimentId);

    if (!experiment.getProject().getId().equals(projectId)) {
        throw new IllegalArgumentException(
                "Experiment does not belong to this project."
        );
    }

    String repoName = experiment.getProject().getName();

    restClient.post()
            .uri(
                "/repositories/{repoName}/experiments/{experimentId}/reset",
                repoName,
                experimentId
            )
            .retrieve()
            .body(String.class);

    experiment.setStatus("READY");
    experiment.setApprovalStatus("PENDING");
    experiment.setApprovalComment(null);
    experiment.setApprovedAt(null);
    experiment.setApprovalUpdatedAt(null);
    experimentEventService.recordEvent(
        experiment,
        "RESET",
        "Experiment reset successfully",
        "Uncommitted changes were discarded and approval status was reset."
);
}
@Transactional(readOnly = true)
public Experiment getExperimentForProject(
    Long experimentId,
    Long projectId) {

return experimentRepository
        .findByIdAndProjectId(experimentId, projectId)
        .orElseThrow(() ->
                new IllegalArgumentException(
                        "Experiment not found for this project."));
}
}
