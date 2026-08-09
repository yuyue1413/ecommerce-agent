package com.qranger.ecommerceagent.data.api.dto.order

import kotlinx.serialization.SerialName
import kotlinx.serialization.Serializable
import kotlinx.serialization.json.JsonObject

@Serializable
data class AddressRequestDto(
    @SerialName("receiver_name")
    val receiverName: String,
    val phone: String,
    @SerialName("province_code")
    val provinceCode: String,
    @SerialName("city_code")
    val cityCode: String,
    @SerialName("district_code")
    val districtCode: String,
    @SerialName("street_code")
    val streetCode: String,
    val detail: String,
    @SerialName("is_default")
    val isDefault: Boolean = false,
)

@Serializable
data class UserAddressDto(
    val id: String,
    @SerialName("receiver_name")
    val receiverName: String,
    val phone: String,
    @SerialName("province_code")
    val provinceCode: String,
    val province: String,
    @SerialName("city_code")
    val cityCode: String,
    val city: String,
    @SerialName("district_code")
    val districtCode: String,
    val district: String,
    @SerialName("street_code")
    val streetCode: String,
    val street: String,
    val detail: String,
    @SerialName("is_default")
    val isDefault: Boolean = false,
    @SerialName("created_at")
    val createdAt: String? = null,
    @SerialName("updated_at")
    val updatedAt: String? = null,
)

@Serializable
data class AddressListResponseDto(
    val items: List<UserAddressDto> = emptyList(),
)

@Serializable
data class CreateOrderRequestDto(
    @SerialName("address_id")
    val addressId: String,
    @SerialName("clear_cart")
    val clearCart: Boolean = true,
)

@Serializable
data class OrderItemDto(
    val id: String,
    @SerialName("product_id")
    val productId: String,
    @SerialName("product_name")
    val productName: String,
    @SerialName("image_url")
    val imageUrl: String? = null,
    @SerialName("unit_price")
    val unitPrice: Double,
    val quantity: Int,
    @SerialName("line_amount")
    val lineAmount: Double,
)

@Serializable
data class OrderDetailDto(
    val id: String,
    val status: String,
    @SerialName("total_quantity")
    val totalQuantity: Int,
    @SerialName("total_amount")
    val totalAmount: Double,
    val address: JsonObject? = null,
    val items: List<OrderItemDto> = emptyList(),
    @SerialName("created_at")
    val createdAt: String? = null,
    @SerialName("updated_at")
    val updatedAt: String? = null,
)

@Serializable
data class OrderListResponseDto(
    val items: List<OrderDetailDto> = emptyList(),
)
