package com.qranger.ecommerceagent.data.repository

import com.qranger.ecommerceagent.data.api.EcommerceApi
import com.qranger.ecommerceagent.data.api.dto.auth.AuthTokenResponseDto
import com.qranger.ecommerceagent.data.api.dto.auth.LoginRequestDto
import com.qranger.ecommerceagent.data.api.dto.auth.RegisterRequestDto
import com.qranger.ecommerceagent.data.api.dto.auth.UserDto
import com.qranger.ecommerceagent.domain.model.UserProfile
import com.qranger.ecommerceagent.domain.repository.AuthRepository
import com.qranger.ecommerceagent.domain.repository.SessionRepository

class AuthRepositoryImpl(
    private val api: EcommerceApi,
    private val sessionRepository: SessionRepository,
) : AuthRepository {
    override suspend fun login(account: String, password: String): UserProfile {
        val response = api.login(LoginRequestDto(account = account, password = password))
        return saveUser(response)
    }

    override suspend fun register(account: String, password: String, nickname: String?): UserProfile {
        val response = api.register(RegisterRequestDto(account = account, password = password, nickname = nickname))
        return saveUser(response)
    }

    private fun saveUser(response: AuthTokenResponseDto): UserProfile {
        val user = response.user.toDomain()
        sessionRepository.save(response.accessToken, user)
        return user
    }

    override fun logout() {
        sessionRepository.clear()
    }
}

fun UserDto.toDomain(): UserProfile =
    UserProfile(
        id = id,
        account = account,
        nickname = nickname,
    )
