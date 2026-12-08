package com.buildverse.backend.controller;

import java.net.http.HttpClient;
import java.util.Map;

import org.springframework.http.MediaType;
import org.springframework.http.client.JdkClientHttpRequestFactory;
import org.springframework.web.bind.annotation.CrossOrigin;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.PathVariable;
import org.springframework.web.bind.annotation.PostMapping;
import org.springframework.web.bind.annotation.RequestBody;
import org.springframework.web.bind.annotation.RequestMapping;
import org.springframework.web.bind.annotation.RestController;
import org.springframework.web.client.RestClient;


@RestController
@RequestMapping("/api/ai")
@CrossOrigin(origins = "http://localhost:5173")
public class AiServiceController {

    private final RestClient restClient;
    

    public AiServiceController(RestClient.Builder builder) {
        HttpClient httpClient = HttpClient.newBuilder()
                .version(HttpClient.Version.HTTP_1_1)
                .build();

        this.restClient = builder
                .baseUrl("http://localhost:8000")
                .requestFactory(new JdkClientHttpRequestFactory(httpClient))
                .build();
    }

    @GetMapping("/health")
    public Map<String, Object> checkAiService() {
        return restClient.get()
                .uri("/health")
                .retrieve()
                .body(Map.class);
    }

    @GetMapping("/repositories/{repoName}/summary")
    public Map<String, Object> getRepositorySummary(
            @PathVariable String repoName) {

        return restClient.get()
                .uri("/repositories/{repo_name}/summary", repoName)
                .retrieve()
                .body(Map.class);
    }

    @PostMapping("/repositories/{repoName}/plan")
    public Map<String, Object> generateChangePlan(
            @PathVariable String repoName,
            @RequestBody Map<String, Object> request) {

        System.out.println("SPRING RECEIVED: " + request);

        Map<String, String> payload = Map.of(
                "feature_request",
                request.get("feature_request").toString()
        );

        System.out.println("FORWARDING TO FASTAPI: " + payload);

        return restClient.post()
                .uri("/repositories/{repo_name}/plan", repoName)
                .contentType(MediaType.APPLICATION_JSON)
                .body(payload)
                .retrieve()
                .body(Map.class);
    }
    @PostMapping("/repositories/{repoName}/patches")
    public Map<String, Object> generateCodePatches(
            @PathVariable String repoName,
            @RequestBody Map<String, Object> request) {

        Map<String, String> payload = Map.of(
                "feature_request",
                request.get("feature_request").toString()
        );

        return restClient.post()
                .uri("/repositories/{repo_name}/patches", repoName)
                .contentType(MediaType.APPLICATION_JSON)
                .body(payload)
                .retrieve()
                .body(Map.class);
    }
}
