package com.qranger.ecommerceagent.domain.repository

import com.qranger.ecommerceagent.domain.model.AddressRegion

interface AddressRegionRepository {
    suspend fun listRegions(parentCode: String? = null): List<AddressRegion>
}
