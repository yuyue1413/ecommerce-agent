package com.qranger.ecommerceagent.feature.cart

import com.qranger.ecommerceagent.domain.model.CartItem

data class CartUiState(
    val items: List<CartItem> = emptyList(),
    val totalQuantity: Int = 0,
    val totalAmount: Double = 0.0,
    val isLoading: Boolean = true,
    val isLoggedIn: Boolean = false,
    val deletingId: String? = null,
    val updatingId: String? = null,
    val errorMessage: String? = null,
)
