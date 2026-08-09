package com.qranger.ecommerceagent.data.repository

import com.qranger.ecommerceagent.data.api.EcommerceApi
import com.qranger.ecommerceagent.data.api.dto.cart.AddCartItemRequestDto
import com.qranger.ecommerceagent.data.api.dto.cart.CartItemDto
import com.qranger.ecommerceagent.data.api.dto.cart.CartResponseDto
import com.qranger.ecommerceagent.data.api.dto.cart.UpdateCartItemRequestDto
import com.qranger.ecommerceagent.domain.model.Cart
import com.qranger.ecommerceagent.domain.model.CartItem
import com.qranger.ecommerceagent.domain.repository.CartRepository

class CartRepositoryImpl(
    private val api: EcommerceApi,
) : CartRepository {
    override suspend fun getCart(): Cart =
        api.cartItems().toDomain()

    override suspend fun addItem(productId: String, skuId: String?, quantity: Int): Cart =
        api.addCartItem(
            AddCartItemRequestDto(
                productId = productId,
                skuId = skuId,
                quantity = quantity,
            ),
        ).toDomain()

    override suspend fun updateItem(itemId: String, quantity: Int): Cart =
        api.updateCartItem(itemId, UpdateCartItemRequestDto(quantity = quantity)).toDomain()

    override suspend fun deleteItem(itemId: String): Cart =
        api.deleteCartItem(itemId).toDomain()
}

fun CartResponseDto.toDomain(): Cart =
    Cart(
        items = items.map { it.toDomain() },
        totalQuantity = totalQuantity,
        totalAmount = totalAmount,
    )

private fun CartItemDto.toDomain(): CartItem =
    CartItem(
        id = id,
        productId = productId,
        skuId = skuId,
        name = name,
        price = price,
        imageUrl = imageUrl,
        quantity = quantity,
    )
