package com.qranger.ecommerceagent.data.repository

import com.qranger.ecommerceagent.data.api.EcommerceApi
import com.qranger.ecommerceagent.data.api.dto.order.AddressRegionDto
import com.qranger.ecommerceagent.domain.model.AddressRegion
import com.qranger.ecommerceagent.domain.repository.AddressRegionRepository

class AddressRegionRepositoryImpl(
    private val api: EcommerceApi,
) : AddressRegionRepository {
    override suspend fun listRegions(parentCode: String?): List<AddressRegion> =
        api.addressRegions(parentCode = parentCode).items.map { it.toDomain() }
}

private fun AddressRegionDto.toDomain(): AddressRegion =
    AddressRegion(
        code = code,
        parentCode = parentCode,
        level = level,
        name = name,
    )
