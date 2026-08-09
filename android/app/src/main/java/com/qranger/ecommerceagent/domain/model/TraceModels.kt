package com.qranger.ecommerceagent.domain.model

data class TraceTimeline(
    val traceId: String,
    val status: String,
    val intent: String?,
    val summary: String,
    val totalLatencyMs: Int?,
    val steps: List<TraceTimelineStep>,
)

data class TraceTimelineStep(
    val stepName: String,
    val title: String,
    val description: String,
    val intent: String?,
    val status: String,
    val toolName: String?,
    val observationSummary: String?,
    val latencyMs: Int?,
    val errorCode: String?,
    val errorMessage: String?,
)
