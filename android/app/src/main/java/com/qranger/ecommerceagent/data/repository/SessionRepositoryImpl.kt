package com.qranger.ecommerceagent.data.repository

import com.qranger.ecommerceagent.core.session.AuthSession
import com.qranger.ecommerceagent.core.session.RemoteUser
import com.qranger.ecommerceagent.domain.model.UserProfile
import com.qranger.ecommerceagent.domain.repository.SessionRepository

class SessionRepositoryImpl : SessionRepository {
    override val isLoggedIn: Boolean
        get() = AuthSession.isLoggedIn

    override val userId: String?
        get() = AuthSession.userId

    override val account: String?
        get() = AuthSession.account

    override val nickname: String?
        get() = AuthSession.nickname

    override val historyIdentityKey: String
        get() = AuthSession.historyIdentityKey

    override fun save(token: String, user: UserProfile) {
        AuthSession.save(
            token = token,
            user = RemoteUser(
                id = user.id,
                account = user.account,
                nickname = user.nickname,
            ),
        )
    }

    override fun updateUser(user: UserProfile) {
        AuthSession.updateUser(
            RemoteUser(
                id = user.id,
                account = user.account,
                nickname = user.nickname,
            ),
        )
    }

    override fun clear() {
        AuthSession.clear()
    }
}
