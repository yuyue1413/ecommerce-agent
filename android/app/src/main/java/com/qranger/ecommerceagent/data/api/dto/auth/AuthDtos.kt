package com.qranger.ecommerceagent.data.api.dto.auth

import kotlinx.serialization.SerialName
import kotlinx.serialization.Serializable

@Serializable
data class LoginRequestDto(
    val account: String,
    val password: String,
)

@Serializable
data class RegisterRequestDto(
    val account: String,
    val password: String,
    val nickname: String? = null,
)

@Serializable
data class UserDto(
    val id: String,
    val account: String,
    val nickname: String? = null,
)

@Serializable
data class AuthTokenResponseDto(
    @SerialName("access_token")
    val accessToken: String,
    val user: UserDto,
)

@Serializable
data class ProfileUpdateRequestDto(
    val nickname: String? = null,
)

@Serializable
data class ProfileResponseDto(
    val user: UserDto,
)
