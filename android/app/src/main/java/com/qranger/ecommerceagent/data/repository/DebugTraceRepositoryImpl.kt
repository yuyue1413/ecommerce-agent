package com.qranger.ecommerceagent.data.repository

import com.qranger.ecommerceagent.data.api.EcommerceApi
import com.qranger.ecommerceagent.data.api.dto.debug.TraceTimelineResponseDto
import com.qranger.ecommerceagent.data.api.dto.debug.TraceTimelineStepDto
import com.qranger.ecommerceagent.domain.model.TraceTimeline
import com.qranger.ecommerceagent.domain.model.TraceTimelineStep
import com.qranger.ecommerceagent.domain.repository.DebugTraceRepository

class DebugTraceRepositoryImpl(
    private val api: EcommerceApi,
) : DebugTraceRepository {
    override val isEnabled: Boolean
        get() = true

    override suspend fun getTraceTimeline(traceId: String): TraceTimeline {
        return api.traceTimeline(traceId = traceId).toDomain()
    }
}

private fun TraceTimelineResponseDto.toDomain(): TraceTimeline =
    TraceTimeline(
        traceId = traceId,
        status = status.ifBlank { "unknown" },
        intent = intent,
        summary = summary.ifBlank { "No trace summary available." },
        totalLatencyMs = totalLatencyMs,
        steps = steps.map { it.toDomain() },
    )

private fun TraceTimelineStepDto.toDomain(): TraceTimelineStep =
    TraceTimelineStep(
        stepName = stepName.ifBlank { "step" },
        title = title.ifBlank { stepName.ifBlank { "Agent step" } },
        description = description.ifBlank { observationSummary ?: "No description." },
        intent = intent,
        status = status.ifBlank { "unknown" },
        toolName = toolName,
        observationSummary = observationSummary,
        latencyMs = latencyMs,
        errorCode = error?.code,
        errorMessage = error?.message,
    )
