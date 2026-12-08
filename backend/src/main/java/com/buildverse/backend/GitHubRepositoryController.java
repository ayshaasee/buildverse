
package com.buildverse.backend;

import com.fasterxml.jackson.annotation.JsonProperty;
import jakarta.validation.Valid;
import jakarta.validation.constraints.NotBlank;

import java.net.URI;

import org.springframework.http.HttpHeaders;
import org.springframework.http.HttpStatus;
import org.springframework.web.bind.annotation.*;
import org.springframework.web.client.RestClient;
import org.springframework.web.client.RestClientResponseException;
import org.springframework.web.server.ResponseStatusException;

@RestController
@RequestMapping("/api/repositories")
@CrossOrigin(origins = "http://localhost:5173")
public class GitHubRepositoryController {

    private final RestClient githubClient;

    public GitHubRepositoryController(RestClient.Builder builder) {
        this.githubClient = builder
                .baseUrl("https://api.github.com")
                .defaultHeader(
                        HttpHeaders.ACCEPT,
                        "application/vnd.github+json"
                )
                .defaultHeader(
                        "X-GitHub-Api-Version",
                        "2022-11-28"
                )
                .defaultHeader(
                        HttpHeaders.USER_AGENT,
                        "Buildverse"
                )
                .build();
    }

    @PostMapping("/preview")
    public RepositoryPreview previewRepository(
            @Valid @RequestBody RepositoryRequest request) {

        String[] repositoryDetails = parseGitHubUrl(request.url());

        String owner = repositoryDetails[0];
        String repo = repositoryDetails[1];

        try {
            GitHubApiResponse result = githubClient.get()
                    .uri("/repos/{owner}/{repo}", owner, repo)
                    .retrieve()
                    .body(GitHubApiResponse.class);

            if (result == null) {
                throw new ResponseStatusException(
                        HttpStatus.BAD_GATEWAY,
                        "GitHub returned an empty response"
                );
            }

            return new RepositoryPreview(
                    result.name(),
                    result.fullName(),
                    result.description(),
                    result.htmlUrl(),
                    result.language(),
                    result.defaultBranch(),
                    result.stars(),
                    result.forks(),
                    result.privateRepository()
            );

        } catch (RestClientResponseException exception) {
            throw new ResponseStatusException(
                    exception.getStatusCode(),
                    "GitHub could not retrieve this repository. " +
                    "Check the URL or try again later."
            );
        }
    }

    private String[] parseGitHubUrl(String rawUrl) {

        try {
            URI uri = URI.create(rawUrl.trim());

            if (!"https".equalsIgnoreCase(uri.getScheme())
                    || !"github.com".equalsIgnoreCase(uri.getHost())
                    || uri.getUserInfo() != null
                    || (uri.getPort() != -1 && uri.getPort() != 443)
                    || uri.getQuery() != null
                    || uri.getFragment() != null) {

                throw new IllegalArgumentException();
            }

            String path = uri.getPath();

            if (path == null) {
                throw new IllegalArgumentException();
            }

            String cleanedPath = path
                    .replaceAll("^/+|/+$", "");

            String[] parts = cleanedPath.split("/");

            if (parts.length != 2) {
                throw new IllegalArgumentException();
            }

            String owner = parts[0];
            String repo = parts[1].replaceFirst("\\.git$", "");

            if (!owner.matches("[A-Za-z0-9-]+")
                    || !repo.matches("[A-Za-z0-9._-]+")) {
                throw new IllegalArgumentException();
            }

            return new String[]{owner, repo};

        } catch (IllegalArgumentException exception) {
            throw new ResponseStatusException(
                    HttpStatus.BAD_REQUEST,
                    "Please enter a valid GitHub repository URL"
            );
        }
    }

    public record RepositoryRequest(
            @NotBlank String url
    ) {}

    public record GitHubApiResponse(
            String name,

            @JsonProperty("full_name")
            String fullName,

            String description,

            @JsonProperty("html_url")
            String htmlUrl,

            String language,

            @JsonProperty("default_branch")
            String defaultBranch,

            @JsonProperty("stargazers_count")
            int stars,

            @JsonProperty("forks_count")
            int forks,

            @JsonProperty("private")
            boolean privateRepository
    ) {}

    public record RepositoryPreview(
            String name,
            String fullName,
            String description,
            String htmlUrl,
            String language,
            String defaultBranch,
            int stars,
            int forks,
            boolean privateRepository
    ) {}
}
