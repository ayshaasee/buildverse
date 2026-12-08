
package com.buildverse.backend.service;

import java.lang.reflect.Field;
import java.net.http.HttpResponse;
import java.util.List;
import java.util.Map;
import java.util.Optional;
import static org.mockito.Mockito.*;
import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertNotNull;
import static org.junit.jupiter.api.Assertions.assertNull;
import static org.junit.jupiter.api.Assertions.assertTrue;
import org.junit.jupiter.api.Test;
import static org.mockito.ArgumentMatchers.any;
import static org.mockito.ArgumentMatchers.anyString;
import static org.mockito.Mockito.doAnswer;
import static org.mockito.Mockito.mock;
import static org.mockito.Mockito.never;
import static org.mockito.Mockito.spy;
import static org.mockito.Mockito.times;
import static org.mockito.Mockito.verify;
import static org.mockito.Mockito.when;
import org.springframework.web.client.RestClient;

import com.buildverse.backend.entity.AgentPatch;
import com.buildverse.backend.entity.AgentRun;
import com.buildverse.backend.entity.AgentStep;
import com.buildverse.backend.entity.Experiment;
import com.buildverse.backend.entity.Project;
import com.buildverse.backend.repository.AgentPatchRepository;
import com.buildverse.backend.repository.AgentRunRepository;
import com.buildverse.backend.repository.AgentStepRepository;
import com.buildverse.backend.repository.ProjectRepository;

import tools.jackson.databind.ObjectMapper;

class AgentExecutionWorkflowTests {

    private HttpResponse<String> response(String body) {
        HttpResponse<String> response = mock(HttpResponse.class);
        when(response.statusCode()).thenReturn(200);
        when(response.body()).thenReturn(body);
        return response;
    }

    private void setId(Object entity, Long id) throws Exception {
        Field field = entity.getClass().getDeclaredField("id");
        field.setAccessible(true);
        field.set(entity, id);
    }

