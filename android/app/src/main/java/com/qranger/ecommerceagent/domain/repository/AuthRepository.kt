package com.qranger.ecommerceagent.domain.repository

import com.qranger.ecommerceagent.domain.model.UserProfile

interface AuthRepository {
    suspend fun login(account: String, password: String): UserProfile
    suspend fun register(account: String, password: String, nickname: String?): UserProfile
    fun logout()
}
