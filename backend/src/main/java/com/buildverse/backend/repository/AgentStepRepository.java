package com.buildverse.backend.repository;

import java.util.List;

import org.springframework.data.jpa.repository.JpaRepository;
import org.springframework.stereotype.Repository;

import com.buildverse.backend.entity.AgentStep;

@Repository
public interface AgentStepRepository extends JpaRepository<AgentStep, Long> {

    List<AgentStep> findByAgentRunIdOrderByStepNumberAsc(Long agentRunId);
    void deleteByAgentRunId(Long agentRunId);
}