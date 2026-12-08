package com.buildverse.backend.repository;

import java.util.List;
import java.util.Optional;

import org.springframework.data.jpa.repository.JpaRepository;
import org.springframework.stereotype.Repository;

import com.buildverse.backend.entity.AgentPatch;

@Repository
public interface AgentPatchRepository
        extends JpaRepository<AgentPatch, Long> {

    List<AgentPatch> findByAgentRunIdOrderByCreatedAtDesc(
            Long agentRunId
    );

    Optional<AgentPatch> findTopByAgentRunIdOrderByCreatedAtDesc(
            Long agentRunId
    );
    Optional<AgentPatch> findByIdAndAgentRunIdAndExperimentId(
        Long patchId,
        Long agentRunId,
        Long experimentId
);
void deleteByAgentRunId(Long agentRunId);
}