package com.buildverse.backend.service;

import java.util.List;
import java.util.Map;
import java.util.Set;

class AgentPatchMergeHelper {
    Map<String, Object> merge(
        Map<String, Object> originalPatch,
        Map<?, ?> corrections,
        Set<String> allowedFiles) {

    try {
        Object originalChangesObject = originalPatch.get("changes");
        Object correctionChangesObject = corrections.get("changes");

        if (!(originalChangesObject instanceof List<?> originalChanges)
                || !(correctionChangesObject instanceof List<?> correctionChanges)) {
            throw new IllegalStateException(
                    "Invalid patch changes structure.");
        }

        if (allowedFiles == null || allowedFiles.isEmpty()) {
            throw new IllegalStateException(
                    "Verified correction allowlist is empty.");
        }

        List<Map<String, Object>> mergedChanges = new java.util.ArrayList<>();

        Map<String, Map<String, Object>> changesByFile =
                new java.util.LinkedHashMap<>();

        // Preserve all original patch entries.
        for (Object item : originalChanges) {
            if (!(item instanceof Map<?, ?> itemMap)) {
                throw new IllegalStateException(
                        "Invalid original patch entry.");
            }

            Map<String, Object> change = new java.util.LinkedHashMap<>();

            itemMap.forEach((key, value) ->
                    change.put(String.valueOf(key), value));

            Object fileObject = change.get("file");

            if (!(fileObject instanceof String file)
                    || file.isBlank()
                    || !allowedFiles.contains(file)
                    || changesByFile.containsKey(file)) {
                throw new IllegalStateException(
                        "Invalid, unauthorized, or duplicate original patch file.");
            }

            changesByFile.put(file, change);
            mergedChanges.add(change);
        }

        java.util.Set<String> processedFiles = new java.util.HashSet<>();

        // Merge corrections into existing files or add verified related files.
        for (Object item : correctionChanges) {
            if (!(item instanceof Map<?, ?> correction)) {
                throw new IllegalStateException(
                        "Invalid correction entry.");
            }

            Object fileObject = correction.get("file");
            Object newContent = correction.get("new_content");

            if (!(fileObject instanceof String file)
                    || file.isBlank()
                    || !(newContent instanceof String content)
                    || content.isBlank()) {
                throw new IllegalStateException(
                        "Correction is missing a valid file or new_content.");
            }

            // Reject files outside the verified dependency allowlist.
            if (!allowedFiles.contains(file)) {
                throw new IllegalStateException(
                        "Correction targets a file outside the verified allowlist: "
                                + file);
            }

            if (!processedFiles.add(file)) {
                throw new IllegalStateException(
                        "Duplicate correction for file: " + file);
            }

            Map<String, Object> existingChange = changesByFile.get(file);

            if (existingChange != null) {
                // Preserve the original baseline and operation.
                existingChange.put("new_content", content);
            } else {
                // Additional verified dependency file.
                Object originalContent = correction.get("original_content");
                Object operation = correction.get("operation");

                if (!(originalContent instanceof String)
                        || !"modify".equals(operation)) {
                    throw new IllegalStateException(
                            "Additional file correction must include original_content "
                                    + "and operation=modify: " + file);
                }

                Map<String, Object> newChange =
                        new java.util.LinkedHashMap<>();

                newChange.put("file", file);
                newChange.put("operation", "modify");
                newChange.put("summary", correction.get("summary"));
                newChange.put("original_content", originalContent);
                newChange.put("new_content", content);

                changesByFile.put(file, newChange);
                mergedChanges.add(newChange);
            }
        }

        Map<String, Object> mergedPatch =
                new java.util.LinkedHashMap<>(originalPatch);

        mergedPatch.put("changes", mergedChanges);

        return mergedPatch;

    } catch (Exception error) {
        throw new IllegalStateException(
                "Unable to merge autonomous corrections into original patch.",
                error);
    }
    }
}