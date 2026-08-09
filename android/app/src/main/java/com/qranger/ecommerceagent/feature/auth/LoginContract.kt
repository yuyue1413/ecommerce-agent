package com.qranger.ecommerceagent.feature.auth

enum class AuthAction {
    Login,
    Register,
}

enum class AuthMode {
    Login,
    Register,
}

data class LoginUiState(
    val mode: AuthMode = AuthMode.Login,
    val account: String = "",
    val password: String = "",
    val confirmPassword: String = "",
    val nickname: String = "",
    val activeAction: AuthAction? = null,
    val errorMessage: String? = null,
) {
    val isLoading: Boolean
        get() = activeAction != null

    val passwordTooLong: Boolean
        get() = password.toByteArray(Charsets.UTF_8).size > 72

    val registerPasswordTooShort: Boolean
        get() = password.length in 1..5

    val confirmPasswordMismatch: Boolean
        get() = confirmPassword.isNotBlank() && password != confirmPassword
}
