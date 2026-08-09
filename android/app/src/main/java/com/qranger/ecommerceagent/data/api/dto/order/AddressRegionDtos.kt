package com.qranger.ecommerceagent.data.api.dto.order

import kotlinx.serialization.SerialName
import kotlinx.serialization.Serializable

@Serializable
data class AddressRegionDto(
    val code: String,
    @SerialName("parent_code")
    val parentCode: String? = null,
    val level: String,
    val name: String,
)

@Serializable
data class AddressRegionListResponseDto(
    val items: List<AddressRegionDto> = emptyList(),
)
