
package com.buildverse.backend.repository;

import java.util.List;
import java.util.Optional;

import org.springframework.data.jpa.repository.JpaRepository;
import org.springframework.data.jpa.repository.Query;
import org.springframework.data.repository.query.Param;
import com.buildverse.backend.entity.AgentRun;
import org.springframework.data.jpa.repository.Modifying;
import org.springframework.transaction.annotation.Transactional;

public interface AgentRunRepository
        extends JpaRepository<AgentRun, Long> {

    List<AgentRun> findByProjectIdOrderByCreatedAtDesc(Long projectId);

    Optional<AgentRun> findByIdAndProjectId(
            Long id,
            Long projectId
    );
    @Query("""
    SELECT r
    FROM AgentRun r
    LEFT JOIN FETCH r.experiment
    JOIN FETCH r.project
    WHERE r.id = :runId
      AND r.project.id = :projectId
    """)
Optional<AgentRun> findByIdAndProjectIdWithDetails(
        @Param("runId") Long runId,
        @Param("projectId") Long projectId
);

@Modifying
@Transactional
@Query("""
    UPDATE AgentRun r
    SET r.status = 'AUTONOMOUS_RUNNING',
        r.retryCount = 0,
        r.errorMessage = null
    WHERE r.id = :runId
      AND r.project.id = :projectId
      AND r.status = 'PATCHES_READY'
    """)
int claimAutonomousValidation(
        @Param("runId") Long runId,
        @Param("projectId") Long projectId
);
}
