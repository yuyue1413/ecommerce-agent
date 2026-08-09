package com.qranger.ecommerceagent.feature.account

import androidx.lifecycle.ViewModel
import androidx.lifecycle.viewModelScope
import com.qranger.ecommerceagent.core.di.AppContainer
import com.qranger.ecommerceagent.domain.repository.AuthRepository
import com.qranger.ecommerceagent.domain.repository.SessionRepository
import com.qranger.ecommerceagent.domain.repository.UserRepository
import com.qranger.ecommerceagent.domain.repository.UserPreferenceRepository
import kotlinx.coroutines.CoroutineDispatcher
import kotlinx.coroutines.Dispatchers
import kotlinx.coroutines.flow.MutableStateFlow
import kotlinx.coroutines.flow.StateFlow
import kotlinx.coroutines.flow.update
import kotlinx.coroutines.launch

class AccountViewModel(
    private val sessionRepository: SessionRepository = AppContainer.sessionRepository,
    private val authRepository: AuthRepository = AppContainer.authRepository,
    private val userRepository: UserRepository = AppContainer.userRepository,
    private val userPreferenceRepository: UserPreferenceRepository = AppContainer.userPreferenceRepository,
    private val dispatcher: CoroutineDispatcher = Dispatchers.Main.immediate,
) : ViewModel() {
    private val _uiState = MutableStateFlow(readSession())
    val uiState: StateFlow<AccountUiState> = _uiState

    fun refresh() {
        _uiState.value = readSession()
        refreshPreferences()
    }

    fun logout() {
        authRepository.logout()
        refresh()
    }

    fun updateNickname(nickname: String) {
        if (!sessionRepository.isLoggedIn) return
        _uiState.update { it.copy(isProfileSaving = true, profileMessage = null) }
        viewModelScope.launch(dispatcher) {
            runCatching { userRepository.updateNickname(nickname.trim().takeIf { it.isNotBlank() }) }
                .onSuccess { user ->
                    _uiState.update {
                        it.copy(
                            account = user.account,
                            nickname = user.nickname,
                            isProfileSaving = false,
                            profileMessage = "资料已保存",
                        )
                    }
                }
                .onFailure { error ->
                    _uiState.update {
                        it.copy(
                            isProfileSaving = false,
                            profileMessage = error.message ?: "资料保存失败",
                        )
                    }
                }
        }
    }

    fun deletePreference(key: String) {
        if (!sessionRepository.isLoggedIn || key.isBlank()) return
        viewModelScope.launch(dispatcher) {
            runCatching { userPreferenceRepository.deletePreference(key) }
                .onSuccess { refreshPreferences() }
                .onFailure { error ->
                    _uiState.update { it.copy(preferenceMessage = error.message ?: "偏好删除失败") }
                }
        }
    }

    private fun refreshPreferences() {
        if (!sessionRepository.isLoggedIn) {
            _uiState.update { it.copy(preferences = emptyList(), isPreferenceLoading = false, preferenceMessage = null) }
            return
        }
        _uiState.update { it.copy(isPreferenceLoading = true, preferenceMessage = null) }
        viewModelScope.launch(dispatcher) {
            runCatching { userPreferenceRepository.listPreferences() }
                .onSuccess { preferences ->
                    _uiState.update { it.copy(preferences = preferences, isPreferenceLoading = false) }
                }
                .onFailure { error ->
                    _uiState.update {
                        it.copy(
                            preferences = emptyList(),
                            isPreferenceLoading = false,
                            preferenceMessage = error.message ?: "偏好加载失败",
                        )
                    }
                }
        }
    }

    private fun readSession(): AccountUiState =
        AccountUiState(
            isLoggedIn = sessionRepository.isLoggedIn,
            account = sessionRepository.account.orEmpty(),
            nickname = sessionRepository.nickname,
        )
}
