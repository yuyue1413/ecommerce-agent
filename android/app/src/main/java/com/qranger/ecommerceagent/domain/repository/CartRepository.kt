package com.qranger.ecommerceagent.domain.repository

import com.qranger.ecommerceagent.domain.model.Cart

interface CartRepository {
    suspend fun getCart(): Cart
    suspend fun addItem(productId: String, skuId: String? = null, quantity: Int = 1): Cart
    suspend fun updateItem(itemId: String, quantity: Int): Cart
    suspend fun deleteItem(itemId: String): Cart
}
