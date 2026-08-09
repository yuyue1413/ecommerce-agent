package com.qranger.ecommerceagent.data.repository

import com.qranger.ecommerceagent.data.api.EcommerceApi
import com.qranger.ecommerceagent.data.api.dto.user.UserPreferenceDto
import com.qranger.ecommerceagent.domain.model.UserPreference
import com.qranger.ecommerceagent.domain.repository.UserPreferenceRepository
import kotlinx.serialization.json.JsonPrimitive
import kotlinx.serialization.json.contentOrNull

class UserPreferenceRepositoryImpl(
    private val api: EcommerceApi,
) : UserPreferenceRepository {
    override suspend fun listPreferences(): List<UserPreference> =
        api.userPreferences().items.map { it.toDomain() }

    override suspend fun deletePreference(key: String) {
        api.deleteUserPreference(key)
    }
}

private fun UserPreferenceDto.toDomain(): UserPreference {
    val type = (value["type"] as? JsonPrimitive)?.contentOrNull
    val label = when (type) {
        "exclude_term" -> "排除 ${(value["term"] as? JsonPrimitive)?.contentOrNull.orEmpty()}"
        "skin_type" -> "肤质 ${(value["value"] as? JsonPrimitive)?.contentOrNull.orEmpty()}"
        "budget_range" -> "预算偏好"
        else -> key
    }
    return UserPreference(
        key = key,
        label = label.ifBlank { key },
        confidence = confidence,
        source = source,
        updatedAt = updatedAt,
    )
}

