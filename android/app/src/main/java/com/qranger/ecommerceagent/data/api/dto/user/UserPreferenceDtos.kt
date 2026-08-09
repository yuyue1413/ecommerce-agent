package com.qranger.ecommerceagent.data.api.dto.user

import kotlinx.serialization.SerialName
import kotlinx.serialization.Serializable
import kotlinx.serialization.json.JsonObject

@Serializable
data class UserPreferenceListResponseDto(
    val items: List<UserPreferenceDto> = emptyList(),
)

@Serializable
data class UserPreferenceDto(
    val key: String,
    val value: JsonObject = JsonObject(emptyMap()),
    val confidence: Double = 1.0,
    val source: String? = null,
    @SerialName("updated_at")
    val updatedAt: String? = null,
)

@Serializable
data class UserPreferenceUpsertRequestDto(
    val value: JsonObject = JsonObject(emptyMap()),
    val confidence: Double = 1.0,
    val source: String? = "user",
)

