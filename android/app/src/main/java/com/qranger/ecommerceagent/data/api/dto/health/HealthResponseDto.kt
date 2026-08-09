package com.qranger.ecommerceagent.data.api.dto.health

import kotlinx.serialization.Serializable

@Serializable
data class HealthResponseDto(
    val status: String,
    val service: String,
    val database: String? = null,
)
