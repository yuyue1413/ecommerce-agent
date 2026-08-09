package com.qranger.ecommerceagent.feature.account

import com.qranger.ecommerceagent.domain.model.UserPreference

data class AccountUiState(
    val isLoggedIn: Boolean = false,
    val account: String = "",
    val nickname: String? = null,
    val isProfileSaving: Boolean = false,
    val profileMessage: String? = null,
    val preferences: List<UserPreference> = emptyList(),
    val isPreferenceLoading: Boolean = false,
    val preferenceMessage: String? = null,
)
