package com.qranger.ecommerceagent.data.api.dto.cart

import kotlinx.serialization.SerialName
import kotlinx.serialization.Serializable

@Serializable
data class AddCartItemRequestDto(
    @SerialName("product_id")
    val productId: String,
    @SerialName("sku_id")
    val skuId: String? = null,
    val quantity: Int = 1,
)

@Serializable
data class UpdateCartItemRequestDto(
    val quantity: Int,
)

@Serializable
data class CartItemDto(
    val id: String,
    @SerialName("product_id")
    val productId: String,
    @SerialName("sku_id")
    val skuId: String? = null,
    val name: String,
    val price: Double,
    @SerialName("image_url")
    val imageUrl: String? = null,
    val quantity: Int,
)

@Serializable
data class CartResponseDto(
    val items: List<CartItemDto> = emptyList(),
    @SerialName("total_quantity")
    val totalQuantity: Int = 0,
    @SerialName("total_amount")
    val totalAmount: Double = 0.0,
)
