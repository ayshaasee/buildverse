
package com.buildverse.backend.service;

import java.util.List;

import org.springframework.stereotype.Service;

import com.buildverse.backend.entity.Project;
import com.buildverse.backend.repository.ProjectRepository;

@Service
public class ProjectService {

    private final ProjectRepository projectRepository;

    public ProjectService(ProjectRepository projectRepository) {
        this.projectRepository = projectRepository;
    }

    public Project saveProject(Project project) {

        if (projectRepository.findByFullName(project.getFullName()).isPresent()) {
            throw new IllegalArgumentException(
                "This repository is already connected."
            );
        }

        return projectRepository.save(project);
    }

    public List<Project> getAllProjects() {
        return projectRepository.findAll();
    }

    public void deleteProject(Long id) {
        if (!projectRepository.existsById(id)) {
            throw new IllegalArgumentException("Project not found.");
        }

        projectRepository.deleteById(id);
    }
}
