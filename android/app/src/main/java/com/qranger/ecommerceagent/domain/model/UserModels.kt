package com.qranger.ecommerceagent.domain.model

data class UserProfile(
    val id: String,
    val account: String,
    val nickname: String?,
)

data class UserPreference(
    val key: String,
    val label: String,
    val confidence: Double,
    val source: String?,
    val updatedAt: String?,
)
