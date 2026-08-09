package com.qranger.ecommerceagent.data.repository

import com.qranger.ecommerceagent.data.api.EcommerceApi
import com.qranger.ecommerceagent.data.api.dto.auth.ProfileUpdateRequestDto
import com.qranger.ecommerceagent.domain.model.UserProfile
import com.qranger.ecommerceagent.domain.repository.SessionRepository
import com.qranger.ecommerceagent.domain.repository.UserRepository

class UserRepositoryImpl(
    private val api: EcommerceApi,
    private val sessionRepository: SessionRepository,
) : UserRepository {
    override suspend fun updateNickname(nickname: String?): UserProfile {
        val user = api.updateProfile(ProfileUpdateRequestDto(nickname = nickname)).user.toDomain()
        sessionRepository.updateUser(user)
        return user
    }
}
