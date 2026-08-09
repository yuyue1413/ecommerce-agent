package com.qranger.ecommerceagent.data.repository

import com.qranger.ecommerceagent.data.api.EcommerceApi
import com.qranger.ecommerceagent.data.api.dto.order.AddressRequestDto
import com.qranger.ecommerceagent.data.api.dto.order.UserAddressDto
import com.qranger.ecommerceagent.domain.model.AddressInput
import com.qranger.ecommerceagent.domain.model.UserAddress
import com.qranger.ecommerceagent.domain.repository.AddressRepository

class AddressRepositoryImpl(
    private val api: EcommerceApi,
) : AddressRepository {
    override suspend fun listAddresses(): List<UserAddress> =
        api.addresses().items.map { it.toDomain() }

    override suspend fun createAddress(input: AddressInput): UserAddress =
        api.createAddress(input.toDto()).toDomain()

    override suspend fun updateAddress(addressId: String, input: AddressInput): UserAddress =
        api.updateAddress(addressId, input.toDto()).toDomain()

    override suspend fun deleteAddress(addressId: String) {
        api.deleteAddress(addressId)
    }
}

private fun AddressInput.toDto(): AddressRequestDto =
    AddressRequestDto(
        receiverName = receiverName,
        phone = phone,
        provinceCode = provinceCode,
        cityCode = cityCode,
        districtCode = districtCode,
        streetCode = streetCode,
        detail = detail,
        isDefault = isDefault,
    )

fun UserAddressDto.toDomain(): UserAddress =
    UserAddress(
        id = id,
        receiverName = receiverName,
        phone = phone,
        provinceCode = provinceCode,
        province = province,
        cityCode = cityCode,
        city = city,
        districtCode = districtCode,
        district = district,
        streetCode = streetCode,
        street = street,
        detail = detail,
        isDefault = isDefault,
    )
