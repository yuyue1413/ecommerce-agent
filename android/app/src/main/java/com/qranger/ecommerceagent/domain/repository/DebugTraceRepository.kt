package com.qranger.ecommerceagent.domain.repository

import com.qranger.ecommerceagent.domain.model.TraceTimeline

interface DebugTraceRepository {
    val isEnabled: Boolean

    suspend fun getTraceTimeline(traceId: String): TraceTimeline
}
