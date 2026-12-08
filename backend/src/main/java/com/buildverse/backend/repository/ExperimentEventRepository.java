
package com.buildverse.backend.repository;

import java.util.List;

import org.springframework.data.jpa.repository.JpaRepository;

import com.buildverse.backend.entity.ExperimentEvent;

public interface ExperimentEventRepository
        extends JpaRepository<ExperimentEvent, Long> {

    List<ExperimentEvent> findByExperimentIdOrderByCreatedAtDesc(
            Long experimentId
    );
}
