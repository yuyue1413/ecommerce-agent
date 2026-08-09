package com.qranger.ecommerceagent.domain.model

data class Cart(
    val items: List<CartItem> = emptyList(),
    val totalQuantity: Int = 0,
    val totalAmount: Double = 0.0,
)

data class CartItem(
    val id: String,
    val productId: String,
    val skuId: String?,
    val name: String,
    val price: Double,
    val imageUrl: String?,
    val quantity: Int,
)
