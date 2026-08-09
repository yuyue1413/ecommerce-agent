package com.qranger.ecommerceagent.data.api.dto.debug

import kotlinx.serialization.SerialName
import kotlinx.serialization.Serializable

@Serializable
data class TraceTimelineResponseDto(
    @SerialName("trace_id")
    val traceId: String = "",
    val status: String = "unknown",
    val intent: String? = null,
    val summary: String = "",
    @SerialName("total_latency_ms")
    val totalLatencyMs: Int? = null,
    val steps: List<TraceTimelineStepDto> = emptyList(),
)

@Serializable
data class TraceTimelineStepDto(
    @SerialName("step_name")
    val stepName: String = "",
    val title: String = "",
    val description: String = "",
    val intent: String? = null,
    val status: String = "unknown",
    @SerialName("tool_name")
    val toolName: String? = null,
    @SerialName("observation_summary")
    val observationSummary: String? = null,
    @SerialName("latency_ms")
    val latencyMs: Int? = null,
    val error: TraceTimelineErrorDto? = null,
    @SerialName("created_at")
    val createdAt: String? = null,
)

@Serializable
data class TraceTimelineErrorDto(
    val code: String? = null,
    val message: String? = null,
)
