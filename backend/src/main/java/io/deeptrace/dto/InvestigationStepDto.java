package io.deeptrace.dto;

public record InvestigationStepDto(
        String incidentId,
        String stepType,
        String content,
        String toolName,
        String toolInputJson,
        String toolOutputJson,
        long timestampEpochMs
) {}
