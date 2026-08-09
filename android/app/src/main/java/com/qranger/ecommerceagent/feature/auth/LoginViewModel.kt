package com.qranger.ecommerceagent.feature.auth

import androidx.lifecycle.ViewModel
import androidx.lifecycle.viewModelScope
import com.qranger.ecommerceagent.core.di.AppContainer
import com.qranger.ecommerceagent.data.api.apiErrorMessage
import com.qranger.ecommerceagent.domain.repository.AuthRepository
import com.qranger.ecommerceagent.domain.repository.SessionRepository
import kotlinx.coroutines.CoroutineDispatcher
import kotlinx.coroutines.Dispatchers
import kotlinx.coroutines.flow.MutableStateFlow
import kotlinx.coroutines.flow.StateFlow
import kotlinx.coroutines.flow.update
import kotlinx.coroutines.launch

class LoginViewModel(
    private val authRepository: AuthRepository = AppContainer.authRepository,
    sessionRepository: SessionRepository = AppContainer.sessionRepository,
    private val dispatcher: CoroutineDispatcher = Dispatchers.Main.immediate,
) : ViewModel() {
    private val _uiState = MutableStateFlow(
        LoginUiState(account = sessionRepository.account.orEmpty()),
    )
    val uiState: StateFlow<LoginUiState> = _uiState

    fun onModeSelected(mode: AuthMode) {
        _uiState.update {
            it.copy(
                mode = mode,
                errorMessage = null,
                confirmPassword = if (mode == AuthMode.Login) "" else it.confirmPassword,
            )
        }
    }

    fun onAccountChanged(value: String) {
        _uiState.update { it.copy(account = value) }
    }

    fun onPasswordChanged(value: String) {
        _uiState.update { it.copy(password = value) }
    }

    fun onConfirmPasswordChanged(value: String) {
        _uiState.update { it.copy(confirmPassword = value) }
    }

    fun onNicknameChanged(value: String) {
        _uiState.update { it.copy(nickname = value) }
    }

    fun login(onLoggedIn: () -> Unit) {
        authenticate(AuthAction.Login, onLoggedIn)
    }

    fun register(onLoggedIn: () -> Unit) {
        authenticate(AuthAction.Register, onLoggedIn)
    }

    private fun authenticate(action: AuthAction, onLoggedIn: () -> Unit) {
        val state = _uiState.value
        val validationMessage = validate(state, action)
        if (validationMessage != null) {
            _uiState.update { it.copy(errorMessage = validationMessage) }
            return
        }
        if (state.isLoading) return
        _uiState.update { it.copy(activeAction = action, errorMessage = null) }
        viewModelScope.launch(dispatcher) {
            runCatching {
                when (action) {
                    AuthAction.Login -> authRepository.login(
                        account = state.account.trim(),
                        password = state.password,
                    )
                    AuthAction.Register -> authRepository.register(
                        account = state.account.trim(),
                        password = state.password,
                        nickname = state.nickname.trim().takeIf { it.isNotBlank() },
                    )
                }
            }.onSuccess {
                onLoggedIn()
            }.onFailure { throwable ->
                _uiState.update {
                    val fallback = when (action) {
                        AuthAction.Login -> "登录失败：${throwable.message.orEmpty()}"
                        AuthAction.Register -> "注册失败：${throwable.message.orEmpty()}"
                    }
                    it.copy(errorMessage = throwable.apiErrorMessage(fallback))
                }
            }
            _uiState.update { it.copy(activeAction = null) }
        }
    }

    private fun validate(state: LoginUiState, action: AuthAction): String? =
        when {
            state.account.isBlank() -> "请输入账号"
            state.password.isBlank() -> "请输入密码"
            state.passwordTooLong -> "密码最长 72 字节，中文会占用更多字节"
            action == AuthAction.Register && state.account.trim().length < 3 -> "账号至少 3 位"
            action == AuthAction.Register && state.registerPasswordTooShort -> "注册密码至少 6 位"
            action == AuthAction.Register && state.confirmPassword.isBlank() -> "请再次输入密码"
            action == AuthAction.Register && state.password != state.confirmPassword -> "两次输入的密码不一致"
            else -> null
        }
}
