package com.qranger.ecommerceagent.domain.repository

import com.qranger.ecommerceagent.domain.model.AddressInput
import com.qranger.ecommerceagent.domain.model.UserAddress

interface AddressRepository {
    suspend fun listAddresses(): List<UserAddress>
    suspend fun createAddress(input: AddressInput): UserAddress
    suspend fun updateAddress(addressId: String, input: AddressInput): UserAddress
    suspend fun deleteAddress(addressId: String)
}
