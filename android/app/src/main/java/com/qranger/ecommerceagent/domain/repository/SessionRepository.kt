package com.qranger.ecommerceagent.domain.repository

import com.qranger.ecommerceagent.domain.model.UserProfile

interface SessionRepository {
    val isLoggedIn: Boolean
    val userId: String?
    val account: String?
    val nickname: String?
    val historyIdentityKey: String

    fun save(token: String, user: UserProfile)
    fun updateUser(user: UserProfile)
    fun clear()
}
