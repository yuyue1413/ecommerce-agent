package com.qranger.ecommerceagent.feature.cart

import com.qranger.ecommerceagent.domain.model.AddressInput
import com.qranger.ecommerceagent.domain.model.Cart
import com.qranger.ecommerceagent.domain.model.CartItem
import com.qranger.ecommerceagent.domain.model.OrderAddressSnapshot
import com.qranger.ecommerceagent.domain.model.OrderDetail
import com.qranger.ecommerceagent.domain.model.UserAddress
import com.qranger.ecommerceagent.domain.model.UserProfile
import com.qranger.ecommerceagent.domain.repository.AddressRepository
import com.qranger.ecommerceagent.domain.repository.CartRepository
import com.qranger.ecommerceagent.domain.repository.OrderRepository
import com.qranger.ecommerceagent.domain.repository.SessionRepository
import kotlinx.coroutines.Dispatchers
import org.junit.Assert.assertEquals
import org.junit.Test

class CheckoutViewModelTest {
    @Test
    fun `refresh loads cart and selects default address`() {
        val viewModel = CheckoutViewModel(
            cartRepository = CheckoutFakeCartRepository(),
            addressRepository = CheckoutFakeAddressRepository(),
            orderRepository = CheckoutFakeOrderRepository(),
            sessionRepository = CheckoutFakeSessionRepository(),
            dispatcher = Dispatchers.Unconfined,
        )

        viewModel.refresh()

        assertEquals(1, viewModel.uiState.value.cart.items.size)
        assertEquals("addr-2", viewModel.uiState.value.selectedAddressId)
    }

    @Test
    fun `submit creates order with selected address`() {
        val orderRepository = CheckoutFakeOrderRepository()
        val viewModel = CheckoutViewModel(
            cartRepository = CheckoutFakeCartRepository(),
            addressRepository = CheckoutFakeAddressRepository(),
            orderRepository = orderRepository,
            sessionRepository = CheckoutFakeSessionRepository(),
            dispatcher = Dispatchers.Unconfined,
        )
        var createdOrder: OrderDetail? = null

        viewModel.refresh()
        viewModel.selectAddress("addr-1")
        viewModel.submit { createdOrder = it }

        assertEquals("addr-1", orderRepository.lastAddressId)
        assertEquals("order-1", createdOrder?.id)
    }
}

private class CheckoutFakeCartRepository : CartRepository {
    override suspend fun getCart(): Cart =
        Cart(
            items = listOf(
                CartItem(
                    id = "cart-1",
                    productId = "product-1",
                    skuId = null,
                    name = "测试商品",
                    price = 99.0,
                    imageUrl = null,
                    quantity = 1,
                ),
            ),
            totalQuantity = 1,
            totalAmount = 99.0,
        )

    override suspend fun addItem(productId: String, skuId: String?, quantity: Int): Cart = getCart()

    override suspend fun updateItem(itemId: String, quantity: Int): Cart = getCart()

    override suspend fun deleteItem(itemId: String): Cart = Cart()
}

private class CheckoutFakeAddressRepository : AddressRepository {
    override suspend fun listAddresses(): List<UserAddress> =
        listOf(
            address("addr-1", isDefault = false),
            address("addr-2", isDefault = true),
        )

    override suspend fun createAddress(input: AddressInput): UserAddress = address("addr-new", input.isDefault)

    override suspend fun updateAddress(addressId: String, input: AddressInput): UserAddress = address(addressId, input.isDefault)

    override suspend fun deleteAddress(addressId: String) = Unit
}

private class CheckoutFakeOrderRepository : OrderRepository {
    var lastAddressId: String? = null

    override suspend fun createOrder(addressId: String, clearCart: Boolean): OrderDetail {
        lastAddressId = addressId
        return order()
    }

    override suspend fun listOrders(): List<OrderDetail> = listOf(order())

    override suspend fun getOrder(orderId: String): OrderDetail = order()
}

private class CheckoutFakeSessionRepository : SessionRepository {
    override val isLoggedIn: Boolean = true
    override val userId: String? = "user-1"
    override val account: String? = "buyer01"
    override val nickname: String? = "买家"
    override val historyIdentityKey: String = "users/user-1"

    override fun save(token: String, user: UserProfile) = Unit

    override fun updateUser(user: UserProfile) = Unit

    override fun clear() = Unit
}

private fun address(id: String, isDefault: Boolean): UserAddress =
    UserAddress(
        id = id,
        receiverName = "张三",
        phone = "13800000000",
        provinceCode = "310000",
        province = "上海",
        cityCode = "310100",
        city = "上海市",
        districtCode = "310101",
        district = "黄浦区",
        streetCode = "310101001000",
        street = "南京东路街道",
        detail = "人民路 1 号",
        isDefault = isDefault,
    )

private fun order(): OrderDetail =
    OrderDetail(
        id = "order-1",
        status = "pending_payment",
        totalQuantity = 1,
        totalAmount = 99.0,
        address = OrderAddressSnapshot(receiverName = "张三"),
    )
