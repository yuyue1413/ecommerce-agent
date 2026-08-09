package com.qranger.ecommerceagent.data.repository

import com.qranger.ecommerceagent.data.api.EcommerceApi
import com.qranger.ecommerceagent.data.api.dto.order.CreateOrderRequestDto
import com.qranger.ecommerceagent.data.api.dto.order.OrderDetailDto
import com.qranger.ecommerceagent.data.api.dto.order.OrderItemDto
import com.qranger.ecommerceagent.domain.model.OrderAddressSnapshot
import com.qranger.ecommerceagent.domain.model.OrderDetail
import com.qranger.ecommerceagent.domain.model.OrderItem
import com.qranger.ecommerceagent.domain.repository.OrderRepository
import kotlinx.serialization.json.JsonObject
import kotlinx.serialization.json.JsonPrimitive
import kotlinx.serialization.json.contentOrNull

class OrderRepositoryImpl(
    private val api: EcommerceApi,
) : OrderRepository {
    override suspend fun createOrder(addressId: String, clearCart: Boolean): OrderDetail =
        api.createOrder(CreateOrderRequestDto(addressId = addressId, clearCart = clearCart)).toDomain()

    override suspend fun listOrders(): List<OrderDetail> =
        api.orders().items.map { it.toDomain() }

    override suspend fun getOrder(orderId: String): OrderDetail =
        api.orderDetail(orderId).toDomain()
}

fun OrderDetailDto.toDomain(): OrderDetail =
    OrderDetail(
        id = id,
        status = status,
        totalQuantity = totalQuantity,
        totalAmount = totalAmount,
        address = address.toSnapshot(),
        items = items.map { it.toDomain() },
        createdAt = createdAt,
        updatedAt = updatedAt,
    )

private fun OrderItemDto.toDomain(): OrderItem =
    OrderItem(
        id = id,
        productId = productId,
        productName = productName,
        imageUrl = imageUrl,
        unitPrice = unitPrice,
        quantity = quantity,
        lineAmount = lineAmount,
    )

private fun JsonObject?.toSnapshot(): OrderAddressSnapshot =
    OrderAddressSnapshot(
        receiverName = stringValue("receiver_name"),
        phone = stringValue("phone"),
        provinceCode = stringValue("province_code"),
        province = stringValue("province"),
        cityCode = stringValue("city_code"),
        city = stringValue("city"),
        districtCode = stringValue("district_code"),
        district = stringValue("district"),
        streetCode = stringValue("street_code"),
        street = stringValue("street"),
        detail = stringValue("detail"),
    )

private fun JsonObject?.stringValue(key: String): String? =
    (this?.get(key) as? JsonPrimitive)?.contentOrNull
