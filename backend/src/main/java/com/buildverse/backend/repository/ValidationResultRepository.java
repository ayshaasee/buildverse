
package com.buildverse.backend.repository;

import java.util.List;
import java.util.Optional;

import org.springframework.data.jpa.repository.JpaRepository;

import com.buildverse.backend.entity.ValidationResult;

public interface ValidationResultRepository
        extends JpaRepository<ValidationResult, Long> {

    List<ValidationResult> findByExperimentIdOrderByStartedAtDesc(
            Long experimentId
    );

    Optional<ValidationResult> findFirstByExperimentIdOrderByStartedAtDesc(
            Long experimentId
    );

    List<ValidationResult> findByExperimentProjectIdOrderByStartedAtDesc(
            Long projectId
    );
}
