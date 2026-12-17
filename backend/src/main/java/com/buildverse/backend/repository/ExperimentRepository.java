package com.buildverse.backend.repository;

import java.util.List;
import java.util.Optional;

import org.springframework.data.jpa.repository.JpaRepository;

import com.buildverse.backend.entity.Experiment;

public interface ExperimentRepository extends JpaRepository<Experiment, Long> {

    List<Experiment> findByProjectIdOrderByCreatedAtDesc(Long projectId);

    Optional<Experiment> findByIdAndProjectId(Long id, Long projectId);

    Optional<Experiment> findByProjectIdAndIdempotencyKey(
        Long projectId,
        String idempotencyKey
);
}