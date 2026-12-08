
package com.buildverse.backend.controller;

import java.util.List;

import org.springframework.web.bind.annotation.CrossOrigin;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.PathVariable;
import org.springframework.web.bind.annotation.RequestMapping;
import org.springframework.web.bind.annotation.RestController;

import com.buildverse.backend.dto.ExperimentAnalyticsResponse;
import com.buildverse.backend.dto.ExperimentValidationTrendResponse;
import com.buildverse.backend.service.ExperimentAnalyticsService;

@RestController
@RequestMapping("/api/projects/{projectId}")
@CrossOrigin(origins = "http://localhost:5173")
public class ExperimentAnalyticsController {

    private final ExperimentAnalyticsService analyticsService;

    public ExperimentAnalyticsController(
            ExperimentAnalyticsService analyticsService) {
        this.analyticsService = analyticsService;
    }

    @GetMapping("/analytics")
    public ExperimentAnalyticsResponse getAnalytics(
            @PathVariable Long projectId) {

        return analyticsService.getProjectAnalytics(projectId);
    }

    @GetMapping("/validation-trend")
    public List<ExperimentValidationTrendResponse> getProjectValidationTrend(
            @PathVariable Long projectId) {

        return analyticsService.getProjectValidationTrend(projectId);
    }
}
