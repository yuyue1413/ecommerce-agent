package com.qranger.ecommerceagent.feature.account

import com.qranger.ecommerceagent.domain.model.UserPreference
import com.qranger.ecommerceagent.domain.model.UserProfile
import com.qranger.ecommerceagent.domain.repository.AuthRepository
import com.qranger.ecommerceagent.domain.repository.SessionRepository
import com.qranger.ecommerceagent.domain.repository.UserPreferenceRepository
import com.qranger.ecommerceagent.domain.repository.UserRepository
import kotlinx.coroutines.Dispatchers
import org.junit.Assert.assertEquals
import org.junit.Test

class AccountViewModelTest {
    @Test
    fun `update nickname saves through user repository and updates state`() {
        val sessionRepository = FakeSessionRepository()
        val viewModel = AccountViewModel(
            sessionRepository = sessionRepository,
            authRepository = FakeAuthRepository(),
            userRepository = FakeUserRepository(sessionRepository),
            userPreferenceRepository = FakeUserPreferenceRepository(),
            dispatcher = Dispatchers.Unconfined,
        )

        viewModel.updateNickname("新昵称")

        assertEquals("新昵称", viewModel.uiState.value.nickname)
        assertEquals("资料已保存", viewModel.uiState.value.profileMessage)
    }
}

private class FakeUserRepository(
    private val sessionRepository: FakeSessionRepository,
) : UserRepository {
    override suspend fun updateNickname(nickname: String?): UserProfile {
        val user = UserProfile(id = "user-1", account = "buyer01", nickname = nickname)
        sessionRepository.updateUser(user)
        return user
    }
}

private class FakeAuthRepository : AuthRepository {
    override suspend fun login(account: String, password: String): UserProfile =
        UserProfile(id = "user-1", account = account, nickname = null)

    override suspend fun register(account: String, password: String, nickname: String?): UserProfile =
        UserProfile(id = "user-1", account = account, nickname = nickname)

    override fun logout() = Unit
}

private class FakeUserPreferenceRepository : UserPreferenceRepository {
    override suspend fun listPreferences(): List<UserPreference> = emptyList()

    override suspend fun deletePreference(key: String) = Unit
}

private class FakeSessionRepository : SessionRepository {
    override val isLoggedIn: Boolean = true
    override val userId: String? = "user-1"
    override var account: String? = "buyer01"
    override var nickname: String? = "旧昵称"
    override val historyIdentityKey: String = "users/user-1"

    override fun save(token: String, user: UserProfile) {
        updateUser(user)
    }

    override fun updateUser(user: UserProfile) {
        account = user.account
        nickname = user.nickname
    }

    override fun clear() = Unit
}
