
package com.buildverse.backend.service;

import static org.junit.jupiter.api.Assertions.assertEquals;
import org.junit.jupiter.api.Test;
import static org.mockito.Mockito.mock;
import org.springframework.web.client.RestClient;

import com.buildverse.backend.repository.AgentPatchRepository;
import com.buildverse.backend.repository.AgentRunRepository;
import com.buildverse.backend.repository.AgentStepRepository;
import com.buildverse.backend.repository.ProjectRepository;

import tools.jackson.databind.ObjectMapper;

class AgentExecutionServiceTests {

    @Test
    void shouldCreateAgentExecutionService() {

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

        RestClient.Builder builder =
                RestClient.builder();

        ObjectMapper objectMapper =
                new ObjectMapper();

        AgentExecutionService service =
                new AgentExecutionService(
                        runRepository,
                        stepRepository,
                        patchRepository,
                        projectRepository,
                        experimentService,
                        builder,
                        objectMapper
                );

        assertEquals(
                AgentExecutionService.class,
                service.getClass()
        );
    }
}
