package com.qranger.ecommerceagent.feature.account

import com.qranger.ecommerceagent.domain.model.OrderAddressSnapshot
import com.qranger.ecommerceagent.domain.model.OrderDetail
import com.qranger.ecommerceagent.domain.repository.OrderRepository
import kotlinx.coroutines.Dispatchers
import org.junit.Assert.assertEquals
import org.junit.Test

class OrdersViewModelTest {
    @Test
    fun `refresh loads orders through repository`() {
        val repository = FakeOrderRepository()
        val viewModel = OrdersViewModel(
            orderRepository = repository,
            dispatcher = Dispatchers.Unconfined,
        )

        viewModel.refresh()

        assertEquals(1, repository.listCalls)
        assertEquals("order-1", viewModel.uiState.value.orders.first().id)
    }

    @Test
    fun `load detail reads selected order`() {
        val repository = FakeOrderRepository()
        val viewModel = OrdersViewModel(
            orderRepository = repository,
            dispatcher = Dispatchers.Unconfined,
        )

        viewModel.loadDetail("order-1")

        assertEquals("order-1", repository.lastDetailId)
        assertEquals("order-1", viewModel.uiState.value.selectedOrder?.id)
    }
}

private class FakeOrderRepository : OrderRepository {
    var listCalls = 0
    var lastDetailId: String? = null
    private val order = OrderDetail(
        id = "order-1",
        status = "pending_payment",
        totalQuantity = 2,
        totalAmount = 199.0,
        address = OrderAddressSnapshot(receiverName = "张三"),
    )

    override suspend fun createOrder(addressId: String, clearCart: Boolean): OrderDetail = order

    override suspend fun listOrders(): List<OrderDetail> {
        listCalls += 1
        return listOf(order)
    }

    override suspend fun getOrder(orderId: String): OrderDetail {
        lastDetailId = orderId
        return order
    }
}
