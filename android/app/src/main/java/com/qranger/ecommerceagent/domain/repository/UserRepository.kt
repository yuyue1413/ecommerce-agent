package com.qranger.ecommerceagent.domain.repository

import com.qranger.ecommerceagent.domain.model.UserProfile

interface UserRepository {
    suspend fun updateNickname(nickname: String?): UserProfile
}
