package com.qranger.ecommerceagent.feature.auth

import com.qranger.ecommerceagent.domain.model.UserProfile
import com.qranger.ecommerceagent.domain.repository.AuthRepository
import com.qranger.ecommerceagent.domain.repository.SessionRepository
import kotlinx.coroutines.Dispatchers
import org.junit.Assert.assertEquals
import org.junit.Assert.assertFalse
import org.junit.Assert.assertTrue
import org.junit.Test

class LoginViewModelTest {
    @Test
    fun `submit logs in through auth repository`() {
        val repository = FakeAuthRepository()
        val viewModel = LoginViewModel(
            authRepository = repository,
            sessionRepository = FakeSessionRepository(),
            dispatcher = Dispatchers.Unconfined,
        )
        var loggedIn = false

        viewModel.onAccountChanged("alice")
        viewModel.onPasswordChanged("password")
        viewModel.login { loggedIn = true }

        assertTrue(loggedIn)
        assertFalse(viewModel.uiState.value.isLoading)
        assertEquals("alice", repository.lastAccount)
    }

    @Test
    fun `submit failure keeps user on login screen with message`() {
        val viewModel = LoginViewModel(
            authRepository = FakeAuthRepository(failure = IllegalStateException("bad credentials")),
            sessionRepository = FakeSessionRepository(),
            dispatcher = Dispatchers.Unconfined,
        )
        var loggedIn = false

        viewModel.onAccountChanged("alice")
        viewModel.onPasswordChanged("password")
        viewModel.login { loggedIn = true }

        assertFalse(loggedIn)
        assertFalse(viewModel.uiState.value.isLoading)
        assertTrue(viewModel.uiState.value.errorMessage.orEmpty().contains("登录失败"))
    }

    @Test
    fun `register calls auth repository without login fallback`() {
        val repository = FakeAuthRepository()
        val viewModel = LoginViewModel(
            authRepository = repository,
            sessionRepository = FakeSessionRepository(),
            dispatcher = Dispatchers.Unconfined,
        )
        var loggedIn = false

        viewModel.onAccountChanged("bob")
        viewModel.onPasswordChanged("password")
        viewModel.onConfirmPasswordChanged("password")
        viewModel.onNicknameChanged("Bob")
        viewModel.register { loggedIn = true }

        assertTrue(loggedIn)
        assertEquals("bob", repository.lastRegisteredAccount)
        assertEquals(null, repository.lastAccount)
    }

    @Test
    fun `register validates matching password confirmation`() {
        val repository = FakeAuthRepository()
        val viewModel = LoginViewModel(
            authRepository = repository,
            sessionRepository = FakeSessionRepository(),
            dispatcher = Dispatchers.Unconfined,
        )

        viewModel.onAccountChanged("bob")
        viewModel.onPasswordChanged("password")
        viewModel.onConfirmPasswordChanged("different")
        viewModel.register {}

        assertEquals("两次输入的密码不一致", viewModel.uiState.value.errorMessage)
        assertEquals(null, repository.lastRegisteredAccount)
    }
}

private class FakeAuthRepository(
    private val failure: Throwable? = null,
) : AuthRepository {
    var lastAccount: String? = null
    var lastRegisteredAccount: String? = null

    override suspend fun login(
        account: String,
        password: String,
    ): UserProfile {
        failure?.let { throw it }
        lastAccount = account
        return UserProfile(id = "user-1", account = account, nickname = null)
    }

    override suspend fun register(
        account: String,
        password: String,
        nickname: String?,
    ): UserProfile {
        failure?.let { throw it }
        lastRegisteredAccount = account
        return UserProfile(id = "user-1", account = account, nickname = nickname)
    }

    override fun logout() = Unit
}

private class FakeSessionRepository : SessionRepository {
    override val isLoggedIn: Boolean = false
    override val userId: String? = null
    override val account: String? = null
    override val nickname: String? = null
    override val historyIdentityKey: String = "guest"

    override fun save(token: String, user: UserProfile) = Unit
    override fun updateUser(user: UserProfile) = Unit
    override fun clear() = Unit
}