    @Test
    void shouldGenerateCorrectionsAndPassValidation() throws Exception {

        // 1. Create test entities.

        Project project = new Project();
        setId(project, 1L);
        project.setName("spring-petclinic");

        Experiment experiment = new Experiment();
        setId(experiment, 10L);
        experiment.setName("Performance experiment");
        experiment.setProject(project);

        AgentRun run = new AgentRun();
        setId(run, 20L);
        run.setTask("Improve pet type caching");
        run.setProject(project);
        run.setExperiment(experiment);
        run.setStatus("PATCHES_READY");

        AgentPatch patch = new AgentPatch();
        patch.setAgentRun(run);
        patch.setExperiment(experiment);
        patch.setStatus("GENERATED");

        String file = "src/main/java/org/springframework/samples/petclinic/owner/OwnerRepository.java";

        patch.setPatchJson("""
            {
              "changes": [
                {
                  "file": "%s",
                  "operation": "modify",
                  "summary": "Initial improvement",
                  "original_content": "old code",
                  "new_content": "initial code"
                }
              ]
            }
            """.formatted(file));

        // 2. Create the saved implementation plan.

        AgentStep planStep = new AgentStep();
        planStep.setStepType("PLAN_GENERATED");
        planStep.setOutput("""
            {
              "files_to_modify": [
                {
                  "file": "%s",
                  "verified_existing": true
                }
              ],
              "related_files_to_review": []
            }
            """.formatted(file));

        // 3. Mock repositories.

        AgentRunRepository runRepository =
                mock(AgentRunRepository.class);

        AgentStepRepository stepRepository =
                mock(AgentStepRepository.class);

        AgentPatchRepository patchRepository =
                mock(AgentPatchRepository.class);

        ProjectRepository projectRepository =
                mock(ProjectRepository.class);

        ExperimentService experimentService =
                mock(ExperimentService.class);

        when(runRepository.findByIdAndProjectId(20L, 1L))
                .thenReturn(Optional.of(run));

                when(runRepository.findByIdAndProjectIdWithDetails(20L, 1L))
        .thenReturn(Optional.of(run));

        when(patchRepository.findByIdAndAgentRunIdAndExperimentId(
                any(), any(), any()))
                .thenReturn(Optional.of(patch));

        when(projectRepository.findById(1L))
                .thenReturn(Optional.of(project));

        when(stepRepository.findByAgentRunIdOrderByStepNumberAsc(20L))
                .thenReturn(List.of(planStep));

        // 4. Create the service and spy on its HTTP method.

        AgentExecutionService service = spy(
                new AgentExecutionService(
                        runRepository,
                        stepRepository,
                        patchRepository,
                        projectRepository,
                        experimentService,
                        RestClient.builder(),
                        new ObjectMapper()
                )
        );

        // 5. Simulate the complete FastAPI response sequence.

        String failedValidation = """
            {
              "validation": {
                "status": "FAILED",
                "totalTests": 10,
                "failures": 1,
                "errors": 0,
                "skipped": 0
              }
            }
            """;

        String passedValidation = """
            {
              "validation": {
                "status": "PASSED",
                "totalTests": 10,
                "failures": 0,
                "errors": 0,
                "skipped": 0
              }
            }
            """;

        String diagnosis = """
            {
              "diagnosis": {
                "retry_recommended": true
              }
            }
            """;

        String corrections = """
            {
              "corrections": {
                "changes": [
                  {
                    "file": "%s",
                    "operation": "modify",
                    "summary": "Correct the implementation",
                    "original_content": "old code",
                    "new_content": "corrected code"
                  }
                ],
                "notes": ["Correction generated"]
              }
            }
            """.formatted(file);

            List<HttpResponse<String>> simulatedResponses = List.of(

                response("""
                    {"result":{"workspace_path":"test-workspace"}}
                    """),
            
                response("""
                    {"status":"success"}
                    """),
            
                response(failedValidation),
            
                response(diagnosis),
            
                response(corrections),
            
                response("""
                    {"status":"success"}
                    """),
            
                response(passedValidation)
            );
            
            java.util.Iterator<HttpResponse<String>> responseIterator =
                    simulatedResponses.iterator();
            
            doAnswer(invocation -> responseIterator.next())
                    .when(service)
                    .sendJsonRequest(anyString(), anyString());

        // 6. Execute the workflow.

        service.runAutonomousValidation(1L, 20L, 30L);

        // 7. Verify the final result.

        assertEquals("PATCHES_READY", run.getStatus());
        assertEquals(1, run.getRetryCount());
        assertNull(run.getErrorMessage());

        Map<?, ?> finalPatch =
                new ObjectMapper().readValue(
                        patch.getPatchJson(), Map.class);

        List<?> changes = (List<?>) finalPatch.get("changes");

        Map<?, ?> correctedChange = (Map<?, ?>) changes.get(0);

        assertEquals("corrected code",
                correctedChange.get("new_content"));

        assertEquals(1, changes.size());

        verify(patchRepository).saveAndFlush(patch);
        verify(service, times(7))
                .sendJsonRequest(anyString(), anyString());
    }

    
    @Test
    void shouldFailWhenAllCorrectionAttemptsAreExhausted() throws Exception {
    
        // Create test entities.
        Project project = new Project();
        setId(project, 1L);
        project.setName("spring-petclinic");
    
        Experiment experiment = new Experiment();
        setId(experiment, 10L);
        experiment.setName("Performance experiment");
        experiment.setProject(project);
    
        AgentRun run = new AgentRun();
        setId(run, 20L);
        run.setTask("Improve pet type caching");
        run.setProject(project);
        run.setExperiment(experiment);
        run.setStatus("PATCHES_READY");
    
        AgentPatch patch = new AgentPatch();
        patch.setAgentRun(run);
        patch.setExperiment(experiment);
        patch.setStatus("GENERATED");
    
        String file = "src/main/java/org/springframework/samples/petclinic/owner/OwnerRepository.java";
    
        String originalPatch = """
            {
              "changes": [
                {
                  "file": "%s",
                  "operation": "modify",
                  "summary": "Initial improvement",
                  "original_content": "old code",
                  "new_content": "initial code"
                }
              ]
            }
            """.formatted(file);
    
        patch.setPatchJson(originalPatch);
    
        AgentStep planStep = new AgentStep();
        planStep.setStepType("PLAN_GENERATED");
        planStep.setOutput("""
            {
              "files_to_modify": [
                {
                  "file": "%s",
                  "verified_existing": true
                }
              ],
              "related_files_to_review": []
            }
            """.formatted(file));
    
        // Mock repositories.
        AgentRunRepository runRepository = mock(AgentRunRepository.class);
        AgentStepRepository stepRepository = mock(AgentStepRepository.class);
        AgentPatchRepository patchRepository = mock(AgentPatchRepository.class);
        ProjectRepository projectRepository = mock(ProjectRepository.class);
        ExperimentService experimentService = mock(ExperimentService.class);
    
        when(runRepository.findByIdAndProjectId(20L, 1L))
                .thenReturn(Optional.of(run));

                when(runRepository.findByIdAndProjectIdWithDetails(20L, 1L))
                .thenReturn(Optional.of(run));      
    
        when(patchRepository.findByIdAndAgentRunIdAndExperimentId(
                any(), any(), any()))
                .thenReturn(Optional.of(patch));
    
        when(projectRepository.findById(1L))
                .thenReturn(Optional.of(project));
    
        when(stepRepository.findByAgentRunIdOrderByStepNumberAsc(20L))
                .thenReturn(List.of(planStep));
    
        AgentExecutionService service = spy(
                new AgentExecutionService(
                        runRepository,
                        stepRepository,
                        patchRepository,
                        projectRepository,
                        experimentService,
                        RestClient.builder(),
                        new ObjectMapper()
                )
        );
    
        String failedValidation = """
            {
              "validation": {
                "status": "FAILED",
                "totalTests": 10,
                "failures": 1,
                "errors": 0,
                "skipped": 0
              }
            }
            """;
    
        String diagnosis = """
            {
              "diagnosis": {
                "retry_recommended": true
              }
            }
            """;
    
        String corrections = """
            {
              "corrections": {
                "changes": [
                  {
                    "file": "%s",
                    "operation": "modify",
                    "summary": "Attempt correction",
                    "original_content": "old code",
                    "new_content": "corrected code"
                  }
                ],
                "notes": ["Correction generated"]
              }
            }
            """.formatted(file);
    
        // Prepare all simulated HTTP responses before Mockito stubbing.
        List<HttpResponse<String>> simulatedResponses =
                new java.util.ArrayList<>();
    
        simulatedResponses.add(response("""
            {"result":{"workspace_path":"test-workspace"}}
            """));
    
        simulatedResponses.add(response("""
            {"status":"success"}
            """));
    
        // Simulate three unsuccessful correction attempts.
        for (int i = 0; i < 3; i++) {
            simulatedResponses.add(response(failedValidation));
            simulatedResponses.add(response(diagnosis));
            simulatedResponses.add(response(corrections));
            simulatedResponses.add(response("""
                {"status":"success"}
                """));
        }
    
        // Fourth validation still fails after the correction limit.
        simulatedResponses.add(response(failedValidation));
    
        java.util.Iterator<HttpResponse<String>> responseIterator =
                simulatedResponses.iterator();
    
        doAnswer(invocation -> responseIterator.next())
                .when(service)
                .sendJsonRequest(anyString(), anyString());
    
        // Execute the workflow.
        service.runAutonomousValidation(1L, 20L, 30L);
    
        // Verify that the failed workflow is never marked ready.
        assertEquals("FAILED", run.getStatus());
        assertEquals(3, run.getRetryCount());
    
        assertNotNull(run.getErrorMessage());
        assertTrue(run.getErrorMessage().contains(
                "Autonomous validation did not pass"));
    
        // The final patch must not be saved as ready for approval.
        verify(patchRepository, never()).saveAndFlush(patch);
    
        // The original patch must remain unchanged in the database entity.
        assertEquals(originalPatch, patch.getPatchJson());
    
        verify(service, times(15))
                .sendJsonRequest(anyString(), anyString());
    }
    
}
