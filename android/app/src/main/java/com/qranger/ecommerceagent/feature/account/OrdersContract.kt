package com.qranger.ecommerceagent.feature.account

import com.qranger.ecommerceagent.domain.model.OrderDetail

data class OrdersUiState(
    val orders: List<OrderDetail> = emptyList(),
    val selectedOrder: OrderDetail? = null,
    val isLoading: Boolean = true,
    val isDetailLoading: Boolean = false,
    val errorMessage: String? = null,
)
