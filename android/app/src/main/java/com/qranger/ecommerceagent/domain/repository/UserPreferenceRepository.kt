package com.qranger.ecommerceagent.domain.repository

import com.qranger.ecommerceagent.domain.model.UserPreference

interface UserPreferenceRepository {
    suspend fun listPreferences(): List<UserPreference>
    suspend fun deletePreference(key: String)
}

