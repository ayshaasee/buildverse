
package com.buildverse.backend.service;

import java.util.List;

import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;

import com.buildverse.backend.entity.Experiment;
import com.buildverse.backend.entity.ExperimentEvent;
import com.buildverse.backend.repository.ExperimentEventRepository;

@Service
public class ExperimentEventService {

    private final ExperimentEventRepository eventRepository;

    public ExperimentEventService(
            ExperimentEventRepository eventRepository) {
        this.eventRepository = eventRepository;
    }

    @Transactional
    public void recordEvent(
            Experiment experiment,
            String eventType,
            String description,
            String details) {

        ExperimentEvent event = new ExperimentEvent();

        event.setExperiment(experiment);
        event.setEventType(eventType);
        event.setDescription(description);
        event.setDetails(details);

        eventRepository.save(event);
    }

    @Transactional(readOnly = true)
    public List<ExperimentEvent> getExperimentHistory(
            Long experimentId) {

        return eventRepository
                .findByExperimentIdOrderByCreatedAtDesc(experimentId);
    }
}
