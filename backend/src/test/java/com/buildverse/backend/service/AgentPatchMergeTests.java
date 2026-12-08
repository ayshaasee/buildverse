
package com.buildverse.backend.service;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertThrows;

import java.util.List;
import java.util.Map;
import java.util.Set;

import org.junit.jupiter.api.Test;

class AgentPatchMergeTests {

    private final AgentPatchMergeHelper helper =
            new AgentPatchMergeHelper();

    @Test
    void shouldAddNewAllowedDependencyFile() {

        Map<String, Object> originalPatch = Map.of(
                "changes", List.of(
                        Map.of(
                                "file", "PetTypeRepository.java",
                                "operation", "modify",
                                "original_content", "old repository",
                                "new_content", "updated repository"
                        )
                )
        );

        Map<String, Object> corrections = Map.of(
                "changes", List.of(
                        Map.of(
                                "file", "CacheConfiguration.java",
                                "operation", "modify",
                                "original_content", "old cache config",
                                "new_content", "updated cache config"
                        )
                )
        );

        Map<String, Object> result = helper.merge(
                originalPatch,
                corrections,
                Set.of("PetTypeRepository.java", "CacheConfiguration.java")
        );

        List<?> changes = (List<?>) result.get("changes");

        assertEquals(2, changes.size());
    }

    @Test
    void shouldUpdateExistingPatchFile() {

        Map<String, Object> originalPatch = Map.of(
                "changes", List.of(
                        Map.of(
                                "file", "PetTypeRepository.java",
                                "operation", "modify",
                                "original_content", "original",
                                "new_content", "first version"
                        )
                )
        );

        Map<String, Object> corrections = Map.of(
                "changes", List.of(
                        Map.of(
                                "file", "PetTypeRepository.java",
                                "new_content", "corrected version"
                        )
                )
        );

        Map<String, Object> result = helper.merge(
                originalPatch,
                corrections,
                Set.of("PetTypeRepository.java")
        );

        List<?> changes = (List<?>) result.get("changes");

        Map<?, ?> updatedFile = (Map<?, ?>) changes.get(0);

        assertEquals("corrected version",
                updatedFile.get("new_content"));

        assertEquals("original",
                updatedFile.get("original_content"));
    }

    @Test
    void shouldRejectUnauthorizedFile() {

        Map<String, Object> originalPatch = Map.of(
                "changes", List.of()
        );

        Map<String, Object> corrections = Map.of(
                "changes", List.of(
                        Map.of(
                                "file", "Unauthorized.java",
                                "operation", "modify",
                                "original_content", "old",
                                "new_content", "new"
                        )
                )
        );

        assertThrows(IllegalStateException.class, () ->
                helper.merge(
                        originalPatch,
                        corrections,
                        Set.of("Allowed.java")
                )
        );
    }
}
