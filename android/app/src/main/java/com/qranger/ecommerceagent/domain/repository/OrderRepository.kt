package com.qranger.ecommerceagent.domain.repository

import com.qranger.ecommerceagent.domain.model.OrderDetail

interface OrderRepository {
    suspend fun createOrder(addressId: String, clearCart: Boolean = true): OrderDetail
    suspend fun listOrders(): List<OrderDetail>
    suspend fun getOrder(orderId: String): OrderDetail
}
